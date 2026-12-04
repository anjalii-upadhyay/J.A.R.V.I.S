package com.jarvis.assistant

import ai.onnxruntime.OrtEnvironment
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

/** Runs the three openWakeWord models (desktop ONNX Runtime) and checks the shapes the pipeline relies on. */
class WakeWordModelTest {
    private fun model(name: String): ByteArray {
        val candidates = listOf(File("src/main/assets/$name"), File("app/src/main/assets/$name"))
        return candidates.first { it.exists() }.readBytes()
    }

    private fun detector() = WakeWordDetector(
        OrtEnvironment.getEnvironment(),
        model("melspectrogram.onnx"), model("embedding_model.onnx"), model("hey_jarvis_v0.1.onnx"),
    )

    @Test
    fun shapesOnSilence() {
        detector().use { d ->
            // 1280 samples plus 480 of context give 8 mel frames of 32 bins.
            val frames = d.melspectrogram(FloatArray(1760), 1760)
            assertEquals(8, frames.size)
            assertEquals(32, frames[0].size)
            // One 76x32 window gives one 96-value embedding.
            val embeddings = d.runEmbedding(FloatArray(76 * 32) { 1f }, 1)
            assertEquals(1, embeddings.size)
            assertEquals(96, embeddings[0].size)
            // 16 embeddings give one score between 0 and 1.
            val score = d.runWakeWord(FloatArray(16 * 96))
            assertTrue(score in 0f..1f)
        }
    }

    @Test
    fun silenceDoesNotWake() {
        detector().use { d ->
            val second = ShortArray(16_000)
            var best = 0f
            repeat(3) { d.process(second)?.let { best = maxOf(best, it) } }
            assertTrue("silence scored $best", best < 0.5f)
            // odd-sized reads still give one score per 80 ms step.
            assertEquals(null, d.process(ShortArray(600))) // 3 s left 640 pending: 1240, not a step yet
            assertTrue(d.process(ShortArray(40)) != null)
        }
    }
}
