package com.jarvis.assistant

import org.json.JSONArray
import org.json.JSONObject
import kotlin.math.roundToInt

/** One command Jarvis queued for the phone: {"id": "<hex>", "cmd": "torch_on", "args": {...}}. */
data class PhoneCommand(val id: String, val cmd: String, val args: JSONObject)

/** What the phone answers: POST /api/phone/result {"id", "ok", "data", "error"}. [error] is one speakable sentence. */
data class PhoneResult(val ok: Boolean, val data: JSONObject = JSONObject(), val error: String = "") {
    companion object {
        fun success(data: JSONObject = JSONObject()) = PhoneResult(true, data, "")
        fun failure(error: String) = PhoneResult(false, JSONObject(), error)
    }

    fun toJson(id: String): JSONObject =
        JSONObject().put("id", id).put("ok", ok).put("data", data).put("error", error)
}

/** A place fix, plain numbers so the choice between fixes can be tested on the JVM. accuracy < 0 means unknown. */
data class Fix(val lat: Double, val lon: Double, val accuracy: Float, val timeMs: Long)

/** The sentences Jarvis reads aloud when a phone command cannot be done. */
object PhoneText {
    const val NEED_DND = "Do Not Disturb access isn't allowed for the Jarvis app yet."
    const val NEED_OVERLAY = "Allow Display over other apps for the Jarvis app so I can set alarms and timers and open apps."
    const val NO_TORCH = "This phone has no torch I can use."
    const val TORCH_BUSY = "The torch is busy, probably because another app is using the camera."
    const val NO_BATTERY = "I couldn't read the battery level."
    const val FAILED = "That phone command didn't work."
    const val NEED_ACCESSIBILITY = "Turn on Jarvis under Accessibility in the phone's settings so I can see and touch the screen."
    const val LOCKED = "The phone is locked. Unlock it and ask again."
    const val SENSITIVE = "That app handles money, passwords or settings, so I keep my hands off it."
    const val NO_TARGET = "I couldn't find that on the phone's screen."
    const val NO_SCREEN = "The phone's screen can't be read at this moment."
    const val NO_FIELD = "There is no text box on the phone's screen to type in."
    const val PASSWORD_FIELD = "That is a password box, so I won't type in it."
    const val TYPE_REFUSED = "The phone wouldn't take the text."
    const val NO_SHOT = "The phone wouldn't give me a screenshot; this app may block them."
    const val SHOT_TOO_SOON = "The phone allows a screenshot only every few seconds; try again in a moment."
    const val TOO_OLD_FOR_SHOT = "Screenshots need Android 11 or newer."
    const val GESTURE_FAILED = "The phone didn't take that touch."
}

/** The pure parts of the phone link: reading the poll answer, checking command arguments, and the retry delays. */
object PhoneProtocol {
    const val RING_DEFAULT_SECONDS = 20
    const val FIX_RECENT_MS = 120_000L // a fix this much older than the newest one still wins if it is more exact

    /** Reads {"commands": [...]}. Entries without an id or a command are skipped; bad JSON throws (the caller backs off). */
    fun parsePoll(text: String): List<PhoneCommand> {
        val list: JSONArray = JSONObject(text).optJSONArray("commands") ?: return emptyList()
        val out = ArrayList<PhoneCommand>()
        for (i in 0 until list.length()) {
            val item = list.optJSONObject(i) ?: continue
            val id = item.optString("id", "").trim()
            val cmd = item.optString("cmd", "").trim()
            if (id.isEmpty() || cmd.isEmpty()) continue
            out.add(PhoneCommand(id, cmd, item.optJSONObject("args") ?: JSONObject()))
        }
        return out
    }

    /** A whole number argument: a JSON number or a numeric string; null when missing or not a number. */
    fun intArg(args: JSONObject, key: String): Int? = when (val v = args.opt(key)) {
        is Number -> v.toDouble().takeIf { !it.isNaN() }?.roundToInt()
        is String -> v.trim().toDoubleOrNull()?.takeIf { !it.isNaN() }?.roundToInt()
        else -> null
    }

