package com.jarvis.assistant

import org.json.JSONObject

/** The parts of Jarvis's state (the "state" socket message) that the app acts on. */
data class VoiceState(
    val status: String,
    val asleep: Boolean,
    val voiceMode: Boolean,
    val voicePage: String?,
    val speechIds: List<String>,
) {
    companion object {
        fun fromJson(state: JSONObject): VoiceState {
            val speech = state.optJSONArray("speech")
            val ids = ArrayList<String>()
            if (speech != null) {
                for (i in 0 until speech.length()) {
                    val id = speech.optJSONObject(i)?.optString("id", "") ?: ""
                    if (id.isNotEmpty()) ids.add(id)
                }
            }
            val page = if (state.isNull("voice_page")) null else state.optString("voice_page", "").ifEmpty { null }
            return VoiceState(
                status = state.optString("status", ""),
                asleep = state.optBoolean("asleep", false),
                voiceMode = state.optBoolean("voice_mode", false),
                voicePage = page,
                speechIds = ids,
            )
        }

        /** A socket text message: the state inside {"type": "state", "state": {...}}, or null for anything else. */
        fun fromMessage(text: String): VoiceState? {
            val message = try { JSONObject(text) } catch (e: Exception) { return null }
            if (message.optString("type") != "state") return null
            return fromJson(message.optJSONObject("state") ?: return null)
        }
    }
}

/** Why the app stops talking to Jarvis and goes back to listening for its name on the phone. */
enum class SleepReason { ASLEEP, VOICE_OFF, OTHER_PAGE, IDLE }

/**
 * When a woken session ends. Back to sleep when Jarvis says it is asleep ("go to sleep"), voice mode is off,
 * another page owns voice, or after [idleMs] of plain listening with nothing heard since Jarvis last talked.
 * The first [graceMs] after waking are ignored for the first three, because a state sent just before our
 * start/wake call reached Jarvis may still arrive.
 */
class SessionRules(
    private val myPage: String,
    private val idleMs: Long = 300_000, // 5 min: a conversation with pauses must not need "Hey Jarvis" again (T51)
    private val graceMs: Long = 2_500,
) {
    private var startedAt = 0L
    private var lastActiveAt = 0L

    /** Call once the start or wake request has succeeded. */
    fun started(now: Long) {
        startedAt = now
        lastActiveAt = now
    }

    /**
     * [state] is the newest state (null before any arrived), [playing] whether a reply is still playing here.
     * Returns the reason to go back to sleep, or null to stay awake.
     */
    fun check(state: VoiceState?, playing: Boolean, now: Long): SleepReason? {
        if (state == null) return if (now - startedAt >= idleMs) SleepReason.IDLE else null
        // Anything but plain listening (hearing you, thinking, talking) counts as activity.
        if (playing || state.status != "listening" || state.speechIds.isNotEmpty()) lastActiveAt = now
        if (now - startedAt >= graceMs) {
            if (state.voicePage != null && state.voicePage != myPage) return SleepReason.OTHER_PAGE
            if (!state.voiceMode) return SleepReason.VOICE_OFF
            if (state.asleep) return SleepReason.ASLEEP
        }
        if (now - lastActiveAt >= idleMs) return SleepReason.IDLE
        return null
    }
}
