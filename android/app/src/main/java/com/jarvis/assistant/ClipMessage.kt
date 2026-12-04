package com.jarvis.assistant

/** One reply clip from Jarvis: its id and a complete WAV file. */
class Clip(val id: String, val wav: ByteArray)

/**
 * A reply clip arrives as one binary socket message: [length of the id (1 byte)][the id as ASCII][WAV audio].
 * Same rules as JarvisVoice.parseClipMessage in jarvis/web/static/voice-core.js.
 */
object ClipMessage {
    private const val WAV_HEADER_BYTES = 44

    fun parse(bytes: ByteArray): Clip? {
        if (bytes.size < 2) return null
        val idLength = bytes[0].toInt() and 0xFF
        if (idLength == 0 || bytes.size < 1 + idLength + WAV_HEADER_BYTES) return null
        val id = String(bytes, 1, idLength, Charsets.US_ASCII)
        return Clip(id, bytes.copyOfRange(1 + idLength, bytes.size))
    }
}

/** What a WAV file holds: its format and where the samples are. Only 16-bit PCM is played. */
class WavInfo(val sampleRate: Int, val channels: Int, val bitsPerSample: Int, val dataOffset: Int, val dataLength: Int) {
    companion object {
        /** Walks the RIFF chunks to find "fmt " and "data"; null when it is not a WAV we can play. */
        fun parse(wav: ByteArray): WavInfo? {
            if (wav.size < 44 || String(wav, 0, 4, Charsets.US_ASCII) != "RIFF" || String(wav, 8, 4, Charsets.US_ASCII) != "WAVE") return null
            var offset = 12
            var rate = 0
            var channels = 0
            var bits = 0
            var format = 0
            while (offset + 8 <= wav.size) {
                val name = String(wav, offset, 4, Charsets.US_ASCII)
                val size = le32(wav, offset + 4)
                val body = offset + 8
                if (name == "fmt " && body + 16 <= wav.size) {
                    format = le16(wav, body)
                    channels = le16(wav, body + 2)
                    rate = le32(wav, body + 4)
                    bits = le16(wav, body + 14)
                } else if (name == "data") {
                    if (format != 1 || bits != 16 || channels !in 1..2 || rate <= 0) return null
                    // Streamed WAVs sometimes say 0 or 0xFFFFFFFF here: use what is actually there.
                    val available = wav.size - body
                    val length = if (size <= 0 || size > available) available else size
                    return WavInfo(rate, channels, bits, body, length - length % (2 * channels))
                }
                if (size < 0) return null
                offset = body + size + (size and 1)
            }
            return null
        }

        private fun le16(b: ByteArray, i: Int) = (b[i].toInt() and 0xFF) or ((b[i + 1].toInt() and 0xFF) shl 8)
        private fun le32(b: ByteArray, i: Int) = le16(b, i) or (le16(b, i + 2) shl 16)
    }
}
