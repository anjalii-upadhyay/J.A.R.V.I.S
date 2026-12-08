// ==== FILE MAP (python tools/file_map.py refreshes it) ====
// L50 function ownsVoice
// L82 function remembered
// L86 function remember
// L90 function authHeaders
// L95 --- the live connection ---
// L97 function connectSocket
// L129 function sendLive
// L133 --- audio output ---
// L135 function ensureAudioContext
// L147 function applySpeaker: Sends sound to the chosen output (earbuds, speaker) where the browser a…
// L159 function sendClipDone
// L165 function decodeAndSchedule: Clips are played one straight after another, each scheduled to start ex…
// L191 function receiveClip: A clip pushed over the live connection.
// L198 function fetchClip: The same clip fetched with a plain request: only used when the live con…
// L204 --- waking by name: the page switches listening on by itself ---
// L215 function maybeArm: When this page opens, start listening for the name, or take over from a…
// L223 function audioUnlocked
// L231 function armWakeWord
// L255 function driveBrowserVoice: Called with every state update: play Jarvis's reply, stop it if it was…
// L284 --- the phone's microphone ---
// L286 function openMicrophone
// L297 function startPhoneMicrophone
// L335 function stopPhoneMicrophone
// L344 function warnMicMuted
// L351 function keepScreenOn: A phone that locks its screen stops the microphone, so ask for the scre…
// L368 function queuePhoneAudio: requests only what Jarvis is listening to is sent, to keep the number o…
// L381 function pumpPhoneAudio
// L410 function updateMicDebug: One line of facts about the phone microphone, so a silent mic can be di…
// L434 --- choosing earbuds or another microphone and speaker ---
// L436 function fillSelect
// L451 function refreshDevices
// L481 function startLive
// ==== END FILE MAP ====
"use strict";

// The live connection to the laptop, and voice on a phone: its microphone going up, Jarvis's voice coming down.
// Loaded before app.js. It uses `token`, `state`, `drawState`, `showError` and `request` from app.js, but only
// inside functions that run after both files have loaded.

// Where voice happens. By default the page itself handles the microphone and speaker ("browser"), on the laptop
// as well as on a phone: the browser cancels Jarvis's own voice from the microphone, so you can talk over
// Jarvis even through the laptop speakers. Add ?voice=server to use the laptop's microphone and speaker
// directly from Python instead (no echo cancellation there).
const voiceSource = new URLSearchParams(location.search).get("voice") || "browser";
const usesBrowserVoice = voiceSource === "browser";
// This page's own name for the laptop: the newest open page owns voice mode (its microphone and Jarvis's voice).
const pageId = (window.crypto?.randomUUID?.() || `${Date.now()}-${Math.random()}`).slice(0, 64);

function ownsVoice(next) {
  return !next?.voice_page || next.voice_page === pageId;
}

let micStarting = false;
let socket = null;
let socketOpen = false;
let socketAttempts = 0;

const phone = {
  context: null,
  workletReady: false,
  stream: null,
  source: null,
  node: null,
  mute: null,
  wakeLock: null,
  queue: [], // microphone chunks waiting to go up, only used when the live connection is down
  sending: false,
  playing: [], // reply clips scheduled or playing
  nextStart: 0, // when the last scheduled clip ends, on the audio clock
  chain: Promise.resolve(), // clips are decoded and scheduled strictly in order
  played: new Set(),
  stats: { chunks: 0, sent: 0, failed: 0, peak: 0, lastChunkAt: 0, lastError: "" },
  warnedMuted: false,
};
const micDebug = document.querySelector("#mic-debug");
const audioDevices = document.querySelector("#audio-devices");
const micSelect = document.querySelector("#mic-select");
const speakerSelect = document.querySelector("#speaker-select");
const speakerLabel = document.querySelector("#speaker-label");

function remembered(key) {
  try { return localStorage.getItem(key) || ""; } catch { return ""; }
}

function remember(key, value) {
  try { if (value) localStorage.setItem(key, value); else localStorage.removeItem(key); } catch { /* optional */ }
}

function authHeaders(extra = {}) {
  // The ngrok header stops ngrok's free plan from answering our requests with its own notice page.
  return { "X-Jarvis-Token": token, "X-Jarvis-Voice": voiceSource, "X-Jarvis-Page": pageId, "ngrok-skip-browser-warning": "1", ...extra };
}

