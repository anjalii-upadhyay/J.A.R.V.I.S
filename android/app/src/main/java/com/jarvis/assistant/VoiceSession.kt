package com.jarvis.assistant

import android.content.Context
import android.util.Log
import okhttp3.Request
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import okio.ByteString
import okio.ByteString.Companion.toByteString
import org.json.JSONObject
import java.io.IOException
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicBoolean

/**
 * One woken conversation with Jarvis, the way jarvis/web/static/phone-voice.js does it: the live socket, hello,
 * start (or wake), the microphone streamed up in 128 ms frames starting with the pre-roll, Jarvis's voice played
 * back, and back to sleep when Jarvis sleeps, voice mode ends, another page takes over, or nothing happens for 20 s.
 */
class VoiceSession(
    context: Context,
    private val prefs: Prefs,
    preRoll: ShortArray,
    private val onEnded: (reason: String, sayAloud: String?) -> Unit,
) {
    companion object {
        private const val TAG = "Jarvis"
        private const val MAX_QUEUED_FRAMES = 80 // ~10 s of audio waiting for the start call
        private const val SOCKET_BUFFER_LIMIT = 262_144L // as the page: skip frames when the link is this backed up
        const val UNREACHABLE = "Jarvis isn't reachable right now."
    }

    private val api = JarvisApi(prefs)
    private val page = prefs.pageId
    private val rules = SessionRules(page)
    private val chunker = FrameChunker(2048)
    private val queued = ArrayDeque<ByteArray>()
    private val worker = Executors.newSingleThreadScheduledExecutor()
    private val ended = AtomicBoolean(false)
    private val played = HashSet<String>()
    private val player = ClipPlayer(context) { id -> clipDone(id) }
    @Volatile private var socket: WebSocket? = null
    @Volatile private var open = false
    @Volatile private var ready = false // start/wake succeeded: audio flows
    @Volatile private var state: VoiceState? = null

    init {
        synchronized(this) { queueFrames(chunker.add(preRoll)) }
    }

    fun start() {
        val request = api.headers(Request.Builder().url(ServerAddress.socketUrl(prefs.server, prefs.token))).build()
        socket = JarvisApi.client.newWebSocket(request, Listener())
        worker.schedule({ if (!open) finish("timeout", UNREACHABLE) }, 10, TimeUnit.SECONDS)
        worker.scheduleWithFixedDelay({ tick() }, 250, 250, TimeUnit.MILLISECONDS)
    }

    /** Microphone samples from the service's recording thread. */
    fun addAudio(samples: ShortArray, count: Int) {
        if (ended.get()) return
        synchronized(this) {
            val frames = chunker.add(samples, count)
            if (!ready || !open) {
                queueFrames(frames)
                return
            }
            for (frame in frames) send(frame)
        }
    }

    /** Ends the session from outside (the owner pressed Stop, the address changed). */
    fun stop() = finish("stopped", null)

    private fun queueFrames(frames: List<ByteArray>) {
        for (frame in frames) {
            queued.addLast(frame)
            if (queued.size > MAX_QUEUED_FRAMES) queued.removeFirst()
        }
    }

    private fun send(frame: ByteArray) {
        val ws = socket ?: return
        if (ws.queueSize() < SOCKET_BUFFER_LIMIT) ws.send(frame.toByteString())
    }

    /** Asks Jarvis to listen to this phone: start voice mode, or wake it if it is already on and asleep. */
    private fun startVoice() {
        try {
            val start = JSONObject().put("source", "browser").put("asleep", false).put("page", page)
            val answer = try {
                VoiceState.fromJson(api.post("/api/microphone/start", start))
            } catch (refused: JarvisRefused) {
                // "Voice mode is already on" (the laptop's own microphone): wake it if it is asleep.
                val current = refused.state?.let { VoiceState.fromJson(it) }
                if (refused.code != 409 || current == null || !current.voiceMode) throw refused
                current
            }
            if (answer.asleep) api.post("/api/microphone/wake")
            synchronized(this) {
                rules.started(System.currentTimeMillis())
                ready = true
                while (queued.isNotEmpty()) send(queued.removeFirst())
            }
            Live.status = "Talking to Jarvis"
        } catch (refused: JarvisRefused) {
            Log.w(TAG, "start refused: ${refused.code} ${refused.message}")
            when (refused.code) {
                401, 403 -> finish("signed out", "Jarvis needs you to sign in again in the app.")
                409 -> finish("busy", "Jarvis is busy right now.")
                else -> finish("refused", UNREACHABLE)
            }
        } catch (e: IOException) {
            Log.w(TAG, "start failed", e)
            finish("unreachable", UNREACHABLE)
        }
    }

    private fun tick() {
        if (!ready || ended.get()) return
        val reason = rules.check(state, player.busy(), System.currentTimeMillis()) ?: return
        finish(reason.name.lowercase(), null, cancel = reason != SleepReason.OTHER_PAGE)
    }

    private fun clipDone(id: String) {
        val ws = socket
        if (open && ws != null) {
            ws.send(JSONObject().put("type", "clip_done").put("id", id).toString())
        } else if (!ended.get() || ready) {
            // Never leave Jarvis waiting on a clip.
            Thread { try { api.post("/api/speech/done", JSONObject().put("id", id)) } catch (e: Exception) { } }.start()
        }
    }

    private fun finish(reason: String, sayAloud: String?, cancel: Boolean = true) {
        if (!ended.compareAndSet(false, true)) return
        Log.i(TAG, "session ended: $reason")
        val wasReady = ready
        ready = false
        player.close()
        socket?.close(1000, "back to sleep")
        open = false
        worker.shutdown()
        if (wasReady && cancel) {
            // Voice mode off on Jarvis, so it stops listening to a phone that no longer streams.
            Thread { try { api.post("/api/microphone/cancel") } catch (e: Exception) { } }.start()
        }
        onEnded(reason, sayAloud)
    }

    private inner class Listener : WebSocketListener() {
        override fun onOpen(webSocket: WebSocket, response: Response) {
            open = true
            webSocket.send(JSONObject().put("type", "hello").put("voice", "browser").put("page", page).toString())
            worker.execute { startVoice() }
        }

        override fun onMessage(webSocket: WebSocket, text: String) {
            val next = VoiceState.fromMessage(text) ?: return
            state = next
            player.keepOnly(next.speechIds)
        }

        override fun onMessage(webSocket: WebSocket, bytes: ByteString) {
            val clip = ClipMessage.parse(bytes.toByteArray()) ?: return
            synchronized(played) { if (!played.add(clip.id)) return }
            player.enqueue(clip)
        }

        override fun onClosed(webSocket: WebSocket, code: Int, reason: String) {
            open = false
            finish("socket closed", if (ready) null else UNREACHABLE)
        }

        override fun onFailure(webSocket: WebSocket, t: Throwable, response: Response?) {
            open = false
            Log.w(TAG, "socket failed (${response?.code})", t)
            val code = response?.code
            val say = when {
                code == 403 || code == 401 -> "Jarvis needs you to sign in again in the app."
                ready -> null // a dropped link mid-conversation: just go back to listening
                else -> UNREACHABLE
            }
            finish("socket failed", say)
        }
    }
}
