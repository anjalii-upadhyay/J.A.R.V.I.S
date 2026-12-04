package com.jarvis.assistant

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class SessionRulesTest {
    private val me = "android-abc"

    private fun state(
        status: String = "listening",
        asleep: Boolean = false,
        voiceMode: Boolean = true,
        page: String? = me,
        speech: List<String> = emptyList(),
    ) = VoiceState(status, asleep, voiceMode, page, speech)

    private fun rules() = SessionRules(me, idleMs = 20_000, graceMs = 2_500).apply { started(0) }

    @Test
    fun staysAwakeWhileListening() {
        assertNull(rules().check(state(), playing = false, now = 5_000))
    }

    @Test
    fun sleepsWhenJarvisSleeps() {
        assertEquals(SleepReason.ASLEEP, rules().check(state(asleep = true), false, 3_000))
    }

    @Test
    fun sleepsWhenVoiceModeEnds() {
        assertEquals(SleepReason.VOICE_OFF, rules().check(state(voiceMode = false, page = null), false, 3_000))
    }

    @Test
    fun sleepsWhenAnotherPageTakesOver() {
        assertEquals(SleepReason.OTHER_PAGE, rules().check(state(page = "laptop-tab"), false, 3_000))
    }

    @Test
    fun ignoresStaleStatesJustAfterWaking() {
        assertNull(rules().check(state(voiceMode = false, page = null), false, 1_000))
        assertNull(rules().check(state(asleep = true), false, 1_000))
    }

    @Test
    fun sleepsAfterTwentyQuietSeconds() {
        val r = rules()
        assertNull(r.check(state(), false, 19_000))
        assertEquals(SleepReason.IDLE, r.check(state(), false, 20_000))
    }

    @Test
    fun idleClockRestartsAfterJarvisTalks() {
        val r = rules()
        assertNull(r.check(state(status = "thinking"), false, 10_000))
        assertNull(r.check(state(status = "speaking", speech = listOf("c1")), false, 15_000))
        assertNull(r.check(state(), playing = true, now = 18_000)) // the clip still plays here
        assertNull(r.check(state(), false, 37_000))
        assertEquals(SleepReason.IDLE, r.check(state(), false, 38_000))
    }

    @Test
    fun noStateAtAllAlsoTimesOut() {
        val r = rules()
        assertNull(r.check(null, false, 10_000))
        assertEquals(SleepReason.IDLE, r.check(null, false, 20_000))
    }

    @Test
    fun parsesTheStateMessage() {
        val text = """{"type":"state","state":{"status":"listening","asleep":false,"voice_mode":true,
            "voice_page":"android-abc","wake_word":true,"speech":[{"id":"a1"},{"id":"a2"}],"messages":[]}}"""
        val parsed = VoiceState.fromMessage(text)!!
        assertEquals(state(speech = listOf("a1", "a2")), parsed)
    }

    @Test
    fun parsesNullVoicePageAndIgnoresOtherMessages() {
        val parsed = VoiceState.fromMessage("""{"type":"state","state":{"status":"online","voice_mode":false,"voice_page":null,"speech":[]}}""")!!
        assertNull(parsed.voicePage)
        assertNull(VoiceState.fromMessage("""{"type":"other"}"""))
        assertNull(VoiceState.fromMessage("not json"))
    }
}
