package com.jarvis.assistant

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class ServerAddressTest {
    @Test
    fun deepLinkGivesTheAddress() {
        assertEquals(
            "https://abc-12.ngrok-free.app",
            ServerAddress.fromDeepLink("jarvisapp://connect?url=https%3A%2F%2Fabc-12.ngrok-free.app%2F"),
        )
        assertEquals(
            "https://abc.ngrok-free.app",
            ServerAddress.fromDeepLink("jarvisapp://connect?x=1&url=https://abc.ngrok-free.app"),
        )
    }

    @Test
    fun deepLinkRejectsOthers() {
        assertNull(ServerAddress.fromDeepLink("https://connect?url=https://a.b"))
        assertNull(ServerAddress.fromDeepLink("jarvisapp://other?url=https://a.b"))
        assertNull(ServerAddress.fromDeepLink("jarvisapp://connect"))
        assertNull(ServerAddress.fromDeepLink("jarvisapp://connect?url=javascript%3Aalert(1)"))
        assertNull(ServerAddress.fromDeepLink("jarvisapp://connect?url="))
        assertNull(ServerAddress.fromDeepLink(null))
    }

    @Test
    fun normalizesTypedAddresses() {
        assertEquals("https://abc.ngrok-free.app", ServerAddress.normalize(" abc.ngrok-free.app/ "))
        assertEquals("http://192.168.1.5:8765", ServerAddress.normalize("http://192.168.1.5:8765/"))
        assertNull(ServerAddress.normalize("ftp://x.y"))
        assertNull(ServerAddress.normalize(""))
    }

    @Test
    fun socketAddress() {
        assertEquals("wss://a.b/api/ws?t=t%2Bk", ServerAddress.socketUrl("https://a.b", "t+k"))
        assertEquals("ws://10.0.0.2:8765/api/ws?t=x", ServerAddress.socketUrl("http://10.0.0.2:8765", "x"))
    }
}
