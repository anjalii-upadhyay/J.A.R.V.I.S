# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L20-34 class FakeOutput
# L37-41 def wait_until
# L44-46 def make_speaker
# L49-61 class SpeakableTests
# L64-95 class TakeSentencesTests
# L98-338 class SpeakerTests
# L341-379 class ClipOutputTests
# ==== END FILE MAP ====
import threading
import time
import unittest

from jarvis.voice.speech import ClipOutput, NullSpeaker, Speaker, speakable, split_sentences, take_sentences

ONE = "The first sentence is here."
TWO = "The second sentence is here."


class FakeOutput:
    def __init__(self, gate=None):
        self.writes = []
        self.closed = False
        self.opened = threading.Event()
        self._gate = gate

    def write(self, data):
        self.opened.set()
        if self._gate is not None and not self.writes:
            self._gate.wait(timeout=2)
        self.writes.append(data)

    def close(self):
        self.closed = True


def wait_until(condition, timeout=2.0):
    deadline = time.monotonic() + timeout
    while not condition() and time.monotonic() < deadline:
        time.sleep(0.01)
    return condition()


def make_speaker(synthesize, output, on_error=None):
    # 10 ms chunks and silences keep the byte counts small: 480 bytes = 10 ms at 24 kHz, 16-bit mono.
    return Speaker(synthesize, open_output=lambda: output, on_error=on_error, lead_ms=10, tail_ms=10, chunk_ms=10)


class SpeakableTests(unittest.TestCase):
    def test_markdown_code_and_links_are_not_read_aloud(self):
        text = "**Done.** See https://example.com/page and `code` ```print(1)``` now."

        self.assertEqual(speakable(text), "Done. See a link and code now.")

    def test_long_text_is_cut_at_a_sentence_end(self):
        text = "First sentence here. Second sentence here. Third sentence here."

        self.assertEqual(speakable(text, limit=45), "First sentence here. Second sentence here.")

    def test_sentences_are_split_for_streaming(self):
        self.assertEqual(split_sentences("One. Two! Three? Four"), ["One.", "Two!", "Three?", "Four"])


class TakeSentencesTests(unittest.TestCase):
    def test_a_finished_sentence_is_released_only_once_the_next_text_starts(self):
        sentences, leftover = take_sentences("I can find that for you.", final=False)
        self.assertEqual((sentences, leftover), ([], "I can find that for you."))

        sentences, leftover = take_sentences("I can find that for you. It will", final=False)
        self.assertEqual((sentences, leftover), (["I can find that for you."], "It will"))

    def test_final_flushes_everything(self):
        self.assertEqual(take_sentences("Almost done", final=True), (["Almost done"], ""))

    def test_very_short_pieces_are_joined_to_the_next_sentence(self):
        sentences, leftover = take_sentences("Well. That was quite something. And", final=False)

        self.assertEqual(sentences, ["Well. That was quite something."])
        self.assertEqual(leftover, "And")

    def test_abbreviations_and_numbers_do_not_end_a_sentence(self):
        sentences, _ = take_sentences("I spoke with Dr. Stark about it. Then", final=False)
        self.assertEqual(sentences, ["I spoke with Dr. Stark about it."])

        sentences, _ = take_sentences("It costs about 3.5 dollars today. Then", final=False)
        self.assertEqual(sentences, ["It costs about 3.5 dollars today."])

    def test_a_long_run_on_sentence_is_split_at_a_comma(self):
        text = "Honestly, this is a very long sentence that keeps going and going, with plenty more words still to come after it"

        sentences, leftover = take_sentences(text, final=False)

        self.assertEqual(len(sentences), 1)
        self.assertTrue(sentences[0].endswith(","))
        self.assertTrue(leftover.startswith("with plenty"))


