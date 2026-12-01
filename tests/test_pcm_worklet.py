# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L51-80 class PcmWorkletTests
# ==== END FILE MAP ====
"""Runs jarvis/web/static/pcm-worklet.js in Node, the way a browser's audio thread would, and checks what it produces.

The first real phone test found that it produced a single chunk and then stopped, because the code read the
size of a buffer it had just handed over. Browsers empty a buffer when it is transferred, and Node's
structuredClone does the same, so this test reproduces that.
"""

import json
import shutil
import subprocess
import unittest
from pathlib import Path

WORKLET = Path(__file__).resolve().parent.parent / "jarvis" / "web" / "static" / "pcm-worklet.js"

HARNESS = r"""
const fs = require("fs");
const vm = require("vm");

const [path, rate, seconds] = [process.argv[1], Number(process.argv[2]), Number(process.argv[3])];
const posted = [];
let Registered;
class AudioWorkletProcessor {
  constructor() {
    // A transfer detaches the original buffer, exactly as in a browser.
    this.port = { postMessage: (data, transfer) => posted.push(new Int16Array(structuredClone(data, { transfer }))) };
  }
}
vm.runInNewContext(fs.readFileSync(path, "utf8"), {
  AudioWorkletProcessor,
  registerProcessor: (name, cls) => { Registered = cls; },
  sampleRate: rate,
});
const processor = new Registered({ processorOptions: { targetRate: 16000, chunkSamples: 4096 } });
const frames = Math.floor((rate * seconds) / 128);
for (let n = 0; n < frames; n += 1) {
  const block = new Float32Array(128);
  for (let i = 0; i < 128; i += 1) block[i] = 0.5 * Math.sin((2 * Math.PI * 440 * (n * 128 + i)) / rate);
  processor.process([[block]]);
}
let peak = 0;
for (const chunk of posted) for (const value of chunk) peak = Math.max(peak, Math.abs(value));
console.log(JSON.stringify({ chunks: posted.length, lengths: [...new Set(posted.map((c) => c.length))], peak }));
"""


@unittest.skipUnless(shutil.which("node"), "Node.js is needed to run the audio worklet")
class PcmWorkletTests(unittest.TestCase):
    def run_worklet(self, sample_rate, seconds):
        result = subprocess.run(
            ["node", "-e", HARNESS, str(WORKLET), str(sample_rate), str(seconds)],
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_it_keeps_producing_chunks_after_the_first_one(self):
        report = self.run_worklet(48000, 3)

        # 3 seconds at 16 kHz is 48000 samples: eleven whole chunks of 4096.
        self.assertEqual(report["chunks"], 11)
        self.assertEqual(report["lengths"], [4096])

    def test_it_works_for_a_sample_rate_that_does_not_divide_evenly(self):
        report = self.run_worklet(44100, 3)

        self.assertEqual(report["chunks"], 11)
        self.assertEqual(report["lengths"], [4096])

    def test_the_audio_is_not_lost_or_flattened(self):
        report = self.run_worklet(48000, 1)

        # A sine of amplitude 0.5 should come out near half of full scale.
        self.assertGreater(report["peak"], 14000)
        self.assertLess(report["peak"], 17000)


if __name__ == "__main__":
    unittest.main()