    /** Alarm hour 0..23 (clamped); null when the command gave none. */
    fun hour(args: JSONObject): Int? = intArg(args, "hour")?.coerceIn(0, 23)

    /** Alarm minute 0..59 (clamped); 0 when none given. */
    fun minute(args: JSONObject): Int = intArg(args, "minute")?.coerceIn(0, 59) ?: 0

    /** Timer length 1..86400 seconds (clamped); null when none given. */
    fun timerSeconds(args: JSONObject): Int? = intArg(args, "seconds")?.coerceIn(1, 86_400)

    /** Volume 0..100 (clamped); null when none given. */
    fun level(args: JSONObject): Int? = intArg(args, "level")?.coerceIn(0, 100)

    /** How long the phone rings: 5..60 seconds, 20 when not given. */
    fun ringSeconds(args: JSONObject): Int = intArg(args, "seconds")?.coerceIn(5, 60) ?: RING_DEFAULT_SECONDS

    /** Optional auto-off for the torch: 1..86400 seconds, or null (stay on until told otherwise). */
    fun torchSeconds(args: JSONObject): Int? = intArg(args, "seconds")?.takeIf { it > 0 }?.coerceIn(1, 86_400)

    /** The alarm/timer label: text only, trimmed, at most 60 characters ("" when none). */
    fun label(args: JSONObject): String = (args.opt("label") as? String)?.trim()?.take(60) ?: ""

    /** A text argument, trimmed, at most [max] characters ("" when missing or not text). */
    fun text(args: JSONObject, key: String, max: Int): String = (args.opt(key) as? String)?.trim()?.take(max) ?: ""

    /** Text to type: exactly as given (not trimmed), at most [max] characters. */
    fun typed(args: JSONObject, key: String, max: Int): String = (args.opt(key) as? String)?.take(max) ?: ""

    /** Which of several matches a tap means: 0 (the first) when not given, never negative. */
    fun index(args: JSONObject): Int = (intArg(args, "index") ?: 0).coerceIn(0, 50)

    /** A 0..100 level as a stream volume index 0..max; any level above 0 gives at least 1 so it is never muted. */
    fun volumeIndex(level: Int, max: Int): Int {
        if (max <= 0) return 0
        val index = (level.coerceIn(0, 100) * max / 100.0).roundToInt().coerceIn(0, max)
        return if (level > 0 && index == 0) 1 else index
    }

    /** Battery percent from the sticky battery intent's level and scale; -1 when it cannot be worked out. */
    fun batteryPercent(level: Int, scale: Int): Int =
        if (level < 0 || scale <= 0) -1 else (level * 100 / scale).coerceIn(0, 100)

    /** Charging when the status says charging (2) or full (5), or something is plugged in. */
    fun isCharging(status: Int, plugged: Int): Boolean = status == 2 || status == 5 || plugged > 0

    /** The fix to report: the newest, unless one only a little older is clearly more exact. */
    fun bestFix(fixes: List<Fix>): Fix? {
        var best = fixes.maxByOrNull { it.timeMs } ?: return null
        for (other in fixes) {
            if (other.timeMs < best.timeMs - FIX_RECENT_MS) continue
            if (other.accuracy >= 0 && (best.accuracy < 0 || other.accuracy < best.accuracy)) best = other
        }
        return best
    }
}

/** Retry delays after a network error: 2 s, doubling up to 30 s; [reset] after a success. */
class Backoff(private val startMs: Long = 2_000L, private val maxMs: Long = 30_000L) {
    private var next = startMs

    fun nextDelay(): Long {
        val delay = next
        next = minOf(next * 2, maxMs)
        return delay
    }

    fun reset() {
        next = startMs
    }
}