class SpeakerTests(unittest.TestCase):
    def test_plays_lead_in_then_each_sentence_in_order_then_tail(self):
        output = FakeOutput()
        audio = {ONE: b"A" * 960, TWO: b"B" * 960}
        speaker = make_speaker(lambda sentence: audio[sentence], output)

        speaker.say(f"{ONE} {TWO}")

        self.assertTrue(wait_until(lambda: not speaker.is_busy() and output.closed))
        self.assertEqual(b"".join(output.writes), bytes(480) + b"A" * 960 + b"B" * 960 + bytes(480))

    def test_playback_starts_before_the_reply_has_finished_arriving(self):
        output = FakeOutput()
        speaker = make_speaker(lambda sentence: b"A" * 480, output)
        stream = speaker.begin()

        stream.add(ONE + " The second")  # the first sentence is complete, the second is still arriving

        self.assertTrue(output.opened.wait(timeout=2))  # it is already playing
        self.assertTrue(speaker.is_busy())
        stream.add(" sentence is here too.")
        stream.finish()
        self.assertTrue(wait_until(lambda: not speaker.is_busy() and output.closed))
        self.assertEqual(b"".join(output.writes).count(b"A" * 480), 2)

    def test_a_stream_can_be_given_text_one_word_at_a_time(self):
        output = FakeOutput()
        spoken = []
        speaker = make_speaker(lambda sentence: spoken.append(sentence) or b"A" * 480, output)
        stream = speaker.begin()

        for word in f"{ONE} {TWO}".split(" "):
            stream.add(word + " ")
        stream.finish()

        self.assertTrue(wait_until(lambda: not speaker.is_busy() and output.closed))
        self.assertEqual(spoken, [ONE, TWO])

    def test_end_sentence_lets_the_next_text_start_a_new_sentence(self):
        output = FakeOutput()
        spoken = []
        speaker = make_speaker(lambda sentence: spoken.append(sentence) or b"A" * 480, output)
        stream = speaker.begin()

        stream.add("I'll calculate that for you right now")
        stream.end_sentence()
        stream.add(" Approve it on screen when you're ready.")
        stream.finish()

        self.assertTrue(wait_until(lambda: not speaker.is_busy() and output.closed))
        self.assertEqual(spoken, ["I'll calculate that for you right now.", "Approve it on screen when you're ready."])

    def test_is_busy_from_the_moment_a_reply_begins_until_it_has_played(self):
        gate = threading.Event()
        output = FakeOutput(gate)
        speaker = make_speaker(lambda sentence: b"A" * 480, output)

        self.assertFalse(speaker.is_busy())
        stream = speaker.begin()
        self.assertTrue(speaker.is_busy())  # nothing to say yet, but Jarvis is already working on it
        stream.add(ONE)
        stream.finish()
        self.assertTrue(output.opened.wait(timeout=2))
        self.assertTrue(speaker.is_busy())
        gate.set()

        self.assertTrue(wait_until(lambda: not speaker.is_busy()))
        self.assertEqual(speaker.audio_count, 1)

    def test_stop_cuts_off_playback_and_drops_the_rest(self):
        gate = threading.Event()
        output = FakeOutput(gate)
        speaker = make_speaker(lambda sentence: b"B" * 960, output)

        speaker.say(f"{ONE} {TWO}")
        self.assertTrue(output.opened.wait(timeout=2))
        speaker.stop()
        gate.set()

        self.assertTrue(wait_until(lambda: not speaker.is_busy() and output.closed))
        self.assertNotIn(b"B", b"".join(output.writes))

    def test_an_interrupted_reply_does_not_keep_making_audio_for_sentences_nobody_will_hear(self):
        gate = threading.Event()
        output = FakeOutput(gate)
        made = []
        speaker = make_speaker(lambda sentence: made.append(sentence) or b"A" * 480, output)
        sentences = [f"This is sentence number {n} of a long story." for n in range(1, 7)]

        speaker.say(" ".join(sentences))
        self.assertTrue(output.opened.wait(timeout=2))  # the first sentence is playing
        speaker.stop()
        gate.set()
        self.assertTrue(wait_until(lambda: not speaker.is_busy()))
        time.sleep(0.2)

        self.assertLessEqual(len(made), 2)  # the one playing, and at most the one prepared after it

    def test_text_added_after_a_stop_is_ignored(self):
        output = FakeOutput()
        speaker = make_speaker(lambda sentence: b"A" * 480, output)
        stream = speaker.begin()

        speaker.stop()
        stream.add(ONE)
        stream.finish()

        self.assertTrue(wait_until(lambda: not speaker.is_busy()))
        self.assertEqual(output.writes, [])

    def test_speaking_works_again_after_a_stop(self):
        outputs = [FakeOutput(), FakeOutput()]
        opened = iter(outputs)
        speaker = Speaker(
            lambda sentence: b"C" * 480,
            open_output=lambda: next(opened),
            lead_ms=10,
            tail_ms=10,
            chunk_ms=10,
        )

        speaker.stop()
        speaker.say("Still works fine after that.")

        self.assertTrue(wait_until(lambda: not speaker.is_busy() and outputs[0].closed))
        self.assertIn(b"C" * 480, outputs[0].writes)

    def test_a_broken_voice_is_reported_and_does_not_stick_in_busy(self):
        errors = []

        def broken(_sentence):
            raise RuntimeError("no voice files")

        speaker = make_speaker(broken, FakeOutput(), on_error=errors.append)

        speaker.say("Hello there, my friend.")

        self.assertTrue(wait_until(lambda: not speaker.is_busy()))
        self.assertEqual([str(error) for error in errors], ["no voice files"])

    def test_prepared_phrases_play_instantly_without_synthesis(self):
        output = FakeOutput()
        calls = []
        speaker = make_speaker(lambda sentence: calls.append(sentence) or b"P" * 480, output)
        speaker.prepare(["Hmm."])
        calls.clear()

        speaker.say_prepared()

        self.assertTrue(wait_until(lambda: not speaker.is_busy() and output.closed))
        self.assertEqual(calls, [])
        self.assertIn(b"P" * 480, output.writes)

    def test_a_filler_jumps_in_front_of_a_reply_that_has_not_made_a_sound_yet(self):
        output = FakeOutput()
        release = threading.Event()

        def synthesize(sentence):
            if sentence == "Hmm.":
                return b"P" * 480
            release.wait(timeout=2)  # the real answer is slow to make
            return b"A" * 480

        speaker = make_speaker(synthesize, output)
        speaker.prepare(["Hmm."])
        stream = speaker.begin()
        stream.add(ONE + " More")
        time.sleep(0.15)  # the reply is open and waiting for its first sentence

        speaker.say_prepared()
        self.assertTrue(output.opened.wait(timeout=2))  # the filler is heard without waiting for the answer
        self.assertNotIn(b"A" * 480, output.writes)
        release.set()
        stream.finish()

        self.assertTrue(wait_until(lambda: not speaker.is_busy() and output.closed))
        joined = b"".join(output.writes)
        self.assertLess(joined.index(b"P" * 480), joined.index(b"A" * 480))

    def test_no_filler_is_added_once_the_reply_is_already_audible(self):
        output = FakeOutput()
        speaker = make_speaker(lambda sentence: b"A" * 480 if sentence != "Hmm." else b"P" * 480, output)
        speaker.prepare(["Hmm."])
        stream = speaker.begin()
        stream.add(ONE + " More")
        self.assertTrue(output.opened.wait(timeout=2))

        speaker.say_prepared()
        stream.finish()

        self.assertTrue(wait_until(lambda: not speaker.is_busy() and output.closed))
        self.assertNotIn(b"P" * 480, output.writes)

    def test_a_quiet_group_is_made_quieter_and_only_plays_when_jarvis_is_silent(self):
        output = FakeOutput()
        loud = (1000).to_bytes(2, "little", signed=True) * 240
        speaker = make_speaker(lambda sentence: loud, output)
        speaker.prepare(["Mm-hmm."], group="backchannel", volume=0.5)

        self.assertTrue(speaker.say_prepared("backchannel"))

        self.assertTrue(wait_until(lambda: not speaker.is_busy() and output.closed))
        quiet = (500).to_bytes(2, "little", signed=True) * 240
        self.assertIn(quiet, output.writes)

    def test_a_backchannel_never_talks_over_a_reply(self):
        gate = threading.Event()
        output = FakeOutput(gate)
        speaker = make_speaker(lambda sentence: b"A" * 480, output)
        speaker.prepare(["Mm-hmm."], group="backchannel", volume=0.5)
        speaker.say(ONE)
        self.assertTrue(output.opened.wait(timeout=2))

        self.assertFalse(speaker.say_prepared("backchannel"))  # busy: nothing is added
        gate.set()
        self.assertTrue(wait_until(lambda: not speaker.is_busy()))

    def test_an_unknown_group_plays_nothing(self):
        speaker = make_speaker(lambda sentence: b"A" * 480, FakeOutput())

        self.assertFalse(speaker.say_prepared("backchannel"))

    def test_nothing_happens_when_no_phrase_was_prepared(self):
        output = FakeOutput()
        speaker = make_speaker(lambda sentence: b"A" * 480, output)

        speaker.say_prepared()

        self.assertFalse(speaker.is_busy())

    def test_the_silent_speaker_accepts_every_call(self):
        speaker = NullSpeaker()
        stream = speaker.begin()
        stream.add("Hello.")
        stream.end_sentence()
        stream.finish()
        speaker.say("Hi.")
        speaker.say_prepared()
        speaker.stop()

        self.assertFalse(speaker.is_busy())


