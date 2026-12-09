package com.jarvis.assistant

import android.content.Context
import android.util.Log
import okhttp3.Call
import org.json.JSONObject
import java.util.concurrent.atomic.AtomicBoolean

/**
 * The long-poll channel for phone commands. While the listening service runs, this thread asks Jarvis
 * `GET /api/phone/poll?wait=25` (Jarvis answers at once when a command is queued, else after ~25 s with an empty
 * list), runs each command through [PhoneCommands], and answers with `POST /api/phone/result`. Only text goes over
 * this channel; the wake word stays on the phone.
 */
class PhoneLink(context: Context, private val prefs: Prefs) {
    companion object {
        private const val TAG = "Jarvis"
        private const val POLL_ROUTE = "/api/phone/poll?wait=25"
        private const val RESULT_ROUTE = "/api/phone/result"
        private const val POLL_READ_TIMEOUT_S = 45L // longer than the server's 25 s wait
        private const val SIGNED_OUT_WAIT_MS = 3_000L
    }

    private val api = JarvisApi(prefs)
    private val commands = PhoneCommands(context)
    private val backoff = Backoff()
    private val reloaded = AtomicBoolean(false)
    @Volatile private var running = false
    @Volatile private var call: Call? = null
    private var thread: Thread? = null

    @Synchronized
    fun start() {
        if (running) return
        running = true
        Live.phoneLink = "Phone link: starting"
        thread = Thread({ loop() }, "Jarvis phone link").apply {
            isDaemon = true
            start()
        }
    }

    /** Stops the loop, abandons a poll in flight, and ends anything running (a ring). */
    @Synchronized
    fun stop() {
        running = false
        call?.cancel()
        thread?.interrupt()
        thread = null
        commands.shutdown()
        Live.phoneLink = "Phone link: off"
    }

    /** The address or sign-in changed: drop the poll in flight so the next one uses the new address. */
    fun reload() {
        reloaded.set(true)
        call?.cancel()
    }

    private fun loop() {
        while (running) {
            if (!prefs.signedIn) {
                Live.phoneLink = "Phone link: sign in to use it"
                if (!pause(SIGNED_OUT_WAIT_MS)) return
                continue
            }
            try {
                val text = api.get(POLL_ROUTE, POLL_READ_TIMEOUT_S) { call = it }
                backoff.reset()
                Live.phoneLink = "Phone link: connected"
                for (command in PhoneProtocol.parsePoll(text)) {
                    if (!running) return
                    handle(command)
                }
            } catch (e: InterruptedException) {
                return
            } catch (e: Exception) {
                if (!running) return
                if (reloaded.getAndSet(false)) continue // we cancelled the poll ourselves: ask again at once
                Log.w(TAG, "phone poll failed: ${e.message}")
                Live.phoneLink = if (e is JarvisRefused && (e.code == 401 || e.code == 403)) {
                    "Phone link: sign in to Jarvis again"
                } else {
                    "Phone link: can't reach Jarvis, retrying"
                }
                if (!pause(backoff.nextDelay())) return
            }
        }
    }

    /** Runs one command (never throws) and sends the answer; one retry if the answer cannot be delivered. */
    private fun handle(command: PhoneCommand) {
        val result = try {
            commands.run(command.cmd, command.args)
        } catch (e: Exception) {
            PhoneResult.failure(PhoneText.FAILED)
        }
        Log.i(TAG, "phone command ${command.cmd}: ${if (result.ok) "ok" else result.error}")
        val body: JSONObject = result.toJson(command.id)
        for (attempt in 1..2) {
            try {
                api.post(RESULT_ROUTE, body)
                return
            } catch (e: InterruptedException) {
                throw e
            } catch (e: Exception) {
                Log.w(TAG, "phone result not delivered (attempt $attempt): ${e.message}")
                if (attempt == 1 && !pause(1_000)) return
            }
        }
    }

    /** Waits; false when the link was stopped meanwhile. */
    private fun pause(ms: Long): Boolean {
        try {
            Thread.sleep(ms)
        } catch (e: InterruptedException) {
            return false
        }
        return running
    }
}
