package com.jarvis.assistant

import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Test
import java.io.ByteArrayOutputStream
import java.nio.ByteBuffer
import java.nio.ByteOrder

class ClipMessageTest {
    /** A 16-bit mono WAV with [samples] samples, as Jarvis sends. */
    private fun wav(samples: Int, rate: Int = 24_000): ByteArray {
        val data = samples * 2
        val b = ByteBuffer.allocate(44 + data).order(ByteOrder.LITTLE_ENDIAN)
        b.put("RIFF".toByteArray()).putInt(36 + data).put("WAVE".toByteArray())
        b.put("fmt ".toByteArray()).putInt(16).putShort(1).putShort(1).putInt(rate).putInt(rate * 2).putShort(2).putShort(16)
        b.put("data".toByteArray()).putInt(data)
        for (i in 0 until samples) b.putShort(i.toShort())
        return b.array()
    }

    /** What the server sends: bytes([len(name)]) + name + data. */
    private fun message(id: String, wav: ByteArray): ByteArray {
        val out = ByteArrayOutputStream()
        out.write(id.length)
        out.write(id.toByteArray(Charsets.US_ASCII))
        out.write(wav)
        return out.toByteArray()
    }

    @Test
    fun parsesIdAndWav() {
        val audio = wav(100)
        val clip = ClipMessage.parse(message("reply-7", audio))
        assertNotNull(clip)
        assertEquals("reply-7", clip!!.id)
        assertArrayEquals(audio, clip.wav)
    }

    @Test
    fun rejectsShortOrEmptyMessages() {
        assertNull(ClipMessage.parse(ByteArray(0)))
        assertNull(ClipMessage.parse(byteArrayOf(1)))
        assertNull(ClipMessage.parse(message("", wav(10)))) // id length 0
        assertNull(ClipMessage.parse(message("abc", ByteArray(43)))) // shorter than a WAV header
        assertNotNull(ClipMessage.parse(message("abc", ByteArray(44))))
    }

    @Test
    fun idLengthIsUnsigned() {
        val id = "x".repeat(200)
        assertEquals(id, ClipMessage.parse(message(id, wav(1)))!!.id)
    }

    @Test
    fun readsWavFormat() {
        val info = WavInfo.parse(wav(100, 22_050))!!
        assertEquals(22_050, info.sampleRate)
        assertEquals(1, info.channels)
        assertEquals(44, info.dataOffset)
        assertEquals(200, info.dataLength)
    }

    @Test
    fun wavWithUnknownDataLengthUsesWhatIsThere() {
        val audio = wav(50)
        ByteBuffer.wrap(audio).order(ByteOrder.LITTLE_ENDIAN).putInt(40, -1) // streamed WAV: 0xFFFFFFFF
        assertEquals(100, WavInfo.parse(audio)!!.dataLength)
    }

    @Test
    fun rejectsNonWav() {
        assertNull(WavInfo.parse(ByteArray(100)))
    }
}