class ClipOutputTests(unittest.TestCase):
    def make_output(self, aborted=lambda: False):
        self.published, self.waited = [], []
        return ClipOutput(
            lambda wav, seconds: self.published.append((wav, seconds)) or f"clip{len(self.published)}",
            lambda clip_id, seconds: self.waited.append(clip_id),
            aborted,
        )

    def test_each_flush_publishes_a_clip_straight_away(self):
        output = self.make_output()

        output.write(bytes(480))
        output.flush()
        self.assertEqual(len(self.published), 1)  # the phone can start playing this one already
        output.write(bytes(960))
        output.flush()
        output.close()

        self.assertEqual(len(self.published), 2)
        self.assertEqual(self.waited, ["clip2"])  # only the last clip is waited for
        wav, seconds = self.published[0]
        self.assertTrue(wav.startswith(b"RIFF") and wav[8:12] == b"WAVE")
        self.assertAlmostEqual(seconds, 0.01)

    def test_a_cut_off_reply_publishes_nothing_more(self):
        output = self.make_output(aborted=lambda: True)

        output.write(bytes(480))
        output.close()

        self.assertEqual(self.published, [])
        self.assertEqual(self.waited, [])

    def test_it_adds_no_silence_of_its_own(self):
        output = self.make_output()

        self.assertEqual(output.lead_ms, 0)
        self.assertEqual(output.tail_ms, 0)


if __name__ == "__main__":
    unittest.main()
