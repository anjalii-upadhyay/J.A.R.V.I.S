"use strict";

// Small pure helpers for phone voice. They touch no page or audio objects, so they can be tested in Node.
(function (root) {
  // A reply clip arrives as one binary message: [length of the id][the id as text][WAV audio].
  function parseClipMessage(buffer) {
    const bytes = new Uint8Array(buffer);
    if (bytes.length < 2) return null;
    const idLength = bytes[0];
    if (idLength === 0 || bytes.length < 1 + idLength + 44) return null; // 44 bytes is a WAV header
    const id = new TextDecoder("ascii").decode(bytes.subarray(1, 1 + idLength));
    return { id, wav: buffer.slice(1 + idLength) };
  }

  // When the next reply clip should start so it follows the one before it with no gap, and never in the past.
  function nextStartTime(now, previousEnd, margin = 0.03) {
    return Math.max(now + margin, previousEnd);
  }

  // Several queued chunks of microphone audio become one upload when the connection is slow.
  function joinChunks(chunks) {
    let total = 0;
    for (const chunk of chunks) total += chunk.byteLength;
    const joined = new Uint8Array(total);
    let offset = 0;
    for (const chunk of chunks) {
      joined.set(new Uint8Array(chunk), offset);
      offset += chunk.byteLength;
    }
    return joined;
  }

  // The loudest sample in a chunk of 16-bit audio, from 0 (silence) to 1 (full scale).
  function peakLevel(samples) {
    let peak = 0;
    for (let i = 0; i < samples.length; i += 1) peak = Math.max(peak, Math.abs(samples[i]));
    return peak / 32768;
  }

  const api = { parseClipMessage, nextStartTime, joinChunks, peakLevel };
  if (typeof module !== "undefined" && module.exports) module.exports = api;
  else root.JarvisVoice = api;
})(typeof self !== "undefined" ? self : this);
