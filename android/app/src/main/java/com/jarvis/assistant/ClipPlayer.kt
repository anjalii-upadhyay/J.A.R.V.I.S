package com.jarvis.assistant

import android.content.Context
import android.media.AudioAttributes
import android.media.AudioFocusRequest
import android.media.AudioFormat
import android.media.AudioManager
import android.media.AudioTrack
import android.util.Log
import java.util.concurrent.LinkedBlockingDeque
import java.util.concurrent.TimeUnit

/**
 * Plays Jarvis's reply clips (WAVs) one straight after another through one streaming AudioTrack, so there is
 * no gap between them. [onDone] is called with each clip's id once it has finished playing, failed, or was stopped.
 */
class ClipPlayer(context: Context, private val onDone: (String) -> Unit) {
    private val audio = context.getSystemService(Context.AUDIO_SERVICE) as AudioManager
    private val attributes = AudioAttributes.Builder()
        .setUsage(AudioAttributes.USAGE_ASSISTANT)
        .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
        .build()
    private val focus = AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN_TRANSIENT_MAY_DUCK)
        .setAudioAttributes(attributes)
        .build()

    private val queue = LinkedBlockingDeque<Clip>()
    private val written = ArrayList<Pair<String, Long>>() // clips in the track: id and the frame where it ends
    private var track: AudioTrack? = null
    private var rate = 0
    private var channels = 0
    private var framesWritten = 0L
    private var idleSince = 0L
    private var hasFocus = false
    @Volatile private var stopRequested = false
    @Volatile private var closed = false
    @Volatile private var writing = false
    private val thread = Thread({ loop() }, "Jarvis clip player").apply { start() }

    fun enqueue(clip: Clip) {
        queue.add(clip)
    }

    /** Drops queued clips that Jarvis no longer lists; when it lists none, stops what is playing too. */
    fun keepOnly(ids: Collection<String>) {
        for (clip in queue.toList()) {
            if (clip.id !in ids && queue.remove(clip)) onDone(clip.id)
        }
        if (ids.isEmpty() && busy()) stopRequested = true
    }

    /** Whether anything is queued or still playing. */
    fun busy(): Boolean = writing || queue.isNotEmpty() || synchronized(written) { written.isNotEmpty() }

    fun close() {
        closed = true
        stopRequested = true
        thread.interrupt()
    }

    private fun loop() {
        try {
            while (!closed) {
                if (stopRequested) stopNow()
                reportFinished()
                val clip = queue.pollFirst(40, TimeUnit.MILLISECONDS)
                if (clip == null) {
                    idleWhenDrained()
                    continue
                }
                writing = true
                try {
                    play(clip)
                } catch (e: Exception) {
                    Log.w("Jarvis", "clip ${clip.id} failed", e)
                    onDone(clip.id)
                } finally {
                    writing = false
                }
            }
        } catch (e: InterruptedException) {
            // closing
        }
        stopNow()
        releaseFocus()
    }

    private fun play(clip: Clip) {
        val wav = WavInfo.parse(clip.wav) ?: run { onDone(clip.id); return }
        val out = trackFor(wav)
        if (!hasFocus) {
            audio.requestAudioFocus(focus)
            hasFocus = true
        }
        val frameBytes = 2 * wav.channels
        var offset = wav.dataOffset
        val end = wav.dataOffset + wav.dataLength
        while (offset < end) {
            if (stopRequested || closed) {
                onDone(clip.id)
                return
            }
            val n = out.write(clip.wav, offset, minOf(8192, end - offset))
            if (n < 0) throw IllegalStateException("AudioTrack write failed: $n")
            offset += n
            reportFinished()
        }
        framesWritten += wav.dataLength / frameBytes
        synchronized(written) { written.add(clip.id to framesWritten) }
        if (queue.isEmpty()) {
            // A little silence after the last clip pushes its tail out of the track's buffer.
            val pad = ByteArray(wav.sampleRate / 6 * frameBytes)
            out.write(pad, 0, pad.size)
            framesWritten += pad.size / frameBytes
        }
    }

    /** The open track if it has the clip's format, otherwise a new one (after the old one has finished). */
    private fun trackFor(wav: WavInfo): AudioTrack {
        val current = track
        if (current != null && rate == wav.sampleRate && channels == wav.channels) return current
        if (current != null) {
            while (synchronized(written) { written.isNotEmpty() } && !stopRequested) {
                reportFinished()
                Thread.sleep(20)
            }
            releaseTrack()
        }
        val mask = if (wav.channels == 2) AudioFormat.CHANNEL_OUT_STEREO else AudioFormat.CHANNEL_OUT_MONO
        val format = AudioFormat.Builder()
            .setSampleRate(wav.sampleRate)
            .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
            .setChannelMask(mask)
            .build()
        val minimum = AudioTrack.getMinBufferSize(wav.sampleRate, mask, AudioFormat.ENCODING_PCM_16BIT)
        val made = AudioTrack.Builder()
            .setAudioAttributes(attributes)
            .setAudioFormat(format)
            .setTransferMode(AudioTrack.MODE_STREAM)
            .setBufferSizeInBytes(maxOf(minimum * 2, wav.sampleRate / 5 * 2 * wav.channels))
            .build()
        made.play()
        track = made
        rate = wav.sampleRate
        channels = wav.channels
        framesWritten = 0
        return made
    }

    /** Sends clip_done for every clip the play head has passed. */
    private fun reportFinished() {
        val head = (track?.playbackHeadPosition ?: return).toLong() and 0xFFFFFFFFL
        val done = synchronized(written) {
            val passed = written.filter { it.second <= head }
            written.removeAll(passed.toSet())
            passed
        }
        for ((id, _) in done) onDone(id)
    }

    private fun idleWhenDrained() {
        val now = System.currentTimeMillis()
        if (synchronized(written) { written.isNotEmpty() }) {
            idleSince = now
            return
        }
        if (idleSince == 0L) idleSince = now
        if (track != null && now - idleSince > 1500) {
            releaseTrack()
            releaseFocus()
        }
    }

    /** Stops playing at once (the reply was cut off); every clip still in the track counts as done. */
    private fun stopNow() {
        stopRequested = false
        releaseTrack()
        val cut = synchronized(written) { written.toList().also { written.clear() } }
        for ((id, _) in cut) onDone(id)
        releaseFocus()
    }

    private fun releaseTrack() {
        track?.let {
            try {
                it.pause()
                it.flush()
                it.release()
            } catch (e: Exception) {
                // already released
            }
        }
        track = null
        framesWritten = 0
    }

    private fun releaseFocus() {
        if (hasFocus) {
            audio.abandonAudioFocusRequest(focus)
            hasFocus = false
        }
    }
}