// --- the live connection ---------------------------------------------------------------------

function connectSocket() {
  if (socket && socket.readyState <= WebSocket.OPEN) return; // already connecting or open
  const scheme = location.protocol === "https:" ? "wss" : "ws";
  const ws = new WebSocket(`${scheme}://${location.host}/api/ws?t=${encodeURIComponent(token)}`);
  ws.binaryType = "arraybuffer";
  socket = ws;
  ws.onopen = () => {
    socketOpen = true;
    socketAttempts = 0;
    ws.send(JSON.stringify({ type: "hello", voice: voiceSource, page: pageId }));
  };
  ws.onmessage = (event) => {
    if (typeof event.data === "string") {
      const message = JSON.parse(event.data);
      if (message.type === "state") drawState(message.state);
      else if (message.type === "hand" && window.jarvisHud) window.jarvisHud.hand(message);
    } else {
      const clip = JarvisVoice.parseClipMessage(event.data);
      if (clip) receiveClip(clip);
    }
  };
  ws.onclose = () => {
    if (socket === ws) {
      socket = null;
      socketOpen = false;
    }
    socketAttempts += 1;
    setTimeout(connectSocket, Math.min(5000, 400 * socketAttempts)); // plain requests cover the gap
  };
  ws.onerror = () => ws.close();
}

function sendLive(message) {
  if (socketOpen) socket.send(JSON.stringify(message));
}

// --- audio output ----------------------------------------------------------------------------

function ensureAudioContext() {
  if (!phone.context) {
    const Context = window.AudioContext || window.webkitAudioContext;
    if (!Context) throw new Error("This browser can't play audio.");
    phone.context = new Context({ latencyHint: "interactive" });
    applySpeaker();
  }
  if (phone.context.state === "suspended") phone.context.resume();
  return phone.context;
}

// Sends sound to the chosen output (earbuds, speaker) where the browser allows choosing.
function applySpeaker() {
  const sink = remembered("jarvis-speaker");
  if (phone.context?.setSinkId) phone.context.setSinkId(sink || "").catch(() => {});
}

// Browsers only allow sound after a tap, so the first tap anywhere switches the audio on.
if (usesBrowserVoice) {
  for (const type of ["pointerdown", "keydown", "touchend"]) {
    document.addEventListener(type, () => { try { ensureAudioContext(); } catch { /* shown when voice is used */ } }, { passive: true });
  }
}

function sendClipDone(id) {
  if (socketOpen) sendLive({ type: "clip_done", id });
  else request("/api/speech/done", { id }).catch(() => {}); // never leave Jarvis waiting on a clip
}

// Clips are played one straight after another, each scheduled to start exactly where the last one ends.
function decodeAndSchedule(id, wavPromise) {
  phone.chain = phone.chain.then(async () => {
    try {
      const context = ensureAudioContext();
      const buffer = await context.decodeAudioData(await wavPromise);
      if (!(state?.speech || []).some((clip) => clip.id === id)) return; // the reply was cut off meanwhile
      const player = context.createBufferSource();
      player.buffer = buffer;
      player.connect(context.destination);
      const when = JarvisVoice.nextStartTime(context.currentTime, phone.nextStart);
      player.start(when);
      phone.nextStart = when + buffer.duration;
      const entry = { id, player };
      phone.playing.push(entry);
      player.onended = () => {
        phone.playing = phone.playing.filter((item) => item !== entry);
        sendClipDone(id);
      };
    } catch (error) {
      showError(error);
      sendClipDone(id);
    }
  });
}

// A clip pushed over the live connection.
function receiveClip({ id, wav }) {
  if (phone.played.has(id)) return;
  phone.played.add(id);
  decodeAndSchedule(id, Promise.resolve(wav));
}

// The same clip fetched with a plain request: only used when the live connection is down.
async function fetchClip(id) {
  const response = await fetch(`/api/speech/${encodeURIComponent(id)}`, { headers: authHeaders(), cache: "no-store" });
  if (!response.ok) throw new Error(`Jarvis's voice could not be loaded (${response.status}).`);
  return response.arrayBuffer();
}

