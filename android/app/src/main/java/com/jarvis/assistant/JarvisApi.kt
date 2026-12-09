package com.jarvis.assistant

import okhttp3.Call
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONObject
import java.io.IOException
import java.util.concurrent.TimeUnit

/** A refusal from Jarvis (HTTP status and its error text). */
class JarvisRefused(val code: Int, message: String, val state: JSONObject?) : IOException(message)

/** Plain requests to Jarvis, with the headers the phone page sends. */
class JarvisApi(private val prefs: Prefs) {
    companion object {
        val client: OkHttpClient = OkHttpClient.Builder()
            .connectTimeout(6, TimeUnit.SECONDS)
            .readTimeout(15, TimeUnit.SECONDS)
            .pingInterval(20, TimeUnit.SECONDS)
            .build()
        private val JSON = "application/json".toMediaType()
        private val META_TOKEN = Regex("""<meta\s+name="jarvis-token"\s+content="([^"]+)"""")
    }

    fun headers(builder: Request.Builder): Request.Builder {
        builder.header("X-Jarvis-Token", prefs.token)
            .header("X-Jarvis-Voice", "browser")
            .header("X-Jarvis-Page", prefs.pageId)
            .header("ngrok-skip-browser-warning", "1")
        if (prefs.cookie.isNotEmpty()) builder.header("Cookie", prefs.cookie)
        return builder
    }

    /** POST a JSON body to an /api route; returns the JSON answer (Jarvis's state for the microphone routes). */
    fun post(route: String, body: JSONObject = JSONObject()): JSONObject {
        val request = headers(Request.Builder().url(prefs.server + route))
            .post(body.toString().toRequestBody(JSON))
            .build()
        client.newCall(request).execute().use { response ->
            val text = response.body?.string() ?: ""
            val json = try { JSONObject(text) } catch (e: Exception) { JSONObject() }
            if (!response.isSuccessful) {
                throw JarvisRefused(response.code, json.optString("error", "HTTP ${response.code}"), json.optJSONObject("state"))
            }
            return json
        }
    }

    /**
     * GET an /api route and return the body text. [readTimeoutSeconds] is for long polls (the other calls keep the
     * shared 15 s); [onCall] hands over the call so the caller can cancel it (e.g. the address changed).
     */
    fun get(route: String, readTimeoutSeconds: Long = 15, onCall: (Call) -> Unit = {}): String {
        val request = headers(Request.Builder().url(prefs.server + route)).get().build()
        val call = client.newBuilder().readTimeout(readTimeoutSeconds, TimeUnit.SECONDS).build().newCall(request)
        onCall(call)
        call.execute().use { response ->
            val text = response.body?.string() ?: ""
            if (!response.isSuccessful) {
                val json = try { JSONObject(text) } catch (e: Exception) { JSONObject() }
                throw JarvisRefused(response.code, json.optString("error", "HTTP ${response.code}"), null)
            }
            return text
        }
    }

    /**
     * Signs in with the PIN. Jarvis answers with a long-lived device token ({"token": ...}); an older Jarvis only
     * sets a session cookie, and then the page token is read from the console page the cookie opens.
     */
    fun signIn(server: String, pin: String) {
        val body = JSONObject().put("pin", pin).put("device", "Android app")
        val request = Request.Builder().url("$server/api/login")
            .header("ngrok-skip-browser-warning", "1")
            .post(body.toString().toRequestBody(JSON))
            .build()
        var token: String
        var cookie = ""
        client.newCall(request).execute().use { response ->
            val text = response.body?.string() ?: ""
            val json = try { JSONObject(text) } catch (e: Exception) { JSONObject() }
            if (!response.isSuccessful) {
                throw JarvisRefused(response.code, json.optString("error", "Sign-in failed (HTTP ${response.code})."), null)
            }
            if (json.optString("role", "owner") == "guest") throw JarvisRefused(403, "That is the guest PIN.", null)
            token = json.optString("token", "")
            for (header in response.headers("Set-Cookie")) {
                val pair = header.substringBefore(';').trim()
                if (pair.startsWith("jarvis_session=")) cookie = pair
            }
        }
        if (token.isEmpty()) {
            if (cookie.isEmpty()) throw IOException("Jarvis gave neither a token nor a session.")
            token = pageToken(server, cookie)
        }
        prefs.server = server
        prefs.token = token
        prefs.cookie = cookie
    }

    /** The token embedded in the console page (<meta name="jarvis-token">). */
    private fun pageToken(server: String, cookie: String): String {
        val request = Request.Builder().url("$server/")
            .header("Cookie", cookie)
            .header("ngrok-skip-browser-warning", "1")
            .build()
        client.newCall(request).execute().use { response ->
            val html = response.body?.string() ?: ""
            return META_TOKEN.find(html)?.groupValues?.get(1)
                ?: throw IOException("Signed in, but the Jarvis page had no token.")
        }
    }
}
