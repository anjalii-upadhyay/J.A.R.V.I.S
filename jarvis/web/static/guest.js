/* Jarvis guest page: text + voice chat, spoken replies, simple YouTube control. */
(() => {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const tokenMeta = document.querySelector('meta[name="guest-token"]');
  const TOKEN = tokenMeta ? tokenMeta.content : "";
  const YT_ORIGIN = "https://www.youtube-nocookie.com";

  const els = {
    core: $("core"), stateLabel: $("state-label"), transcript: $("transcript"),
    mic: $("mic"), handsfree: $("handsfree"), form: $("composer"), text: $("text"),
    send: document.querySelector("#composer .send"), chips: $("chips"),
    playerCard: $("player-card"), playerTitle: $("player-title"),
    playerFrame: $("player-frame"), playerClose: $("player-close"),
  };

  // ---------- state ----------
  let state = "idle";          // idle | listening | thinking | speaking
  let busy = false;            // a request is in flight
  let silentAttempts = 0;
  let expired = false;

  const LABELS = { idle: "READY", listening: "LISTENING…", thinking: "THINKING…", speaking: "SPEAKING…" };
  function setState(s, label) {
    state = s;
    els.core.dataset.state = s;
    els.mic.dataset.state = s;
    els.stateLabel.textContent = label || LABELS[s] || "";
    els.mic.setAttribute("aria-pressed", s === "listening" ? "true" : "false");
    els.mic.setAttribute("aria-label",
      s === "listening" ? "Stop listening" : s === "speaking" ? "Interrupt and talk" : "Start talking");
    const lock = busy || expired;
    els.send.disabled = lock;
    els.chips.querySelectorAll("button").forEach((b) => { b.disabled = lock; });
  }

  // ---------- transcript ----------
  function addMsg(kind, text) {
    const div = document.createElement("div");
    div.className = "msg " + kind;
    if (kind === "you" || kind === "jarvis") {
      const who = document.createElement("span");
      who.className = "who";
      who.textContent = kind === "you" ? "YOU" : "JARVIS";
      div.appendChild(who);
    }
    const body = document.createElement("span");
    body.textContent = text;
    div.appendChild(body);
    els.transcript.appendChild(div);
    div.scrollIntoView({ block: "end", behavior: "smooth" });
    return div;
  }
  const notice = (t) => addMsg("notice", t);

  // ---------- audio output (AudioContext avoids media-src CSP issues) ----------
  let ctx = null;
  let currentSource = null;
  function unlockAudio() {
    try {
      if (!ctx) {
        const AC = window.AudioContext || window.webkitAudioContext;
        if (!AC) return;
        ctx = new AC();
        const buf = ctx.createBuffer(1, 1, 22050);   // silent blip unlocks iOS
        const src = ctx.createBufferSource();
        src.buffer = buf; src.connect(ctx.destination); src.start(0);
      }
      if (ctx.state === "suspended") ctx.resume();
    } catch (_) { /* ignore */ }
  }

  function b64ToArrayBuffer(b64) {
    const clean = b64.replace(/^data:[^,]*,/, "");
    const bin = atob(clean);
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    return bytes.buffer;
  }

  function stopSpeaking() {
    if (currentSource) {
      const s = currentSource;
      currentSource = null;
      s.onended = null;
      try { s.stop(); } catch (_) { /* ignore */ }
      player.unduck();
    }
  }

  async function speak(b64) {
    if (!b64) return false;
    unlockAudio();
    if (!ctx) return false;
    let buffer;
    try {
      buffer = await ctx.decodeAudioData(b64ToArrayBuffer(b64));
    } catch (_) { return false; }
    if (ctx.state === "suspended") { try { await ctx.resume(); } catch (_) { /* ignore */ } }
    stopSpeaking();
    return new Promise((resolve) => {
      const src = ctx.createBufferSource();
      src.buffer = buffer;
      src.connect(ctx.destination);
      currentSource = src;
      player.duck();
      setState("speaking");
      src.onended = () => {
        if (currentSource === src) { currentSource = null; player.unduck(); }
        resolve(true);
      };
      src.start(0);
    });
  }

  // ---------- YouTube player (postMessage only) ----------
  const player = (() => {
    let iframe = null;
    let info = { currentTime: 0, volume: 100, muted: false };
    let listenTimer = null;
    let gotInfo = false;
    let ducked = false;
    let restoreVolume = null;

    function post(obj) {
      if (iframe && iframe.contentWindow) {
        iframe.contentWindow.postMessage(JSON.stringify(obj), YT_ORIGIN);
      }
    }
    const cmd = (func, args) => post({ event: "command", func, args: args || [] });

    function startListening() {
      gotInfo = false;
      let tries = 0;
      clearInterval(listenTimer);
      const ping = () => {
        post({ event: "listening", id: 1, channel: "widget" });
        if (++tries > 20 || gotInfo) clearInterval(listenTimer);
      };
      ping();
      listenTimer = setInterval(ping, 500);
    }

    window.addEventListener("message", (e) => {
      if (e.origin !== YT_ORIGIN || !iframe || e.source !== iframe.contentWindow) return;
      let data = e.data;
      if (typeof data === "string") { try { data = JSON.parse(data); } catch (_) { return; } }
      if (!data || typeof data !== "object") return;
      gotInfo = true;
      if (data.event === "infoDelivery" && data.info) {
        const i = data.info;
        if (typeof i.currentTime === "number") info.currentTime = i.currentTime;
        if (typeof i.volume === "number" && !ducked) info.volume = i.volume;
        if (typeof i.muted === "boolean") info.muted = i.muted;
      }
    });

    function open(videoId, title) {
      if (!/^[A-Za-z0-9_-]{6,20}$/.test(videoId || "")) return;
      close();
      info = { currentTime: 0, volume: 100, muted: false };
      iframe = document.createElement("iframe");
      iframe.title = title || "YouTube video";
      iframe.allow = "autoplay; encrypted-media; picture-in-picture; fullscreen";
      iframe.allowFullscreen = true;
      iframe.referrerPolicy = "strict-origin-when-cross-origin";
      iframe.src = YT_ORIGIN + "/embed/" + encodeURIComponent(videoId) +
        "?enablejsapi=1&autoplay=1&playsinline=1&origin=" + encodeURIComponent(location.origin);
      iframe.addEventListener("load", () => {
        startListening();
        if (ducked) setTimeout(() => cmd("setVolume", [20]), 800);
      });
      els.playerFrame.appendChild(iframe);
      els.playerTitle.textContent = title || "Video";
      els.playerCard.hidden = false;
    }

    function close() {
      clearInterval(listenTimer);
      if (iframe) { cmd("stopVideo"); iframe.remove(); iframe = null; }
      els.playerCard.hidden = true;
      ducked = false; restoreVolume = null;
    }

    function control(command) {
      if (!iframe) return false;
      const t = info.currentTime || 0;
      const vol = (restoreVolume != null ? restoreVolume : info.volume);
      switch (command) {
        case "play": cmd("playVideo"); break;
        case "pause": cmd("pauseVideo"); break;
        case "rewind": cmd("seekTo", [Math.max(0, t - 10), true]); info.currentTime = Math.max(0, t - 10); break;
        case "forward": cmd("seekTo", [t + 10, true]); info.currentTime = t + 10; break;
        case "replay": cmd("seekTo", [0, true]); cmd("playVideo"); info.currentTime = 0; break;
        case "louder": case "quieter": {
          const n = Math.max(0, Math.min(100, vol + (command === "louder" ? 15 : -15)));
          if (ducked) restoreVolume = n; else { cmd("setVolume", [n]); info.volume = n; }
          if (n > 0 && info.muted) { cmd("unMute"); info.muted = false; }
          break;
        }
        case "mute": cmd("mute"); info.muted = true; break;
        case "unmute": cmd("unMute"); info.muted = false; break;
        case "stop": close(); break;
        default: return false;
      }
      return true;
    }

    function duck() {
      if (!iframe || ducked) return;
      ducked = true;
      restoreVolume = info.volume;
      if (info.volume > 20) cmd("setVolume", [20]);
    }
    function unduck() {
      if (!iframe || !ducked) return;
      ducked = false;
      const v = restoreVolume != null ? restoreVolume : 100;
      restoreVolume = null;
      cmd("setVolume", [v]);
      info.volume = v;
    }

    els.playerClose.addEventListener("click", close);
    return { open, close, control, duck, unduck };
  })();

  // ---------- actions ----------
  function runActions(actions) {
    if (!Array.isArray(actions)) return;
    for (const a of actions) {
      if (!a || typeof a !== "object") continue;
      if (a.type === "open_url" && typeof a.url === "string" && /^https?:\/\//i.test(a.url)) {
        let win = null;
        // "noopener" in the features string makes window.open always return null, so open
        // normally and cut the opener link by hand; null then really means "blocked".
        try { win = window.open(a.url, "_blank"); if (win) win.opener = null; } catch (_) { win = null; }
        if (!win) {
          let host = a.url;
          try { host = new URL(a.url).hostname; } catch (_) { /* keep raw */ }
          const box = addMsg("jarvis", "");
          box.lastChild.remove();
          const link = document.createElement("a");
          link.className = "open-link";
          link.href = a.url;
          link.target = "_blank";
          link.rel = "noopener noreferrer";
          link.textContent = "Open " + (a.label || host);
          box.appendChild(link);
        }
      } else if (a.type === "youtube" && a.video_id) {
        player.open(String(a.video_id), a.title ? String(a.title) : "");
      } else if (a.type === "player" && a.command) {
        player.control(String(a.command));
      }
    }
  }

  // ---------- network ----------
  async function post(url, body, contentType) {
    const headers = { "X-Guest-Token": TOKEN };
    if (contentType) headers["Content-Type"] = contentType;
    let res;
    try {
      res = await fetch(url, { method: "POST", credentials: "same-origin", headers, body });
    } catch (_) {
      return { error: "I couldn't reach Jarvis. Check your connection and try again." };
    }
    let data = null;
    try { data = await res.json(); } catch (_) { data = null; }
    if (res.status === 403 || res.status === 401) {
      expired = true;
      return { error: "Your guest pass expired, open the link again." };
    }
    if (res.status === 429) {
      return { error: (data && data.error) || "Easy there, that's a lot of questions. Give it a minute and try again." };
    }
    if (res.status === 413) return { error: "That recording was too long. Try a shorter question." };
    if (!res.ok) return { error: (data && data.error) || "Something went wrong on Jarvis's side. Try again." };
    return data || { error: "Jarvis sent an unreadable answer. Try again." };
  }

  async function handleReply(data, fromVoice) {
    if (fromVoice) {
      const heard = (data && data.heard || "").trim();
      if (heard) addMsg("you", heard);
    }
    if (!data || data.error && !data.reply) {
      notice((data && data.error) || "Something went wrong. Try again.");
      return { spoke: false, heard: false };
    }
    if (data.error) notice(data.error);
    if (data.reply) addMsg("jarvis", data.reply);
    runActions(data.actions);
    let spoke = false;
    if (data.audio) spoke = await speak(data.audio);
    return { spoke, heard: !fromVoice || !!(data.heard || "").trim() };
  }

  async function sendText(text) {
    text = (text || "").trim();
    if (!text || busy || expired) return;
    unlockAudio();
    stopSpeaking();
    if (state === "listening") recorder.cancel();
    addMsg("you", text);
    busy = true; setState("thinking");
    const data = await post("/api/guest/chat", JSON.stringify({ text }), "application/json");
    busy = false;
    await handleReply(data, false);
    afterTurn(false);
  }

  function afterTurn(fromVoice, heardSomething) {
    if (expired) { els.handsfree.checked = false; setState("idle", "PASS EXPIRED"); return; }
    if (fromVoice && els.handsfree.checked) {
      if (heardSomething) silentAttempts = 0;
      else if (++silentAttempts >= 2) {
        els.handsfree.checked = false;
        silentAttempts = 0;
        notice("Hands-free paused after two quiet tries. Tap the mic when you're ready.");
      }
    }
    if (els.handsfree.checked && fromVoice !== null) {
      setState("idle");
      setTimeout(() => { if (state === "idle" && !busy && els.handsfree.checked) recorder.start(); }, 250);
      return;
    }
    if (!els.handsfree.checked) recorder.release();
    setState("idle");
  }

  // ---------- voice input ----------
  const recorder = (() => {
    let stream = null, mr = null, chunks = [], ac = null, raf = 0, timers = [];
    let speechHeard = false, cancelled = false, mime = "";

    function pickMime() {
      if (!window.MediaRecorder || !MediaRecorder.isTypeSupported) return "";
      const opts = ["audio/webm;codecs=opus", "audio/webm", "audio/mp4", "audio/ogg;codecs=opus"];
      return opts.find((m) => MediaRecorder.isTypeSupported(m)) || "";
    }

    async function getStream() {
      if (stream && stream.getTracks().some((t) => t.readyState === "live")) return stream;
      stream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
      });
      return stream;
    }

    function cleanupMonitor() {
      cancelAnimationFrame(raf);
      timers.forEach(clearTimeout); timers = [];
      if (ac) { try { ac.close(); } catch (_) { /* ignore */ } ac = null; }
    }

    function monitor(s) {
      const AC = window.AudioContext || window.webkitAudioContext;
      if (!AC) return;
      ac = new AC();
      const srcNode = ac.createMediaStreamSource(s);
      const an = ac.createAnalyser();
      an.fftSize = 1024;
      srcNode.connect(an);
      const buf = new Float32Array(an.fftSize);
      const t0 = performance.now();
      let floor = 0.005, lastLoud = 0;
      const tick = () => {
        an.getFloatTimeDomainData(buf);
        let sum = 0;
        for (let i = 0; i < buf.length; i++) sum += buf[i] * buf[i];
        const rms = Math.sqrt(sum / buf.length);
        const now = performance.now();
        if (now - t0 < 300) floor = Math.max(floor, rms);       // quick noise-floor estimate
        const threshold = Math.max(0.02, floor * 2.5);
        if (rms > threshold) { speechHeard = true; lastLoud = now; }
        if (speechHeard && now - lastLoud > 1200) { stop(); return; }
        if (!speechHeard && now - t0 > 7000) { stop(); return; }  // nobody spoke
        raf = requestAnimationFrame(tick);
      };
      raf = requestAnimationFrame(tick);
    }

    async function start() {
      if (busy || expired || (mr && mr.state === "recording")) return;
      if (!navigator.mediaDevices || !window.MediaRecorder) {
        notice("Voice isn't supported in this browser. You can type instead.");
        return;
      }
      stopSpeaking();
      let s;
      try { s = await getStream(); } catch (err) {
        notice(err && err.name === "NotAllowedError"
          ? "Microphone access was blocked. Allow it in your browser settings, or type instead."
          : "Couldn't open the microphone. You can type instead.");
        els.handsfree.checked = false;
        setState("idle");
        return;
      }
      mime = pickMime();
      chunks = []; speechHeard = false; cancelled = false;
      try { mr = mime ? new MediaRecorder(s, { mimeType: mime }) : new MediaRecorder(s); }
      catch (_) { mr = new MediaRecorder(s); }
      mime = mr.mimeType || mime || "audio/webm";
      mr.ondataavailable = (e) => { if (e.data && e.data.size) chunks.push(e.data); };
      mr.onstop = onStopped;
      mr.start(250);
      monitor(s);
      timers.push(setTimeout(stop, 15000));
      setState("listening");
    }

    function stop() {
      cleanupMonitor();
      if (mr && mr.state === "recording") mr.stop();
    }
    function cancel() { cancelled = true; stop(); }

    async function onStopped() {
      if (cancelled) { setState("idle"); return; }
      const blob = new Blob(chunks, { type: mime });
      chunks = [];
      if (!speechHeard || blob.size < 1000) {
        setState("idle", "DIDN'T CATCH THAT");
        afterTurn(true, false);
        return;
      }
      if (blob.size > 2 * 1024 * 1024) {
        notice("That recording was too long. Try a shorter question.");
        afterTurn(true, false);
        return;
      }
      busy = true; setState("thinking");
      const data = await post("/api/guest/voice", blob, mime);
      busy = false;
      const r = await handleReply(data, true);
      if (r.heard === false && !data.error) notice("I didn't catch that. Try again a bit closer to the mic.");
      afterTurn(true, r.heard);
    }

    function release() {
      if (mr && mr.state === "recording") return;
      if (stream) { stream.getTracks().forEach((t) => t.stop()); stream = null; }
    }

    return { start, stop, cancel, release, isRecording: () => !!mr && mr.state === "recording" };
  })();

  // ---------- events ----------
  els.mic.addEventListener("click", () => {
    unlockAudio();
    if (expired) { notice("Your guest pass expired, open the link again."); return; }
    if (state === "listening") { recorder.stop(); return; }
    if (state === "speaking") { stopSpeaking(); }
    if (busy) return;
    silentAttempts = 0;
    recorder.start();
  });

  els.form.addEventListener("submit", (e) => {
    e.preventDefault();
    const t = els.text.value;
    els.text.value = "";
    sendText(t);
  });

  els.chips.addEventListener("click", (e) => {
    const b = e.target.closest("button.chip");
    if (b) sendText(b.textContent);
  });

  els.handsfree.addEventListener("change", () => {
    unlockAudio();
    silentAttempts = 0;
    if (!els.handsfree.checked && state !== "listening") recorder.release();
  });

  // Unlock audio on the very first interaction anywhere (mobile autoplay rules).
  ["pointerdown", "keydown", "touchstart"].forEach((ev) =>
    document.addEventListener(ev, unlockAudio, { once: true, passive: true, capture: true }));

  window.addEventListener("pagehide", () => { recorder.cancel(); recorder.release(); stopSpeaking(); });

  if (!TOKEN || TOKEN === "{{GUEST_TOKEN}}") {
    notice("This page needs a guest link. Open the link Jarvis's owner sent you.");
  }
  setState("idle");
})();