// --- waking by name: the page switches listening on by itself ---------------------------------
// When the page opens, voice mode starts asleep: Jarvis only listens for "Hey Jarvis" or "Wake up Jarvis", so
// the Voice button is never needed. Browsers allow sound and the microphone only after one click or key press
// on the page, so if this one has not had one yet, a hint asks for it and listening starts on that first click.
let earsOff = false; // Mic off was pressed: stay off until Voice is pressed
let arming = false;
let armTried = false;
const wakeHint = document.querySelector("#wake-hint");
const clickHintText = wakeHint.textContent;

// When this page opens, start listening for the name, or take over from an older page (a refresh, another tab).
function maybeArm(next) {
  if (!next.wake_word || earsOff || arming || micStarting || armTried || next.pending_plan) return;
  const takeOver = next.voice_mode && usesBrowserVoice && next.voice_source === "browser" && next.voice_page !== pageId;
  if (next.voice_mode ? !takeOver : next.status !== "online") return;
  armTried = true;
  armWakeWord();
}

async function audioUnlocked() {
  if (!usesBrowserVoice) return true; // the laptop's own microphone needs no permission from the page
  const context = ensureAudioContext();
  if (context.state === "running") return true;
  await Promise.race([context.resume().catch(() => {}), new Promise((resolve) => setTimeout(resolve, 400))]);
  return context.state === "running";
}

async function armWakeWord() {
  arming = true;
  try {
    if (!(await audioUnlocked())) {
      wakeHint.textContent = clickHintText;
      wakeHint.hidden = false;
      const retry = (event) => {
        for (const type of ["pointerdown", "keydown"]) document.removeEventListener(type, retry);
        wakeHint.hidden = true;
        armTried = false;
        // A click on a button (Voice, My voice) does its own thing; anywhere else, start listening for the name.
        if (!event.target?.closest?.("button")) setTimeout(() => state && maybeArm(state), 0);
      };
      for (const type of ["pointerdown", "keydown"]) document.addEventListener(type, retry);
      return;
    }
    wakeHint.hidden = true;
    await startVoice(true, { quiet: true });
  } finally {
    arming = false;
  }
}

// Called with every state update: play Jarvis's reply, stop it if it was cut off, release the microphone when voice mode ends.
function driveBrowserVoice(next) {
  maybeArm(next);
  if (!usesBrowserVoice) return;
  const clips = next.speech || [];
  if (next.voice_mode && !ownsVoice(next)) {
    // Another page has taken over: this one goes quiet and stops its microphone.
    if (phone.stream && !micStarting) stopPhoneMicrophone();
    wakeHint.textContent = "Jarvis is listening through another tab. Reload this page to move it here.";
    wakeHint.hidden = false;
    return;
  }
  if (wakeHint.textContent !== clickHintText) wakeHint.hidden = true;
  if (!socketOpen) {
    for (const clip of clips) {
      if (phone.played.has(clip.id)) continue;
      phone.played.add(clip.id);
      decodeAndSchedule(clip.id, fetchClip(clip.id));
    }
  }
  if (clips.length === 0) {
    for (const entry of phone.playing) {
      try { entry.player.stop(); } catch { /* already finished */ }
    }
    phone.playing = [];
    phone.nextStart = 0;
  }
  if (!next.voice_mode && phone.stream && !micStarting) stopPhoneMicrophone();
}

// --- the phone's microphone ------------------------------------------------------------------

async function openMicrophone() {
  const base = { channelCount: 1, echoCancellation: true, noiseSuppression: true, autoGainControl: true };
  const wanted = remembered("jarvis-mic");
  if (wanted) {
    try {
      return await navigator.mediaDevices.getUserMedia({ audio: { ...base, deviceId: { exact: wanted } } });
    } catch { /* that microphone is gone (earbuds put away?): use the default */ }
  }
  return navigator.mediaDevices.getUserMedia({ audio: base });
}

