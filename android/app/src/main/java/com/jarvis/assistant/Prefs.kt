package com.jarvis.assistant

import android.content.Context
import java.util.UUID

/** The app's settings, in app-private storage. */
class Prefs(context: Context) {
    private val prefs = context.applicationContext.getSharedPreferences("jarvis", Context.MODE_PRIVATE)

    var server: String
        get() = prefs.getString("server", "") ?: ""
        set(value) = prefs.edit().putString("server", value).apply()

    /** The token sent as X-Jarvis-Token and ?t= on the socket (a device token, or the page token). */
    var token: String
        get() = prefs.getString("token", "") ?: ""
        set(value) = prefs.edit().putString("token", value).apply()

    /** The session cookie from the login, "name=value" (empty when the device token is enough). */
    var cookie: String
        get() = prefs.getString("cookie", "") ?: ""
        set(value) = prefs.edit().putString("cookie", value).apply()

    /** Wake word score needed to wake (openWakeWord's default is 0.5). */
    var threshold: Float
        get() = prefs.getFloat("threshold", 0.5f)
        set(value) = prefs.edit().putFloat("threshold", value).apply()

    /** The owner wants Jarvis listening (used after a phone restart). */
    var listening: Boolean
        get() = prefs.getBoolean("listening", false)
        set(value) = prefs.edit().putBoolean("listening", value).apply()

    var askedBattery: Boolean
        get() = prefs.getBoolean("asked_battery", false)
        set(value) = prefs.edit().putBoolean("asked_battery", value).apply()

    /** This app's page id for Jarvis ("android-" plus a random id, kept forever). */
    val pageId: String
        get() {
            val saved = prefs.getString("page_id", null)
            if (saved != null) return saved
            val made = "android-" + UUID.randomUUID().toString().replace("-", "").take(16)
            prefs.edit().putString("page_id", made).apply()
            return made
        }

    val signedIn: Boolean get() = server.isNotEmpty() && token.isNotEmpty()
}
