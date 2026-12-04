package com.jarvis.assistant

import org.junit.Assert.assertArrayEquals
import org.junit.Assert.assertEquals
import org.junit.Test

class PcmTest {
    @Test
    fun littleEndianBytes() {
        val bytes = shortArrayOf(1, -2, 0x1234).toLittleEndian()
        assertArrayEquals(byteArrayOf(1, 0, 0xFE.toByte(), 0xFF.toByte(), 0x34, 0x12), bytes)
    }

    @Test
    fun preRollKeepsTheNewestSamplesInOrder() {
        val ring = PreRollBuffer(5)
        ring.add(shortArrayOf(1, 2, 3))
        assertArrayEquals(shortArrayOf(1, 2, 3), ring.snapshot())
        ring.add(shortArrayOf(4, 5, 6, 7))
        assertArrayEquals(shortArrayOf(3, 4, 5, 6, 7), ring.snapshot())
        ring.add(shortArrayOf(8, 9, 10, 11, 12, 13), 2) // only the first 2 count
        assertArrayEquals(shortArrayOf(5, 6, 7, 8, 9), ring.snapshot())
        ring.clear()
        assertEquals(0, ring.snapshot().size)
    }

    @Test
    fun preRollIsOneAndAHalfSecondsAtSixteenKilohertz() {
        val ring = PreRollBuffer(24_000)
        repeat(30) { ring.add(ShortArray(1280) { it.toShort() }) } // 2.4 s of 80 ms reads
        assertEquals(24_000, ring.snapshot().size)
    }

    @Test
    fun framesAre2048Samples() {
        val chunker = FrameChunker(2048)
        assertEquals(0, chunker.add(ShortArray(1280)).size)
        val frames = chunker.add(ShortArray(1280) { 7 }) // 2560 samples so far: one frame, 512 left over
        assertEquals(1, frames.size)
        assertEquals(4096, frames[0].size)
        assertEquals(7, frames[0][2 * 1280].toInt()) // the second read starts at sample 1280
        assertEquals(2, chunker.add(ShortArray(3584)).size) // 512 + 3584 = 4096 = two frames
    }

    @Test
    fun preRollThenLiveAudioMakesWholeFrames() {
        val chunker = FrameChunker(2048)
        val frames = chunker.add(ShortArray(24_000)) + chunker.add(ShortArray(1280))
        assertEquals((24_000 + 1280) / 2048, frames.size)
    }
}