async function startPhoneMicrophone() {
  if (!navigator.mediaDevices?.getUserMedia || !window.isSecureContext) {
    throw new Error("The phone microphone needs a secure (https) address. Open Jarvis through the https tunnel link.");
  }
  const context = ensureAudioContext();
  if (!phone.workletReady) {
    await context.audioWorklet.addModule("/pcm-worklet.js");
    phone.workletReady = true;
  }
  phone.stream = await openMicrophone();
  phone.source = context.createMediaStreamSource(phone.stream);
  phone.node = new AudioWorkletNode(context, "pcm-capture", {
    processorOptions: { targetRate: 16000, chunkSamples: 2048 }, // 128 ms: Jarvis notices you stopped sooner
  });
  phone.stats = { chunks: 0, sent: 0, failed: 0, peak: 0, lastChunkAt: 0, lastError: "" };
  phone.warnedMuted = false;
  phone.node.port.onmessage = (event) => {
    phone.stats.chunks += 1;
    phone.stats.peak = JarvisVoice.peakLevel(new Int16Array(event.data));
    phone.stats.lastChunkAt = performance.now();
    queuePhoneAudio(event.data);
  };
  const track = phone.stream.getAudioTracks()[0];
  // Android silences the microphone for other apps while a phone call is active, and tells the page so.
  track.onmute = () => warnMicMuted();
  track.onunmute = () => { phone.warnedMuted = false; };
  track.onended = () => showError(new Error("The phone's microphone stopped. Press Stop, then Voice, to start it again."));
  if (track.muted) warnMicMuted();
  // The capture node has to be wired to the output to be run; a muted gain keeps the microphone silent.
  phone.mute = context.createGain();
  phone.mute.gain.value = 0;
  phone.source.connect(phone.node);
  phone.node.connect(phone.mute);
  phone.mute.connect(context.destination);
  await keepScreenOn();
  refreshDevices(); // device names are only available once the microphone has been allowed
}

function stopPhoneMicrophone() {
  phone.queue.length = 0;
  for (const part of [phone.node, phone.source, phone.mute]) part?.disconnect();
  phone.stream?.getTracks().forEach((track) => track.stop());
  phone.node = phone.source = phone.mute = phone.stream = null;
  phone.wakeLock?.release().catch(() => {});
  phone.wakeLock = null;
}

function warnMicMuted() {
  if (phone.warnedMuted) return;
  phone.warnedMuted = true;
  showError(new Error("Your phone has muted the microphone for this page. This usually happens during a phone call or while another app is using the mic. End the call or close that app, then press Stop and Voice again."));
}

// A phone that locks its screen stops the microphone, so ask for the screen to stay on during voice mode.
async function keepScreenOn() {
  if (!matchMedia("(pointer: coarse)").matches) return; // only phones and tablets: a laptop screen may sleep as usual
  try {
    if (navigator.wakeLock && !phone.wakeLock) phone.wakeLock = await navigator.wakeLock.request("screen");
  } catch { /* optional: the screen may simply turn off */ }
}

document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "visible" && phone.stream) {
    phone.wakeLock = null;
    keepScreenOn();
  }
});

// Over the live connection the microphone keeps flowing during voice mode, even while Jarvis thinks or talks,
// so the laptop can notice you talking over it and stop (it decides what to do with the audio). Over plain
// requests only what Jarvis is listening to is sent, to keep the number of requests down.
function queuePhoneAudio(buffer) {
  if (!(state?.voice_mode && state.voice_source === "browser" && ownsVoice(state))) return;
  if (socketOpen) {
    if (socket.bufferedAmount < 262144) socket.send(buffer); // straight up the live connection
    phone.stats.sent += 1;
    return;
  }
  if (state.status !== "listening") return;
  phone.queue.push(buffer); // no live connection: plain uploads, in batches if the network is slow
  if (phone.queue.length > 24) phone.queue.shift();
  pumpPhoneAudio();
}

async function pumpPhoneAudio() {
  if (phone.sending) return;
  phone.sending = true;
  try {
    while (phone.queue.length) {
      const batch = JarvisVoice.joinChunks(phone.queue.splice(0, 16));
      const response = await fetch("/api/audio", {
        method: "POST",
        headers: authHeaders({ "Content-Type": "application/octet-stream" }),
        body: batch,
        cache: "no-store",
        signal: AbortSignal.timeout ? AbortSignal.timeout(5000) : undefined, // a stuck upload must not block the rest
      });
      if (!response.ok) {
        phone.stats.failed += 1;
        phone.stats.lastError = `upload refused (${response.status})`;
        break;
      }
      phone.stats.sent += 1;
    }
  } catch (error) {
    phone.stats.failed += 1;
    phone.stats.lastError = `upload failed (${error.name || "error"})`;
  } finally {
    phone.sending = false;
  }
}

