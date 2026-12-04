package com.jarvis.assistant

import ai.onnxruntime.OnnxTensor
import ai.onnxruntime.OrtEnvironment
import ai.onnxruntime.OrtSession
import java.nio.FloatBuffer
import java.util.Random

/**
 * openWakeWord's streaming pipeline, ported from openwakeword/utils.py (AudioFeatures) and model.py (Model.predict):
 *
 *  1. every 80 ms (1280 samples) the melspectrogram model runs on those samples plus the 480 before them, giving
 *     8 new frames of 32 mel bins; each value is transformed with x/10 + 2;
 *  2. the embedding model runs on the newest 76 mel frames ([1, 76, 32, 1]) and gives one 96-value embedding;
 *  3. the wake word model runs on the newest 16 embeddings ([1, 16, 96]) and gives the "hey jarvis" score (0..1).
 *
 * Like the original, the mel buffer starts as 76 frames of ones, the embedding buffer starts with the embeddings of
 * 4 s of quiet random noise, and the first 5 scores are forced to 0 while the buffers fill.
 */
class WakeWordDetector(
    private val env: OrtEnvironment,
    melModel: ByteArray,
    embeddingModel: ByteArray,
    wakeWordModel: ByteArray,
) : AutoCloseable {

    companion object {
        const val SAMPLE_RATE = 16_000
        const val CHUNK = 1280 // 80 ms
        private const val MEL_CONTEXT = 160 * 3 // extra samples before each chunk, as in _streaming_melspectrogram
        const val MEL_BINS = 32
        const val WINDOW = 76 // mel frames per embedding
        private const val STEP = 8 // mel frames between embeddings
        const val EMBEDDING = 96
        const val FEATURES = 16 // embeddings per wake word prediction
        private const val MEL_MAX = 10 * 97 // ~10 s of mel frames
        private const val FEATURE_MAX = 120 // ~10 s of embeddings
        private const val WARMUP_PREDICTIONS = 5
    }

    private val options = OrtSession.SessionOptions().apply {
        setIntraOpNumThreads(1)
        setInterOpNumThreads(1)
    }
    private val mel = env.createSession(melModel, options)
    private val embedding = env.createSession(embeddingModel, options)
    private val wakeWord = env.createSession(wakeWordModel, options)
    private val melInput = mel.inputNames.first() // "input"
    private val embeddingInput = embedding.inputNames.first() // "input_1"
    private val wakeWordInput = wakeWord.inputNames.first()

    // The newest raw samples (up to one chunk plus its context), as floats of the int16 values.
    private val raw = FloatArray(CHUNK + MEL_CONTEXT)
    private var rawCount = 0
    private val pending = ShortArray(CHUNK)
    private var pendingCount = 0
    private val melFrames = ArrayDeque<FloatArray>()
    private val features = ArrayDeque<FloatArray>()
    private var predictions = 0

    init {
        reset()
    }

    /** Back to a fresh start, as after AudioFeatures.reset(). */
    fun reset() {
        rawCount = 0
        pendingCount = 0
        predictions = 0
        melFrames.clear()
        repeat(WINDOW) { melFrames.addLast(FloatArray(MEL_BINS) { 1f }) }
        features.clear()
        val random = Random()
        val noise = FloatArray(SAMPLE_RATE * 4) { (random.nextInt(2000) - 1000).toFloat() }
        features.addAll(embeddingsOf(melspectrogram(noise, noise.size)))
    }

    /**
     * Feeds microphone samples (16 kHz mono). Returns the highest score of the 80 ms steps completed by these
     * samples, or null when no step completed yet.
     */
    fun process(samples: ShortArray, count: Int = samples.size): Float? {
        var best: Float? = null
        var i = 0
        while (i < count) {
            val take = minOf(CHUNK - pendingCount, count - i)
            System.arraycopy(samples, i, pending, pendingCount, take)
            pendingCount += take
            i += take
            if (pendingCount == CHUNK) {
                pendingCount = 0
                val score = step(pending)
                best = if (best == null) score else maxOf(best, score)
            }
        }
        return best
    }

    /** One 80 ms step: new mel frames, one new embedding, one prediction. */
    private fun step(chunk: ShortArray): Float {
        // Keep the newest CHUNK + MEL_CONTEXT samples.
        val keep = minOf(rawCount, MEL_CONTEXT)
        System.arraycopy(raw, rawCount - keep, raw, 0, keep)
        for (j in 0 until CHUNK) raw[keep + j] = chunk[j].toFloat()
        rawCount = keep + CHUNK

        for (frame in melspectrogram(raw, rawCount)) melFrames.addLast(frame)
        while (melFrames.size > MEL_MAX) melFrames.removeFirst()

        if (melFrames.size >= WINDOW) {
            val window = FloatArray(WINDOW * MEL_BINS)
            val start = melFrames.size - WINDOW
            for (f in 0 until WINDOW) System.arraycopy(melFrames[start + f], 0, window, f * MEL_BINS, MEL_BINS)
            features.addAll(runEmbedding(window, 1))
        }
        while (features.size > FEATURE_MAX) features.removeFirst()

        val input = FloatArray(FEATURES * EMBEDDING)
        val first = features.size - FEATURES
        for (f in 0 until FEATURES) System.arraycopy(features[first + f], 0, input, f * EMBEDDING, EMBEDDING)
        val score = run(wakeWord, wakeWordInput, input, longArrayOf(1, FEATURES.toLong(), EMBEDDING.toLong()))[0]
        predictions += 1
        return if (predictions <= WARMUP_PREDICTIONS) 0f else score
    }

    /** Mel frames (each 32 values, already transformed with x/10 + 2) of the first [count] samples. */
    fun melspectrogram(samples: FloatArray, count: Int): List<FloatArray> {
        val out = run(mel, melInput, samples.copyOf(count), longArrayOf(1, count.toLong()))
        val frames = out.size / MEL_BINS
        return List(frames) { f -> FloatArray(MEL_BINS) { b -> out[f * MEL_BINS + b] / 10f + 2f } }
    }

    /** Embeddings of every 76-frame window, 8 frames apart, as in _get_embeddings. */
    private fun embeddingsOf(frames: List<FloatArray>): List<FloatArray> {
        val starts = (0 until frames.size step STEP).filter { it + WINDOW <= frames.size }
        if (starts.isEmpty()) return emptyList()
        val batch = FloatArray(starts.size * WINDOW * MEL_BINS)
        starts.forEachIndexed { w, s ->
            for (f in 0 until WINDOW) System.arraycopy(frames[s + f], 0, batch, (w * WINDOW + f) * MEL_BINS, MEL_BINS)
        }
        return runEmbedding(batch, starts.size)
    }

    /** The embedding model on [batch] windows of [76, 32, 1]; one 96-value embedding each. */
    fun runEmbedding(windows: FloatArray, batch: Int): List<FloatArray> {
        val out = run(embedding, embeddingInput, windows, longArrayOf(batch.toLong(), WINDOW.toLong(), MEL_BINS.toLong(), 1))
        return List(batch) { b -> out.copyOfRange(b * EMBEDDING, (b + 1) * EMBEDDING) }
    }

    /** The wake word model on [1, 16, 96] features (exposed for the model test). */
    fun runWakeWord(input: FloatArray): Float =
        run(wakeWord, wakeWordInput, input, longArrayOf(1, FEATURES.toLong(), EMBEDDING.toLong()))[0]

    private fun run(session: OrtSession, name: String, data: FloatArray, shape: LongArray): FloatArray {
        OnnxTensor.createTensor(env, FloatBuffer.wrap(data), shape).use { tensor ->
            session.run(mapOf(name to tensor)).use { result ->
                val buffer = (result.get(0) as OnnxTensor).floatBuffer
                return FloatArray(buffer.remaining()).also { buffer.get(it) }
            }
        }
    }

    override fun close() {
        mel.close()
        embedding.close()
        wakeWord.close()
        options.close()
    }
}
