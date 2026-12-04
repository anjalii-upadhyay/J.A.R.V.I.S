package com.jarvis.assistant

import java.net.URI
import java.net.URLDecoder
import java.net.URLEncoder

/** Jarvis's address as typed by the owner or sent in a jarvisapp:// link. */
object ServerAddress {
    /** "abc.ngrok-free.app/" becomes "https://abc.ngrok-free.app"; null when it is not a usable web address. */
    fun normalize(input: String?): String? {
        var text = input?.trim() ?: return null
        if (text.isEmpty()) return null
        if (!text.contains("://")) text = "https://$text"
        val uri = try { URI(text) } catch (e: Exception) { return null }
        val scheme = uri.scheme?.lowercase() ?: return null
        if (scheme != "https" && scheme != "http") return null
        val host = uri.host ?: return null
        if (host.isEmpty()) return null
        val port = if (uri.port != -1) ":${uri.port}" else ""
        val path = (uri.rawPath ?: "").trimEnd('/')
        return "$scheme://$host$port$path"
    }

    /** The live socket address: wss for https, ws for http, with the token in the query (as the page does). */
    fun socketUrl(base: String, token: String): String {
        val ws = when {
            base.startsWith("https://") -> "wss://" + base.removePrefix("https://")
            base.startsWith("http://") -> "ws://" + base.removePrefix("http://")
            else -> base
        }
        return "$ws/api/ws?t=" + URLEncoder.encode(token, "UTF-8")
    }

    /** jarvisapp://connect?url=<address> gives the new address, or null when the link is not one of ours. */
    fun fromDeepLink(link: String?): String? {
        val uri = try { URI(link ?: return null) } catch (e: Exception) { return null }
        if (uri.scheme?.lowercase() != "jarvisapp" || uri.host?.lowercase() != "connect") return null
        val query = uri.rawQuery ?: return null
        for (part in query.split('&')) {
            val eq = part.indexOf('=')
            if (eq <= 0) continue
            if (part.substring(0, eq) == "url") {
                val value = URLDecoder.decode(part.substring(eq + 1), "UTF-8")
                return normalize(value)
            }
        }
        return null
    }
}
