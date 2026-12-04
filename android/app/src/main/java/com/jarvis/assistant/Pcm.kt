package com.jarvis.assistant

/** 16-bit samples as little-endian bytes, the way Jarvis expects microphone audio. */
fun ShortArray.toLittleEndian(count: Int = size): ByteArray {
    val out = ByteArray(count * 2)
    for (i in 0 until count) {
        val s = this[i].toInt()
        out[2 * i] = (s and 0xFF).toByte()
        out[2 * i + 1] = ((s shr 8) and 0xFF).toByte()
    }
    return out
}

/** Keeps the last [capacity] samples of microphone audio (the 1.5 s before "Hey Jarvis" was detected). */
class PreRollBuffer(val capacity: Int) {
    private val ring = ShortArray(capacity)
    private var next = 0
    private var filled = 0

    fun add(samples: ShortArray, count: Int = samples.size) {
        for (i in 0 until count) {
            ring[next] = samples[i]
            next = (next + 1) % capacity
        }
        filled = minOf(capacity, filled + count)
    }

    /** The kept audio, oldest first. */
    fun snapshot(): ShortArray {
        val out = ShortArray(filled)
        val start = (next - filled + capacity) % capacity
        for (i in 0 until filled) out[i] = ring[(start + i) % capacity]
        return out
    }

    fun clear() {
        next = 0
        filled = 0
    }
}

/** Cuts a stream of samples into fixed frames (2048 samples = 128 ms) of little-endian bytes. */
class FrameChunker(private val frameSamples: Int = 2048) {
    private val pending = ShortArray(frameSamples)
    private var count = 0

    /** Adds samples and returns every frame that is now complete. */
    fun add(samples: ShortArray, length: Int = samples.size): List<ByteArray> {
        val frames = ArrayList<ByteArray>()
        var i = 0
        while (i < length) {
            val take = minOf(frameSamples - count, length - i)
            System.arraycopy(samples, i, pending, count, take)
            count += take
            i += take
            if (count == frameSamples) {
                frames.add(pending.toLittleEndian())
                count = 0
            }
        }
        return frames
    }
}
