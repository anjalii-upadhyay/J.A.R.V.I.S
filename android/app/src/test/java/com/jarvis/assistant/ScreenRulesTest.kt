package com.jarvis.assistant

import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class ScreenRulesTest {
    private fun node(
        text: String = "", desc: String = "", id: String = "", clickable: Boolean = false, editable: Boolean = false,
        top: Int = 0, left: Int = 0,
    ) = UiNode(text, desc, id, clickable, editable, false, false, left, top, left + 100, top + 50)

    // ---- apps Jarvis stays out of ----

    @Test
    fun moneyPasswordAndSettingsAppsAreRefused() {
        for (name in listOf(
            "net.one97.paytm", "com.phonepe.app", "com.google.android.apps.nbu.paisa.user", "in.org.npci.upiapp",
            "com.sbi.SBIFreedomPlus.bank", "com.google.android.apps.walletnfcrel", "com.bitwarden.mobile",
            "com.google.android.apps.authenticator2", "com.android.settings", "com.google.android.permissioncontroller",
        )) {
            assertTrue(name, ScreenRules.isSensitive(name))
        }
    }

    @Test
    fun ordinaryAppsAreNotRefused() {
        for (name in listOf("com.whatsapp", "org.telegram.messenger", "com.google.android.apps.maps", "com.android.chrome", "")) {
            assertFalse(name, ScreenRules.isSensitive(name))
        }
    }

    // ---- finding an app by its spoken name ----

    private val apps = listOf(
        "WhatsApp" to "com.whatsapp",
        "WhatsApp Business" to "com.whatsapp.w4b",
        "Chrome" to "com.android.chrome",
        "Google Maps" to "com.google.android.apps.maps",
        "Phone" to "com.android.dialer",
    )

    @Test
    fun anExactNameWinsOverALongerOne() {
        assertEquals("com.whatsapp", ScreenRules.bestApp("whatsapp", apps)?.second)
        assertEquals("com.whatsapp", ScreenRules.bestApp("What's App", apps)?.second)
        assertEquals("com.whatsapp.w4b", ScreenRules.bestApp("WhatsApp Business", apps)?.second)
    }

    @Test
    fun aPartOfTheNameStillFindsIt() {
        assertEquals("com.google.android.apps.maps", ScreenRules.bestApp("maps", apps)?.second)
        assertEquals("com.android.chrome", ScreenRules.bestApp("open chrome browser", apps)?.second)
    }

    @Test
    fun anUnknownNameFindsNothing() {
        assertNull(ScreenRules.bestApp("snapchat", apps))
        assertNull(ScreenRules.bestApp("  ", apps))
        assertNull(ScreenRules.bestApp("anything", emptyList()))
    }

    // ---- matching what to tap ----

    @Test
    fun anExactMatchBeatsAContainedOne() {
        val nodes = listOf(node(text = "Send voice message", top = 10), node(text = "Send", top = 500), node(desc = "send", top = 300))
        val found = ScreenRules.findByText(nodes, "send")
        assertEquals(3, found.size)
        assertEquals(300, found[0].top) // the two exact ones first, top to bottom
        assertEquals(500, found[1].top)
        assertEquals("Send voice message", found[2].text)
    }

    @Test
    fun matchingIgnoresCaseAndAnEmptyQueryMatchesNothing() {
        assertEquals(2, ScreenRules.match(node(text = "Search"), "  SEARCH "))
        assertEquals(1, ScreenRules.match(node(desc = "New chat"), "chat"))
        assertEquals(0, ScreenRules.match(node(text = "Search"), ""))
        assertEquals(0, ScreenRules.match(node(text = "Search"), "mute"))
    }

    @Test
    fun aViewIdMatchesWithOrWithoutThePackagePart() {
        val nodes = listOf(node(id = "entry"), node(id = "send"), node(id = "conversations_row"))
        assertEquals(1, ScreenRules.findById(nodes, "send").size)
        assertEquals(1, ScreenRules.findById(nodes, "com.whatsapp:id/send").size)
        assertTrue(ScreenRules.findById(nodes, "").isEmpty())
        assertTrue(ScreenRules.findById(nodes, "sen").isEmpty())
    }

    // ---- swipes ----

    @Test
    fun scrollingDownMovesTheFingerUp() {
        val down = ScreenRules.swipe("down", 1000, 2000)!!
        assertTrue(down[3] < down[1])
        assertEquals(down[0], down[2])
        val up = ScreenRules.swipe("UP", 1000, 2000)!!
        assertTrue(up[3] > up[1])
        val right = ScreenRules.swipe("right", 1000, 2000)!!
        assertTrue(right[2] < right[0])
        val left = ScreenRules.swipe("left", 1000, 2000)!!
        assertTrue(left[2] > left[0])
    }

    @Test
    fun aSwipeStaysOnTheScreen() {
        for (direction in listOf("up", "down", "left", "right")) {
            val s = ScreenRules.swipe(direction, 1080, 2408)!!
            assertTrue(s[0] in 0..1080 && s[2] in 0..1080)
            assertTrue(s[1] in 0..2408 && s[3] in 0..2408)
        }
        assertNull(ScreenRules.swipe("sideways", 1080, 2408))
    }

    // ---- screenshots ----

    @Test
    fun aBigScreenshotIsScaledDownKeepingItsShape() {
        assertEquals(720 to 1600, ScreenRules.scaledSize(1080, 2400))
        assertEquals(1600 to 720, ScreenRules.scaledSize(2400, 1080))
        assertEquals(500 to 800, ScreenRules.scaledSize(500, 800))
        val (w, h) = ScreenRules.scaledSize(5, 4000)
        assertTrue(w >= 1 && h == 1600)
    }

    // ---- the screen as JSON for the laptop ----

    @Test
    fun theScreenIsWrittenCompactly() {
        val nodes = listOf(
            UiNode("Hi there", "", "message_text", false, false, false, false, 10, 20, 300, 80),
            UiNode("", "Send", "send", true, false, false, false, 900, 2200, 1000, 2300),
            UiNode("", "", "entry", true, true, true, true, 0, 2200, 880, 2300),
        )
        val list = JSONArray(ScreenRules.nodesJson(nodes))
        assertEquals(3, list.length())
        val first = list.getJSONObject(0)
        assertEquals("Hi there", first.getString("t"))
        assertFalse(first.has("d"))
        assertFalse(first.has("c"))
        assertEquals(300, first.getJSONArray("b").getInt(2))
        val send = list.getJSONObject(1)
        assertEquals("Send", send.getString("d"))
        assertEquals(1, send.getInt("c"))
        val entry = list.getJSONObject(2)
        assertEquals(1, entry.getInt("e"))
        assertEquals(1, entry.getInt("f"))
        assertEquals(1, entry.getInt("h")) // the box is empty: its text is a hint, not a message
        assertFalse(entry.has("t"))
    }

    @Test
    fun theScreenIsCutAtTheNodeLimit() {
        val many = List(ScreenRules.MAX_NODES + 40) { node(text = "row $it", top = it) }
        assertEquals(ScreenRules.MAX_NODES, JSONArray(ScreenRules.nodesJson(many)).length())
    }

    @Test
    fun centresAreInTheMiddle() {
        val n = UiNode("x", "", "", false, false, false, false, 100, 200, 300, 400)
        assertEquals(200, n.centerX)
        assertEquals(300, n.centerY)
    }

    // ---- the command arguments ----

    @Test
    fun textArgumentsAreTrimmedAndTypedTextIsNot() {
        val args = JSONObject().put("text", "  hello ").put("n", 5)
        assertEquals("hello", PhoneProtocol.text(args, "text", 100))
        assertEquals("  hello ", PhoneProtocol.typed(args, "text", 100))
        assertEquals("he", PhoneProtocol.text(args, "text", 2))
        assertEquals("", PhoneProtocol.text(args, "n", 10)) // a number is not text
        assertEquals("", PhoneProtocol.text(args, "missing", 10))
    }

    @Test
    fun theTapIndexIsNeverNegative() {
        assertEquals(0, PhoneProtocol.index(JSONObject()))
        assertEquals(0, PhoneProtocol.index(JSONObject().put("index", -3)))
        assertEquals(2, PhoneProtocol.index(JSONObject().put("index", "2")))
        assertNotNull(PhoneProtocol.index(JSONObject().put("index", 999)))
        assertEquals(50, PhoneProtocol.index(JSONObject().put("index", 999)))
    }

    @Test
    fun theScreenCommandsAreTheOnesTheLaptopMayAsk() {
        for (name in listOf("screen", "screenshot", "open_app", "back", "home", "recents", "tap", "type", "scroll")) {
            assertTrue(name, ScreenCommands.handles(name))
        }
        for (name in listOf("torch_on", "install", "shell", "")) assertFalse(name, ScreenCommands.handles(name))
    }
}
