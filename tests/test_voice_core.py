# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L46-76 class VoiceCoreTests
# ==== END FILE MAP ====
"""Runs jarvis/web/static/voice-core.js in Node: the helpers the phone uses to read reply clips and send microphone audio."""

import json
import shutil
import subprocess
import unittest
from pathlib import Path

WEB_UI = Path(__file__).resolve().parent.parent / "jarvis" / "web" / "static"

SCRIPT = r"""
const core = require(process.argv[1]);
const results = {};

// A clip message: [id length][id][WAV]. 44 bytes is the smallest WAV header.
const wav = new Uint8Array(60).fill(7);
const id = "abc123";
const message = new Uint8Array(1 + id.length + wav.length);
message[0] = id.length;
message.set(new TextEncoder().encode(id), 1);
message.set(wav, 1 + id.length);
const parsed = core.parseClipMessage(message.buffer);
results.parsed = { id: parsed.id, wavLength: parsed.wav.byteLength, firstByte: new Uint8Array(parsed.wav)[0] };
results.tooShort = core.parseClipMessage(new Uint8Array([3, 97]).buffer);
results.noId = core.parseClipMessage(new Uint8Array(100).buffer);

results.startNow = core.nextStartTime(10, 0);
results.startAfterPrevious = core.nextStartTime(10, 12.5);
results.neverInThePast = core.nextStartTime(10, 3) >= 10;

const joined = core.joinChunks([new Uint8Array([1, 2]).buffer, new Uint8Array([3]).buffer, new Uint8Array([4, 5]).buffer]);
results.joined = Array.from(joined);
results.joinedEmpty = core.joinChunks([]).length;

results.silence = core.peakLevel(new Int16Array(100));
results.loud = core.peakLevel(new Int16Array([0, -16384, 100]));
results.fullScale = core.peakLevel(new Int16Array([-32768]));
console.log(JSON.stringify(results));
"""


@unittest.skipUnless(shutil.which("node"), "Node.js is needed to run the browser helpers")
class VoiceCoreTests(unittest.TestCase):
    def setUp(self):
        result = subprocess.run(
            ["node", "-e", SCRIPT, str(WEB_UI / "voice-core.js")],
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.results = json.loads(result.stdout)

    def test_a_reply_clip_message_is_split_into_its_id_and_audio(self):
        self.assertEqual(self.results["parsed"], {"id": "abc123", "wavLength": 60, "firstByte": 7})

    def test_broken_clip_messages_are_ignored(self):
        self.assertIsNone(self.results["tooShort"])
        self.assertIsNone(self.results["noId"])

    def test_clips_follow_each_other_without_a_gap_and_never_start_in_the_past(self):
        self.assertAlmostEqual(self.results["startNow"], 10.03)
        self.assertEqual(self.results["startAfterPrevious"], 12.5)
        self.assertTrue(self.results["neverInThePast"])

    def test_queued_chunks_are_joined_in_order(self):
        self.assertEqual(self.results["joined"], [1, 2, 3, 4, 5])
        self.assertEqual(self.results["joinedEmpty"], 0)

    def test_the_microphone_level_runs_from_silence_to_full_scale(self):
        self.assertEqual(self.results["silence"], 0)
        self.assertAlmostEqual(self.results["loud"], 0.5)
        self.assertEqual(self.results["fullScale"], 1)


if __name__ == "__main__":
    unittest.main()
