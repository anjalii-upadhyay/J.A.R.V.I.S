"use strict";

// Runs on the browser's audio thread. Takes the microphone at whatever rate the device uses (usually 44.1 or
// 48 kHz), averages it down to 16 kHz, converts to 16-bit samples and hands back a chunk every ~256 ms.
class PcmCapture extends AudioWorkletProcessor {
  constructor(options) {
    super();
    const settings = options.processorOptions || {};
    this.step = sampleRate / (settings.targetRate || 16000); // input samples per output sample, may be fractional
    this.phase = 0;
    this.sum = 0;
    this.count = 0;
    this.chunkSamples = settings.chunkSamples || 4096;
    this.chunk = new Int16Array(this.chunkSamples);
    this.filled = 0;
  }

  process(inputs) {
    const channel = inputs[0] && inputs[0][0];
    if (!channel) return true;
    for (let i = 0; i < channel.length; i += 1) {
      this.sum += channel[i];
      this.count += 1;
      this.phase += 1;
      if (this.phase >= this.step) {
        this.phase -= this.step;
        const average = Math.max(-1, Math.min(1, this.sum / this.count));
        this.chunk[this.filled] = average < 0 ? average * 32768 : average * 32767;
        this.filled += 1;
        this.sum = 0;
        this.count = 0;
        if (this.filled === this.chunkSamples) {
          // Sending the buffer hands it over, which empties the old array, so its size must not be read afterwards.
          const buffer = this.chunk.buffer;
          this.port.postMessage(buffer, [buffer]);
          this.chunk = new Int16Array(this.chunkSamples);
          this.filled = 0;
        }
      }
    }
    return true;
  }
}

registerProcessor("pcm-capture", PcmCapture);
