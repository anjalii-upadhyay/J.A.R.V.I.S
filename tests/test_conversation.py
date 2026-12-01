# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L21-104 class ClassifyTurnTests
# L107-121 class MergeTurnsTests
# L124-137 class StripMurmursTests
# L140-152 class PickTests
# ==== END FILE MAP ====
import unittest

from jarvis.voice.conversation import (
    BACKCHANNELS,
    INVITE_REPLIES,
    NUDGES,
    classify_turn,
    is_invitation,
    merge_turns,
    pick,
    strip_murmurs,
)


class ClassifyTurnTests(unittest.TestCase):
    def check(self, expected, *sentences):
        for sentence in sentences:
            with self.subTest(sentence=sentence):
                self.assertEqual(classify_turn(sentence), expected)

    def test_finished_questions_and_statements_are_answered(self):
        self.check(
            "complete",
            "What is the capital of France?",
            "Open the calculator.",
            "Tell me something funny about programmers",
            "I think that's a great idea.",
            "I'm going to skip testing and ship on Friday.",
            "What is this for?",
            "I'd love to.",
            "Yes, I think so.",
            "Hey Jarvis!",
        )

    def test_a_sentence_that_stops_on_a_connecting_word_is_still_going(self):
        self.check(
            "incomplete",
            "So I was thinking that we could build a small app and",
            "I want to go to the shop but",
            "I really like it because",
            "The problem with the",
            "Well, um",
            "It depends on whether",
            "I was talking to my.",  # even if the recognizer added a full stop
        )

    def test_weak_endings_only_count_when_there_is_no_full_stop(self):
        self.check("incomplete", "I was thinking about", "We could maybe try to")
        self.check("complete", "I think so.", "I have no idea about.")  # a full stop after them means it ended

    def test_trailing_punctuation_that_means_more_is_coming(self):
        self.check("incomplete", "Well, first of all,", "So basically...", "The thing is…", "I was going to say —")

    def test_filler_phrases_at_the_end_mean_the_thought_is_unfinished(self):
        self.check("incomplete", "It was sort of", "I mean", "It's kind of")

    def test_a_question_mark_ends_the_turn_even_after_a_hanging_word(self):
        self.check("complete", "What is that for?", "Is it going to?")

    def test_murmurs_are_noise(self):
        self.check("noise", "Hmm.", "Mm-hmm.", "Uh-huh.", "um", "Uh, hmm", "", "   ", "...")

    def test_a_short_opening_is_an_invitation_to_go_ahead(self):
        self.check(
            "invite",
            "Can I ask you something?",
            "I want to ask you something.",
            "I have a question",
            "Quick question.",
            "Could I tell you something",
            "Guess what?",
            "Listen",
        )

    def test_an_opener_that_promises_more_is_unfinished(self):
        self.check("incomplete", "Well, first of all", "I think, to be honest", "So the thing is")

    def test_a_shaky_last_word_means_the_speaker_was_cut_off_mid_word(self):
        self.assertEqual(classify_turn("The problem with they?", 0.46), "incomplete")  # "the" heard as "they?"
        self.assertEqual(classify_turn("I went to the shop end.", 0.42), "incomplete")  # "and" heard as "end"
        self.assertEqual(classify_turn("What is the capital of France?", 0.99), "complete")
        self.assertEqual(classify_turn("What is the capital of France?"), "complete")  # unknown: rely on the words

    def test_a_single_opening_word_is_the_start_of_a_sentence(self):
        self.check("incomplete", "I", "So.", "And", "Well,")
        self.check("complete", "Yes.", "Hello!", "Thanks.")

    def test_a_shaky_last_word_in_a_very_short_utterance_is_not_held(self):
        self.assertEqual(classify_turn("Hey Jarvis", 0.3), "complete")

    def test_a_murmur_is_still_just_noise_whatever_the_confidence(self):
        self.assertEqual(classify_turn("Hmm.", 0.2), "noise")

    def test_a_long_sentence_that_contains_the_question_is_not_an_invitation(self):
        text = "Can I ask you why the build keeps failing every single time I push to the main branch on Fridays?"

        self.assertFalse(is_invitation(text))
        self.assertEqual(classify_turn(text), "complete")


class MergeTurnsTests(unittest.TestCase):
    def test_the_parts_are_joined_into_one_sentence(self):
        self.assertEqual(
            merge_turns("So I was thinking that we could.", "build a small app."),
            "So I was thinking that we could build a small app.",
        )

    def test_trailing_ellipsis_dashes_and_commas_are_dropped_at_the_join(self):
        self.assertEqual(merge_turns("Well...", "it depends."), "Well it depends.")
        self.assertEqual(merge_turns("First of all,", "thank you."), "First of all thank you.")
        self.assertEqual(merge_turns("I was going to say —", "never mind."), "I was going to say never mind.")

    def test_empty_parts_are_handled(self):
        self.assertEqual(merge_turns("", "hello"), "hello")
        self.assertEqual(merge_turns("hello", ""), "hello")


class StripMurmursTests(unittest.TestCase):
    def test_murmurs_at_the_edges_are_dropped(self):
        self.assertEqual(strip_murmurs("Mm-hmm. What is the capital of France?"), "What is the capital of France?")
        self.assertEqual(strip_murmurs("Um, so I was thinking about it, uh"), "so I was thinking about it")
        self.assertEqual(strip_murmurs("Open the calculator. Uh-huh."), "Open the calculator")

    def test_words_inside_a_sentence_and_real_words_are_kept(self):
        self.assertEqual(strip_murmurs("I think hmm that works"), "I think hmm that works")
        self.assertEqual(strip_murmurs("Human beings are umpteen times better"), "Human beings are umpteen times better")
        self.assertEqual(strip_murmurs("Oh, that's lovely"), "Oh, that's lovely")

    def test_a_pure_murmur_becomes_nothing(self):
        self.assertEqual(strip_murmurs("Mm-hmm."), "")
        self.assertEqual(strip_murmurs("Hmm... uh"), "")


class PickTests(unittest.TestCase):
    def test_it_does_not_repeat_the_last_phrase_when_there_is_a_choice(self):
        for _ in range(50):
            self.assertNotEqual(pick(NUDGES, avoid=NUDGES[0]), NUDGES[0])

    def test_with_a_single_option_it_just_returns_it(self):
        self.assertEqual(pick(("Only one.",), avoid="Only one."), "Only one.")

    def test_the_phrase_lists_are_ready_to_use(self):
        for options in (BACKCHANNELS, NUDGES, INVITE_REPLIES):
            self.assertGreaterEqual(len(options), 3)
            for phrase in options:
                self.assertTrue(phrase.endswith((".", "?")))


if __name__ == "__main__":
    unittest.main()