// One line of facts about the phone microphone, so a silent mic can be diagnosed from the screen.
function updateMicDebug() {
  const track = phone.stream?.getAudioTracks()[0];
  micDebug.hidden = !(usesBrowserVoice && track);
  if (micDebug.hidden) return;
  const engine = phone.context?.state || "none";
  if (engine !== "running") phone.context?.resume().catch(() => {});
  const quiet = phone.stats.lastChunkAt ? (performance.now() - phone.stats.lastChunkAt) / 1000 : null;
  const problems = [];
  if (engine !== "running") problems.push(`audio engine is ${engine}`);
  if (track.muted) problems.push("microphone muted by the phone");
  if (track.readyState !== "live") problems.push("microphone stopped");
  if (quiet === null || quiet > 2) problems.push("no audio arriving from the microphone");
  else if (phone.stats.chunks > 16 && phone.stats.peak === 0) problems.push("microphone is sending pure silence");
  micDebug.classList.toggle("problem", problems.length > 0);
  micDebug.textContent =
    `PHONE MIC · ${track.label || "unnamed microphone"} · ${socketOpen ? "live link, you can talk over Jarvis" : "plain requests"} · ` +
    `engine ${engine} · mic ${track.readyState}${track.muted ? " MUTED" : ""} · ` +
    `chunks ${phone.stats.chunks} · sent ${phone.stats.sent} · failed ${phone.stats.failed} · level ${Math.round(phone.stats.peak * 100)}%` +
    (state?.heard_asleep ? ` · asleep, last heard: "${state.heard_asleep}"` : "") +
    (problems.length ? ` · PROBLEM: ${problems.join("; ")}` : "") +
    (phone.stats.lastError ? ` · last error: ${phone.stats.lastError}` : "");
}
setInterval(updateMicDebug, 500);

// --- choosing earbuds or another microphone and speaker --------------------------------------

function fillSelect(select, devices, saved, noun) {
  select.replaceChildren();
  const normal = document.createElement("option");
  normal.value = "";
  normal.textContent = "Phone default";
  select.append(normal);
  devices.forEach((device, index) => {
    const option = document.createElement("option");
    option.value = device.deviceId;
    option.textContent = device.label || `${noun} ${index + 1}`;
    select.append(option);
  });
  select.value = devices.some((device) => device.deviceId === saved) ? saved : "";
}

async function refreshDevices() {
  if (!usesBrowserVoice || !navigator.mediaDevices?.enumerateDevices) return;
  try {
    const all = await navigator.mediaDevices.enumerateDevices();
    // "default" and "communications" only repeat a real device that is already listed.
    const real = (kind) => all.filter((device) => device.kind === kind && !["default", "communications"].includes(device.deviceId));
    const inputs = real("audioinput");
    const outputs = real("audiooutput");
    const canChooseSpeaker = typeof AudioContext !== "undefined" && "setSinkId" in AudioContext.prototype;
    fillSelect(micSelect, inputs, remembered("jarvis-mic"), "Microphone");
    fillSelect(speakerSelect, outputs, remembered("jarvis-speaker"), "Speaker");
    speakerLabel.hidden = !(canChooseSpeaker && outputs.length > 1);
    audioDevices.hidden = !(inputs.length > 1 || !speakerLabel.hidden);
  } catch { /* the pickers just stay hidden */ }
}

micSelect.addEventListener("change", async () => {
  remember("jarvis-mic", micSelect.value);
  if (!phone.stream) return;
  stopPhoneMicrophone(); // switch the running microphone to the one just chosen
  try { await startPhoneMicrophone(); } catch (error) { showError(error); }
});

speakerSelect.addEventListener("change", () => {
  remember("jarvis-speaker", speakerSelect.value);
  applySpeaker();
});

navigator.mediaDevices?.addEventListener?.("devicechange", refreshDevices); // earbuds connected or removed

function startLive() {
  connectSocket();
  refreshDevices();
}
