package com.jarvis.assistant

import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class PhoneProtocolTest {
    private fun args(json: String) = JSONObject(json)

    // ---- the poll answer ----

    @Test
    fun parsesQueuedCommands() {
        val text = """{"commands": [
            {"id": "a1", "cmd": "torch_on", "args": {"seconds": 20}},
            {"id": "b2", "cmd": "status"}
        ]}"""
        val commands = PhoneProtocol.parsePoll(text)
        assertEquals(2, commands.size)
        assertEquals("a1", commands[0].id)
        assertEquals("torch_on", commands[0].cmd)
        assertEquals(20, commands[0].args.getInt("seconds"))
        assertEquals("status", commands[1].cmd)
        assertEquals(0, commands[1].args.length())
    }

    @Test
    fun emptyAnswersGiveNoCommands() {
        assertTrue(PhoneProtocol.parsePoll("""{"commands": []}""").isEmpty())
        assertTrue(PhoneProtocol.parsePoll("{}").isEmpty())
    }

    @Test
    fun skipsEntriesWithoutIdOrCommand() {
        val text = """{"commands": [{"cmd": "torch_on"}, {"id": "x"}, {"id": " ", "cmd": "ring"}, {"id": "ok", "cmd": "ring"}]}"""
        val commands = PhoneProtocol.parsePoll(text)
        assertEquals(1, commands.size)
        assertEquals("ok", commands[0].id)
    }

    @Test(expected = Exception::class)
    fun badJsonThrowsSoTheLoopBacksOff() {
        PhoneProtocol.parsePoll("<html>ngrok warning</html>")
    }

    // ---- arguments ----

    @Test
    fun alarmHourAndMinuteAreClamped() {
        assertEquals(23, PhoneProtocol.hour(args("""{"hour": 30}""")))
        assertEquals(0, PhoneProtocol.hour(args("""{"hour": -2}""")))
        assertEquals(7, PhoneProtocol.hour(args("""{"hour": "7"}""")))
        assertNull(PhoneProtocol.hour(args("{}")))
        assertEquals(59, PhoneProtocol.minute(args("""{"minute": 99}""")))
        assertEquals(0, PhoneProtocol.minute(args("{}")))
        assertEquals(30, PhoneProtocol.minute(args("""{"minute": 30.4}""")))
    }

    @Test
    fun timerSecondsAreClamped() {
        assertEquals(1, PhoneProtocol.timerSeconds(args("""{"seconds": 0}""")))
        assertEquals(86_400, PhoneProtocol.timerSeconds(args("""{"seconds": 999999}""")))
        assertEquals(300, PhoneProtocol.timerSeconds(args("""{"seconds": 300}""")))
        assertNull(PhoneProtocol.timerSeconds(args("""{"seconds": "soon"}""")))
        assertNull(PhoneProtocol.timerSeconds(args("{}")))
    }

    @Test
    fun volumeLevelIsClampedAndMapsToAStreamIndex() {
        assertEquals(100, PhoneProtocol.level(args("""{"level": 250}""")))
        assertEquals(0, PhoneProtocol.level(args("""{"level": -5}""")))
        assertNull(PhoneProtocol.level(args("{}")))
        assertEquals(15, PhoneProtocol.volumeIndex(100, 15))
        assertEquals(0, PhoneProtocol.volumeIndex(0, 15))
        assertEquals(8, PhoneProtocol.volumeIndex(50, 15))
        assertEquals(1, PhoneProtocol.volumeIndex(1, 15)) // never muted by rounding
        assertEquals(0, PhoneProtocol.volumeIndex(50, 0))
    }

    @Test
    fun ringSecondsDefaultAndClamp() {
        assertEquals(20, PhoneProtocol.ringSeconds(args("{}")))
        assertEquals(5, PhoneProtocol.ringSeconds(args("""{"seconds": 1}""")))
        assertEquals(60, PhoneProtocol.ringSeconds(args("""{"seconds": 600}""")))
        assertEquals(30, PhoneProtocol.ringSeconds(args("""{"seconds": 30}""")))
    }

    @Test
    fun torchAutoOffIsOptional() {
        assertNull(PhoneProtocol.torchSeconds(args("{}")))
        assertNull(PhoneProtocol.torchSeconds(args("""{"seconds": 0}""")))
        assertEquals(20, PhoneProtocol.torchSeconds(args("""{"seconds": 20}""")))
    }

    @Test
    fun labelIsTrimmedAndShortened() {
        assertEquals("", PhoneProtocol.label(args("{}")))
        assertEquals("", PhoneProtocol.label(args("""{"label": null}""")))
        assertEquals("gym", PhoneProtocol.label(args("""{"label": "  gym "}""")))
        assertEquals(60, PhoneProtocol.label(JSONObject().put("label", "x".repeat(100))).length)
    }

    // ---- battery and place ----

    @Test
    fun batteryPercentAndCharging() {
        assertEquals(62, PhoneProtocol.batteryPercent(62, 100))
        assertEquals(50, PhoneProtocol.batteryPercent(127, 254))
        assertEquals(-1, PhoneProtocol.batteryPercent(-1, 100))
        assertEquals(-1, PhoneProtocol.batteryPercent(50, 0))
        assertTrue(PhoneProtocol.isCharging(status = 2, plugged = 1))
        assertTrue(PhoneProtocol.isCharging(status = 5, plugged = 0)) // full
        assertTrue(PhoneProtocol.isCharging(status = 3, plugged = 2)) // plugged in, not charging
        assertFalse(PhoneProtocol.isCharging(status = 3, plugged = 0))
    }

    @Test
    fun bestFixPrefersTheNewestUnlessACloseOneIsMoreExact() {
        val old = Fix(1.0, 1.0, 5f, 1_000_000)
        val newest = Fix(2.0, 2.0, 40f, 1_500_000)
        assertEquals(newest, PhoneProtocol.bestFix(listOf(old, newest))) // old is far older
        val closeButExact = Fix(3.0, 3.0, 10f, 1_450_000) // 50 s older, better accuracy
        assertEquals(closeButExact, PhoneProtocol.bestFix(listOf(newest, closeButExact)))
        assertNull(PhoneProtocol.bestFix(emptyList()))
    }

    @Test
    fun anUnknownAccuracyDoesNotBeatAKnownOne() {
        val known = Fix(1.0, 1.0, 30f, 100)
        val unknown = Fix(2.0, 2.0, -1f, 100)
        assertEquals(known, PhoneProtocol.bestFix(listOf(unknown, known)))
    }

    // ---- results ----

    @Test
    fun successResultJson() {
        val data = JSONObject().put("battery", 62).put("charging", true).put("lat", 18.5).put("lon", 73.8).put("acc", 12)
        val json = PhoneResult.success(data).toJson("abc123")
        assertEquals("abc123", json.getString("id"))
        assertTrue(json.getBoolean("ok"))
        assertEquals(62, json.getJSONObject("data").getInt("battery"))
        assertTrue(json.getJSONObject("data").getBoolean("charging"))
        assertEquals("", json.getString("error"))
    }

    @Test
    fun failureResultJsonCarriesTheSpeakableSentence() {
        val json = PhoneResult.failure(PhoneText.NEED_DND).toJson("f00")
        assertFalse(json.getBoolean("ok"))
        assertEquals("Do Not Disturb access isn't allowed for the Jarvis app yet.", json.getString("error"))
        assertEquals(0, json.getJSONObject("data").length())
    }

    // ---- retry delays ----

    @Test
    fun backoffDoublesFromTwoToThirtySecondsAndResets() {
        val backoff = Backoff()
        val seen = List(7) { backoff.nextDelay() }
        assertEquals(listOf(2_000L, 4_000L, 8_000L, 16_000L, 30_000L, 30_000L, 30_000L), seen)
        backoff.reset()
        assertEquals(2_000L, backoff.nextDelay())
    }
}
