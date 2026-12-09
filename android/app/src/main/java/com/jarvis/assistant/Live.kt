package com.jarvis.assistant

/** What the listening service is doing right now, read by the settings screen a few times a second. */
object Live {
    @Volatile var running = false
    @Volatile var status = "Not listening"
    @Volatile var score = 0f // the latest wake word score, 0..1
    @Volatile var peakScore = 0f // the best score in the last couple of seconds, so a short spike stays visible
    @Volatile var peakAt = 0L

    @Volatile var phoneLink = "Phone link: off" // the long poll for phone commands (torch, alarms, ...)

    @Volatile var lastNotice = "" // the last problem (e.g. can't reach Jarvis), shown for a minute
    @Volatile var noticeAt = 0L

    fun notice(text: String) {
        lastNotice = text
        noticeAt = System.currentTimeMillis()
    }

    fun setScore(value: Float, now: Long) {
        score = value
        if (value >= peakScore || now - peakAt > 2000) {
            peakScore = value
            peakAt = now
        }
    }
}
