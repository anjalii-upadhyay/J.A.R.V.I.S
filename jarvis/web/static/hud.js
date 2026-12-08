"use strict";
// The HUD around the conversation (D115): rings, gauges, clock, the side panels (from /api/dashboard), the readouts
// around the face, the waveform strip, the system log (real events from the state), the hand-gesture panel (D127),
// quick requests and Halt all, and workshop mode while a skill is learned (D131, from state.forge).
// app.js calls jarvisHud.update(state) on every state change, phone-voice.js calls jarvisHud.hand(message) per
// "hand" socket message; it uses app.js's post() and phone-voice.js's helpers.

(() => {
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const SVGNS = "http://www.w3.org/2000/svg";
  const $ = (id) => document.getElementById(id);
  function svg(tag, attrs, parent) {
    const n = document.createElementNS(SVGNS, tag);
    for (const k in attrs) n.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(n);
    return n;
  }
  function text(tag, className, value) {
    const n = document.createElement(tag);
    if (className) n.className = className;
    if (value !== undefined) n.textContent = value;
    return n;
  }

  // ---------- rings around the face ----------
  (function buildRings() {
    const host = $("rings");
    const a = svg("svg", { viewBox: "0 0 400 400", class: "spin-a" }, host);
    for (let d = 0; d < 360; d += 3) {
      const big = d % 30 === 0, r1 = 196, r2 = big ? 184 : 190, rad = (d - 90) * Math.PI / 180;
      svg("line", { x1: 200 + r1 * Math.cos(rad), y1: 200 + r1 * Math.sin(rad), x2: 200 + r2 * Math.cos(rad), y2: 200 + r2 * Math.sin(rad), stroke: "#45e0ff", "stroke-opacity": big ? .7 : .25, "stroke-width": big ? 1.5 : 1 }, a);
      if (big) {
        const t = svg("text", { x: 200 + 172 * Math.cos(rad), y: 200 + 172 * Math.sin(rad) + 3, fill: "#5d7f94", "font-size": 8, "font-family": "JetBrains Mono, monospace", "text-anchor": "middle" }, a);
        t.textContent = String(d).padStart(3, "0");
      }
    }
    const b = svg("svg", { viewBox: "0 0 400 400", class: "spin-b" }, host);
    svg("circle", { cx: 200, cy: 200, r: 152, fill: "none", stroke: "#45e0ff", "stroke-opacity": .55, "stroke-width": 3, "stroke-dasharray": "120 40 30 40 60 80" }, b);
    svg("circle", { cx: 200, cy: 200, r: 144, fill: "none", stroke: "#45e0ff", "stroke-opacity": .15, "stroke-width": 1 }, b);
    const c = svg("svg", { viewBox: "0 0 400 400", class: "spin-c" }, host);
    svg("circle", { cx: 200, cy: 200, r: 164, fill: "none", stroke: "#ffb547", "stroke-opacity": .6, "stroke-width": 1.5, "stroke-dasharray": "18 300 10 700" }, c);
  })();

  // ---------- gauges ----------
  function gauge(id, value, unit, warnLow) {
    const s = $(id);
    s.replaceChildren();
    const n = 30, v = value == null ? 0 : value;
    const alarm = warnLow ? v < 20 : v > 85;
    for (let i = 0; i < n; i++) {
      const ang = (-225 + i * (270 / (n - 1))) * Math.PI / 180, lit = value != null && i / (n - 1) <= v / 100;
      svg("line", { x1: 50 + 44 * Math.cos(ang), y1: 50 + 44 * Math.sin(ang), x2: 50 + 36 * Math.cos(ang), y2: 50 + 36 * Math.sin(ang), stroke: lit ? (alarm ? "#ff4d5e" : "#45e0ff") : "#0f2c40", "stroke-width": 3 }, s);
    }
    svg("circle", { cx: 50, cy: 50, r: 30, fill: "none", stroke: "#0f2c40", "stroke-width": 1, "stroke-dasharray": "2 3" }, s);
    svg("text", { x: 50, y: 56, fill: "#e8f8ff", "font-size": 17, "font-family": "Chakra Petch, sans-serif", "font-weight": 600, "text-anchor": "middle" }, s).textContent = value == null ? "—" : Math.round(v);
    svg("text", { x: 50, y: 70, fill: "#5d7f94", "font-size": 8, "font-family": "JetBrains Mono, monospace", "text-anchor": "middle" }, s).textContent = unit;
    s.setAttribute("aria-label", `${s.getAttribute("aria-label").split(":")[0]}: ${value == null ? "unknown" : Math.round(v) + "%"}`);
  }

  // ---------- clock ----------
  function tick() {
    const d = new Date();
    $("clock").textContent = d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false });
    $("date").textContent = d.toLocaleDateString([], { weekday: "short", day: "2-digit", month: "short", year: "numeric" }).toUpperCase();
  }
  const pad = (x) => String(Math.floor(x)).padStart(2, "0");
  function clockText(seconds) { return [seconds / 3600, (seconds / 60) % 60, seconds % 60].map(pad).join(":"); }

  // ---------- system log ----------
  const logEl = $("log");
  function log(parts) {
    // parts: [[className, text], ...] so nothing from the state is ever read as HTML
    const prev = logEl.querySelector(".caret");
    if (prev) prev.classList.remove("caret");
    const line = text("div", "caret");
    line.append(text("span", "ts", new Date().toLocaleTimeString([], { hour12: false })), " ");
    for (const [cls, value] of parts) line.append(cls ? text("span", cls, value) : value);
    logEl.append(line);
    while (logEl.children.length > 16) logEl.firstChild.remove();
  }
  const clip = (s, n = 48) => (s.length > n ? s.slice(0, n - 1) + "…" : s);

  // ---------- side panels from /api/dashboard ----------
  function when(iso) {
    const due = new Date(iso), now = new Date();
    const days = Math.round((new Date(due.toDateString()) - new Date(now.toDateString())) / 86400000);
    const time = due.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", hour12: false });
    const date = due.toLocaleDateString([], { day: "2-digit", month: "short" }).toUpperCase();
    return { days, time, date, ms: due - now };
  }
  function entry(kind, title, sub, code, codeKind) {
    const li = text("li", `entry ${kind}`);
    li.append(text("span", "mk"));
    const body = text("div");
    body.append(text("div", "t", title), text("div", "s", sub));
    li.append(body, text("span", `code ${codeKind}`, code));
    return li;
  }
  function drawDeadlines(rows, note) {
    const list = $("deadlines");
    list.replaceChildren();
    if (!rows.length) { list.append(text("li", "empty", note || "Nothing due.")); return; }
    for (const row of rows) {
      const w = when(row.due);
      const status = row.submitted === true ? "SUBMITTED" : row.submitted === false ? "NOT SUBMITTED" : "STATUS UNKNOWN";
      const sub = [row.course, `DUE ${w.date} ${w.time}`, status].filter(Boolean).join(" · ").toUpperCase();
      const look = { overdue: ["bad", "OVERDUE", "bad"], soon: ["amb", w.days <= 0 ? "TODAY" : "SOON", "amb"], open: ["", w.days === 1 ? "TOMORROW" : `${w.days}D`, "cy"], done: ["ok", "CLEAR", "ok"] }[row.state];
      list.append(entry(look[0], row.title, sub, look[1], look[2]));
    }
  }
  function drawReminders(rows) {
    const list = $("reminders");
    list.replaceChildren();
    $("reminder-count").textContent = `${rows.length} QUEUED`;
    if (!rows.length) { list.append(text("li", "empty", "No reminders set.")); return; }
    for (const row of rows) {
      const w = when(row.due);
      const left = w.ms > 0 ? `T-${clockText(Math.min(w.ms / 1000, 359999))}` : "DUE NOW";
      const day = w.days === 0 ? "TODAY" : w.days === 1 ? "TOMORROW" : w.date;
      const sub = [w.days === 0 ? left : day, w.time, row.repeat.toUpperCase()].filter(Boolean).join(" · ");
      const soon = w.days === 0;
      list.append(entry(soon ? "" : "amb", row.text, sub, soon ? "TODAY" : w.days === 1 ? "SOON" : day, soon ? "cy" : "amb"));
    }
  }
  let netPeak = 1, lastDeadlineSignature = "";
  async function poll() {
    try {
      const data = await request("/api/dashboard");
      const v = data.vitals;
      gauge("g-cpu", v.cpu, "%");
      gauge("g-mem", v.memory, "%");
      gauge("g-dsk", v.disk, "%");
      gauge("g-bat", v.battery, v.battery == null ? "AC" : v.plugged ? "% ⚡" : "%", true);
      netPeak = Math.max(netPeak * 0.98, v.net_down, 50000);
      $("net").style.width = `${Math.min(100, (v.net_down / netPeak) * 100).toFixed(0)}%`;
      $("netv").textContent = v.net_down > 1e6 ? `${(v.net_down / 1e6).toFixed(1)}MB/s` : `${Math.round(v.net_down / 1e3)}KB/s`;
      $("uptime").textContent = `UPTIME ${clockText(v.uptime)}`;
      const voice = $("tk-voice");
      voice.textContent = data.expressive_voice ? "ORPHEUS" : "LAPTOP";
      voice.className = data.expressive_voice ? "" : "warn";
      const signature = JSON.stringify([data.deadlines, data.deadlines_note]);
      if (signature !== lastDeadlineSignature) {
        lastDeadlineSignature = signature;
        drawDeadlines(data.deadlines, data.deadlines_note);
        const overdue = data.deadlines.filter((row) => row.state === "overdue").length;
        if (data.deadlines.length) log([["k", "moodle"], ["", ` sync · ${data.deadlines.length} items`], ...(overdue ? [["", " · "], ["amb", `${overdue} overdue`]] : [])]);
      }
      drawReminders(data.reminders);
    } catch { /* the state connection reports problems; the panels keep their last numbers */ }
  }

  // ---------- readouts and log from the state ----------
  const MOOD_NAME = { neutral: "NEUTRAL", smile: "PLEASED", laugh: "AMUSED", wink: "PLAYFUL", "dry-wit": "DRY WIT", flirty: "CHARMING", surprised: "SURPRISED", sad: "SYMPATHETIC", asleep: "DORMANT" };
  let prev = null, typedAt = 0, lastMessageKey = "";
  function update(next) {
    drawGestures(next.gestures);
    const asleep = Boolean(next.asleep);
    $("zzz").hidden = !asleep;
    $("ro-ears").textContent = !next.voice_mode ? "OFF" : asleep ? "WAKE-WORD" : next.status === "listening" ? "LISTENING" : "ON";
    $("ro-mic").textContent = !next.voice_mode ? "IDLE" : next.status === "listening" ? "LIVE" : next.status === "transcribing" ? "DECODING" : "STANDBY";
    const print = next.voice_print || {};
    const tkPrint = $("tk-print");
    tkPrint.textContent = !print.enrolled ? "NOT SET" : print.active ? "LOCKED" : "OFF";
    tkPrint.className = print.enrolled && print.active ? "on" : "warn";
    if (print.last) $("ro-conf").textContent = print.last.score.toFixed(2);
    const status = $("status-label");
    status.className = next.error ? "bad" : next.status === "awaiting_approval" ? "warn" : "on";

    // Latency: from your message appearing to Jarvis's reply appearing (this page's view of it).
    const messages = next.messages || [];
    const last = messages[messages.length - 1];
    const key = last ? `${messages.length}:${last.speaker}:${last.text}` : "";
    if (key !== lastMessageKey && last) {
      if (last.speaker.startsWith("You")) typedAt = performance.now();
      else if (last.speaker === "Jarvis" && typedAt) {
        $("tk-latency").textContent = `${Math.round(performance.now() - typedAt)}ms`;
        typedAt = 0;
      }
      if (prev) {
        const who = last.speaker.startsWith("You") ? "you" : last.speaker === "Jarvis" ? "jarvis" : last.speaker.toLowerCase();
        log([["k", who], ["", ` ${clip(last.text)}`]]);
      }
    }
    lastMessageKey = key;

    if (prev) {
      if (next.status !== prev.status) {
        const label = { thinking: "thinking", listening: "listening", transcribing: "transcribing", speaking: "speaking", awaiting_approval: "plan ready · awaiting you", executing: "executing plan", online: "standing by" }[next.status] || next.status;
        log([["k", "core"], [next.status === "awaiting_approval" ? "amb" : "", ` ${label}`]]);
      }
      if (asleep !== Boolean(prev.asleep)) log([["k", "voice"], ["", asleep ? " asleep · listening for my name" : " awake"]]);
      if (Boolean(next.voice_mode) !== Boolean(prev.voice_mode)) log([["k", "voice"], ["", next.voice_mode ? " voice mode on" : " voice mode off"]]);
      const gNow = Boolean(next.gestures && next.gestures.on), gBefore = Boolean(prev.gestures && prev.gestures.on);
      if (gNow !== gBefore) log([["k", "gesture"], ["", gNow ? " gesture mode on · camera on" : " gesture mode off · camera off"]]);
      const lastVoice = print.last, before = (prev.voice_print || {}).last;
      if (lastVoice && JSON.stringify(lastVoice) !== JSON.stringify(before)) {
        log([["k", "voiceprint"], ["", " "], [lastVoice.accepted ? "ok" : "bad", `${lastVoice.accepted ? "match" : "ignored"} ${lastVoice.score.toFixed(2)}`]]);
      }
      if (next.face && prev.face && next.face.seq !== prev.face.seq && next.face.name !== "neutral") log([["k", "face"], ["", ` ${next.face.name}`]]);
      if (next.error && next.error !== prev.error) log([["k", "error"], ["bad", ` ${clip(next.error)}`]]);
      const plan = next.last_plan, before2 = prev.last_plan;
      if (plan && plan.status && (!before2 || before2.id !== plan.id || before2.status !== plan.status)) {
        log([["k", "plan"], ["", ` ${(plan.actions || []).length} step(s) · `], [plan.status === "failed" ? "bad" : plan.status === "completed" ? "ok" : "amb", plan.status]]);
      }
    } else {
      log([["k", "boot"], ["", " console online"]]);
      log([["k", "boot"], ["", " voiceprint "], [print.enrolled ? "ok" : "amb", print.enrolled ? "loaded" : "not set"]]);
    }
    forgeUpdate(next);
    prev = next;
  }

  // The mood readout follows what the face is actually showing.
  setInterval(() => {
    const look = window.jarvisFace ? window.jarvisFace.current() : "neutral";
    $("expr").textContent = (look === "dry-wit" ? "DRY WIT" : look).toUpperCase();
    $("ro-mood").textContent = MOOD_NAME[look] || look.toUpperCase();
  }, 250);

  // ---------- waveform strip ----------
  const scope = $("scope"), ctx = scope.getContext("2d");
  function fit() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2), r = scope.getBoundingClientRect();
    scope.width = Math.max(1, Math.round(r.width * dpr));
    scope.height = Math.max(1, Math.round(r.height * dpr));
  }
  new ResizeObserver(fit).observe(scope);
  let amp = 0;
  function drawScope(now) {
    const t = now / 1000, st = prev ? prev.status : "online";
    const want = st === "speaking" ? .35 + Math.random() * .45 : st === "listening" ? .25 + Math.random() * .2 : st === "thinking" ? .12 : .03;
    amp += (want - amp) * .15;
    const w = scope.width, h = scope.height, mid = h / 2;
    ctx.clearRect(0, 0, w, h);
    ctx.lineWidth = Math.max(1, w / 900);
    ctx.strokeStyle = st === "listening" ? "#3dffa8" : st === "awaiting_approval" ? "#ffb547" : "#45e0ff";
    ctx.shadowColor = ctx.strokeStyle;
    ctx.shadowBlur = 6;
    ctx.beginPath();
    for (let x = 0; x <= w; x += 2) {
      const p = x / w;
      const env = Math.sin(p * Math.PI);
      const y = mid + env * amp * mid * .9 * (Math.sin(p * 38 + t * 9) * .6 + Math.sin(p * 91 - t * 13) * .4);
      x === 0 ? ctx.moveTo(x, y) : ctx.lineTo(x, y);
    }
    ctx.stroke();
    if (!reduce) requestAnimationFrame(drawScope);
  }

  // ---------- hand gestures (D127, docs/gestures.md part 3) ----------
  // Draws state.gestures (mode, readouts, "Now", the gesture log) and the "hand" socket messages: 21 [x, y] points in
  // 0..1, already mirrored to the owner's view. Only hand points reach the page, never video. A server without
  // state.gestures (older build) shows the collapsed "Gestures off" line. The canvas redraws only on new data.
  const BONES = [[0, 1], [1, 2], [2, 3], [3, 4], [0, 5], [5, 6], [6, 7], [7, 8], [5, 9], [9, 10], [10, 11], [11, 12], [9, 13], [13, 14], [14, 15], [15, 16], [13, 17], [0, 17], [17, 18], [18, 19], [19, 20]];
  const TIPS = new Set([4, 8, 12, 16, 20]);
  const CY = "#45e0ff", GREEN = "#3dffa8", AMBER = "#ffb547", TIP = "#cde8f4";
  const REASON = { battery: "on battery", "camera busy": "camera busy", "no camera": "no camera" };
  const GESTURES = [
    { key: "stop", name: "Open palm", does: "Stops Jarvis mid-sentence", how: "hold", hint: "Hold still for half a second while he talks" },
    { key: "tab", name: "Two-finger swipe", does: "Previous / next tab", how: "swipe", hint: "Index and middle finger up, swipe sideways" },
    { key: "throw", name: "Pinch and throw", does: "Previous / next window", how: "swipe", hint: "Pinch thumb and index, then throw sideways" },
    { key: "desktop", name: "Four-finger swipe", does: "Previous / next desktop", how: "swipe", hint: "Four fingers out, swipe sideways" },
    { key: "down", name: "Hand down", does: "Shows the desktop (again brings it all back)", how: "swipe", hint: "Open hand, drop it fast" },
    { key: "yes", name: "Thumbs up", does: "\"Yes\" to Jarvis's question", how: "hold", hint: "Only right after Jarvis asks; never approves a send, buy or delete" },
    { key: "no", name: "Thumbs down", does: "\"No\" to Jarvis's question", how: "hold", hint: "Only right after Jarvis asks" },
    { key: "count", name: "Fingers 1-5", does: "Picks option 1-5", how: "hold", hint: "Hold the count steady" },
    { key: "wake", name: "Wave", does: "Wakes Jarvis, like \"Hey Jarvis\"", how: "move", hint: "Two side-to-side swings" },
    { key: "sleep", name: "Finger on lips", does: "Jarvis goes to sleep", how: "hold", hint: "Index finger in front of your mouth" },
  ];
  const NUMBER = { one: 1, two: 2, three: 3, four: 4, five: 5 };
  function gestureSpec(name) {
    const n = String(name || "").toLowerCase();
    if (!n) return null;
    const key = n.includes("lips") || n.includes("sleep") ? "sleep"
      : n.includes("wave") || n.includes("wake") ? "wake"
      : n.includes("pinch") || n.includes("throw") ? "throw"
      : n.includes("four-finger") || n.includes("desktop") ? "desktop"
      : n.includes("hand down") ? "down"
      : n.includes("swipe") ? "tab"
      : n.includes("palm") || n === "stop" ? "stop"
      : n.includes("thumb") && n.includes("down") ? "no"
      : n.includes("thumb") || n === "yes" ? "yes"
      : /finger|count|[1-5]|one|two|three|four|five/.test(n) ? "count" : "";
    return GESTURES.find((g) => g.key === key) || null;
  }
  function actionFor(spec, name, app) {
    const n = String(name).toLowerCase(), dir = n.includes("left") ? "Previous" : n.includes("right") ? "Next" : "";
    if (spec.key === "tab" && dir) return `${dir} tab`;
    if (spec.key === "throw" && dir) return `${dir} window`;
    if (spec.key === "desktop" && dir) return `${dir} desktop`;
    if (spec.key === "count") {
      const digit = n.match(/[1-5]/), word = Object.keys(NUMBER).find((w) => n.includes(w));
      const count = digit ? digit[0] : word ? NUMBER[word] : "";
      if (count) return `Picks option ${count}`;
    }
    return spec.does;
  }

  const gView = $("gest-view"), gctx = gView.getContext("2d"), gCam = $("gest-cam");
  let gOn = false, gHand = null, gRaw = null, gSeenAt = 0, gShowRaw = false, gFiredUntil = 0, gTrail = [];
  let gSpec = null, gProgress = 0, gPhase = "watching", gQueued = false, gFadeTimer = 0, gLogKey = "", gBusy = false;

  (function buildGestureList() {
    const list = $("gest-list");
    for (const g of GESTURES) {
      const li = text("li");
      li.dataset.key = g.key;
      const body = text("div");
      body.append(text("b", "", g.name), text("span", "", g.does));
      li.append(body, text("em", "", g.how));
      list.append(li);
    }
  })();

  function gFit() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2), r = gView.getBoundingClientRect();
    gView.width = Math.max(1, Math.round(r.width * dpr));
    gView.height = Math.max(1, Math.round(r.height * dpr));
    gQueue();
  }
  new ResizeObserver(gFit).observe(gView);
  function gQueue() {
    if (gQueued) return;
    gQueued = true;
    requestAnimationFrame(gDraw);
  }
  const gFired = () => gPhase === "done" || performance.now() < gFiredUntil;
  function gDraw() {
    gQueued = false;
    const w = gView.width, h = gView.height, s = w / 400;
    gctx.clearRect(0, 0, w, h);
    const age = performance.now() - gSeenAt;
    // No new points for 300 ms: the skeleton fades out (at once with reduced motion).
    let alpha = !gOn || !gHand ? 0 : age <= 300 ? 1 : reduce ? 0 : Math.max(0, 1 - (age - 300) / 350);
    gCam.classList.toggle("nohand", gOn && alpha <= 0);
    if (alpha <= 0) return;
    if (alpha < 1) gQueue();
    const glow = gFired() ? GREEN : CY;
    const P = gHand.map(([x, y]) => [x * w, y * h]);
    gctx.globalAlpha = alpha;
    gctx.lineCap = "round";
    if (gSpec && gSpec.how === "swipe" && gTrail.length > 1) {  // swipe trail of the palm centre
      gctx.strokeStyle = glow;
      gctx.lineWidth = 3 * s;
      gctx.globalAlpha = alpha * .45;
      gctx.beginPath();
      gTrail.forEach(([x, y], i) => (i ? gctx.lineTo(x * w, y * h) : gctx.moveTo(x * w, y * h)));
      gctx.stroke();
      gctx.globalAlpha = alpha;
    }
    if (gShowRaw && gRaw) {
      gctx.fillStyle = AMBER;
      for (const [x, y] of gRaw) { gctx.beginPath(); gctx.arc(x * w, y * h, 2 * s, 0, 7); gctx.fill(); }
    }
    gctx.shadowColor = glow;
    gctx.shadowBlur = reduce ? 0 : 10 * s;
    gctx.strokeStyle = glow;
    gctx.lineWidth = 2.2 * s;
    gctx.beginPath();
    for (const [a, b] of BONES) { gctx.moveTo(P[a][0], P[a][1]); gctx.lineTo(P[b][0], P[b][1]); }
    gctx.stroke();
    P.forEach(([x, y], i) => {
      gctx.fillStyle = TIPS.has(i) ? TIP : glow;
      gctx.beginPath();
      gctx.arc(x, y, (TIPS.has(i) ? 4.2 : 3.2) * s, 0, 7);
      gctx.fill();
    });
    gctx.shadowBlur = 0;
    if (gSpec && gSpec.how === "hold" && gProgress > 0) {  // hold ring below the palm centre
      gctx.strokeStyle = glow;
      gctx.lineWidth = 3 * s;
      gctx.beginPath();
      gctx.arc(P[9][0], P[9][1] + 28 * s, 24 * s, -Math.PI / 2, -Math.PI / 2 + Math.min(1, gProgress) * Math.PI * 2);
      gctx.stroke();
    }
    gctx.globalAlpha = 1;
  }

  const okPoints = (pts) => Array.isArray(pts) && pts.length === 21 && pts.every((p) => Array.isArray(p) && Number.isFinite(p[0]) && Number.isFinite(p[1]));
  function hand(message) {
    if (!gOn || !okPoints(message.points)) return;  // empty points: no hand, so the skeleton fades on its own
    const now = performance.now();
    gHand = message.points;
    gRaw = okPoints(message.raw) ? message.raw : null;
    gSeenAt = now;
    gTrail.push([gHand[9][0], gHand[9][1], now]);
    while (gTrail.length && (gTrail.length > 24 || now - gTrail[0][2] > 700)) gTrail.shift();
    clearTimeout(gFadeTimer);
    gFadeTimer = setTimeout(gQueue, 310);
    gQueue();
  }

  function gFireLook() {
    const fired = gFired();
    gCam.classList.toggle("fired", fired);
    $("gest-name").classList.toggle("fired", fired);
    gQueue();
  }
  const num = (v) => (typeof v === "number" && Number.isFinite(v) ? v : null);
  // Only the owner's hand (D129): the header chip from state.gestures.owner, and the face-learning line (prompt and
  // step while "learn my face" runs; the hint while no face is learned and gesture mode is on).
  const OWNER_CHIP = {
    you: ["You ✓", "you", "Your face is confirmed: only your hands drive gestures"],
    "not you": ["Not your hand", "warn", "That hand isn't yours: gestures ignore it"],
    "no face": ["I don't see you", "warn", "Your face isn't in view: no gestures until it is"],
    "not learned": ["Face not learned", "muted", "Say \"learn my face\" so only your hands drive gestures"],
  };
  function drawOwner(g) {
    const chip = g ? OWNER_CHIP[g.owner] : null, who = $("gest-who");
    who.hidden = !chip;
    if (chip) {
      who.textContent = chip[0];
      who.className = `gest-who ${chip[1]}`;
      who.title = chip[2];
    }
    const face = g && g.face && typeof g.face === "object" ? g.face : null;
    const training = face && face.training && typeof face.training === "object" ? face.training : null;
    const hint = !training && g && g.on && g.owner === "not learned";
    const box = $("gest-face");
    box.hidden = !training && !hint;
    box.classList.toggle("training", Boolean(training));
    if (training) {
      const step = num(training.step) || 0, of = num(training.of) || 0;
      $("gest-face-head").textContent = "Learning your face";
      $("gest-face-step").textContent = of ? `Step ${step} of ${of}` : "";
      $("gest-face-text").textContent = String(training.prompt || "");
      $("gest-face-fill").style.width = of ? `${Math.round(Math.max(0, step - 1) / of * 100)}%` : "0%";
    } else if (hint) {
      $("gest-face-head").textContent = "Any hand works for now";
      $("gest-face-step").textContent = "";
      $("gest-face-text").textContent = "Face not learned: say \"learn my face\"";
    }
  }
  function drawGestures(g) {
    const on = Boolean(g && g.on);
    drawOwner(g);
    if (on !== gOn) {
      gOn = on;
      gHand = gRaw = null;
      gTrail = [];
      gQueue();
    }
    $("gest-panel").classList.toggle("off", !on);
    $("gest-off").hidden = on;
    $("gest-body").hidden = !on;
    $("gest-on").hidden = !g;
    $("gest-reason").textContent = !g ? "· not on this server yet" : g.reason ? `· ${REASON[g.reason] || g.reason}` : "";
    $("gest-tag").textContent = !g ? "N/A" : !on ? "OFF" : g.hand ? `${String(g.hand).toUpperCase()} HAND` : "WATCHING";
    if (!on) return;

    const fps = num(g.fps), lat = num(g.latency_ms), sure = num(g.sure ?? g.confidence ?? g.score);
    $("gest-fps").textContent = fps == null ? "—" : `${Math.round(fps)} fps`;
    $("gest-lat").textContent = lat == null ? "—" : `${Math.round(lat)} ms`;
    $("gest-conf").textContent = sure == null ? "—" : sure.toFixed(2);
    $("gest-app").textContent = g.app || "—";

    const phase = ["watching", "checking", "done"].includes(g.phase) ? g.phase : "watching";
    if (phase === "done" && gPhase !== "done") {  // a gesture fired: glow green for a moment even if "done" is brief
      gFiredUntil = performance.now() + 900;
      setTimeout(gFireLook, 920);
    }
    gPhase = phase;
    gSpec = gestureSpec(g.gesture);
    gProgress = Math.max(0, Math.min(1, num(g.progress) || 0));
    if (phase === "done") gProgress = 1;
    $("gest-phase").textContent = phase[0].toUpperCase() + phase.slice(1);
    $("gest-name").textContent = g.gesture || "No gesture";
    $("gest-action").textContent = gSpec ? actionFor(gSpec, g.gesture, g.app) : g.gesture ? "" : "Hold a gesture inside the zone";
    $("gest-ctx").textContent = !gSpec ? "" : gSpec.key === "tab" && g.app ? `Tabs in ${g.app}` : gSpec.hint;
    $("gest-meter-fill").style.width = `${Math.round(gProgress * 100)}%`;
    $("gest-meter").classList.toggle("done", phase === "done");
    $("gest-check").textContent = g.check || "Deliberate?";
    $("gest-pct").textContent = `${Math.round(gProgress * 100)}%`;
    for (const li of $("gest-list").children) li.classList.toggle("active", Boolean(gSpec) && li.dataset.key === gSpec.key);
    gFireLook();

    const rows = Array.isArray(g.log) ? g.log : [];
    const key = JSON.stringify(rows);
    if (key !== gLogKey) {
      gLogKey = key;
      const list = $("gest-log");
      list.replaceChildren();
      if (!rows.length) list.append(text("li", "empty", "No gestures yet."));
      for (const row of rows.slice().reverse()) {  // newest first
        const li = text("li");
        li.append(text("span", "", String(row.at || "")), text("b", "", String(row.text || "")));
        list.append(li);
      }
    }
  }

  async function setGestures(on) {
    if (gBusy) return;
    gBusy = true;
    $("gest-on").disabled = $("gest-toggle").disabled = true;
    try {
      const result = await request("/api/gestures", { on });
      if (result && Array.isArray(result.messages)) drawState(result);  // the state arrives over the socket otherwise
    } catch (error) {
      showError(error);
    } finally {
      gBusy = false;
      $("gest-on").disabled = $("gest-toggle").disabled = false;
    }
  }
  $("gest-on").addEventListener("click", () => setGestures(true));
  $("gest-toggle").addEventListener("click", () => setGestures(false));
  $("gest-raw").addEventListener("click", (event) => {
    gShowRaw = !gShowRaw;
    event.currentTarget.setAttribute("aria-pressed", String(gShowRaw));
    event.currentTarget.textContent = gShowRaw ? "Hide raw points" : "Show raw points";
    gQueue();
  });

  // ---------- buttons ----------
  const composer = $("chat-form"), toggle = $("type-toggle");
  function setTyping(on) {
    composer.classList.toggle("off", !on);
    toggle.setAttribute("aria-pressed", String(on));
    try { localStorage.setItem("jarvis-typing", on ? "1" : "0"); } catch { /* private window: not remembered */ }
  }
  let typing = true;
  try { typing = localStorage.getItem("jarvis-typing") !== "0"; } catch { /* default on */ }
  setTyping(typing);
  toggle.addEventListener("click", () => {
    const on = composer.classList.contains("off");
    setTyping(on);
    if (on) $("message-input").focus();
  });

  // One listener for every protocol button, the learned ones (D131) included.
  document.addEventListener("click", (event) => {
    const button = event.target.closest("[data-say]");
    if (!button || $("message-input").disabled) return;  // busy or a plan is waiting
    log([["k", "protocol"], ["", ` ${button.dataset.label || button.textContent.replace(/^P-\d+/, "").trim()}`]]);
    post("/api/chat", { message: button.dataset.say });
  });

  // Halt all: cancel a waiting plan and stop listening. A plan already running finishes its current step.
  $("halt-button").addEventListener("click", async () => {
    log([["k", "halt"], ["bad", " halt all"]]);
    if (prev?.pending_plan && prev.pending_plan.status !== "executing") await post("/api/cancel", { plan_id: prev.pending_plan.id });
    if (prev?.voice_mode) {
      earsOff = true;
      await post("/api/microphone/cancel", {});
      stopPhoneMicrophone();
    }
  });

  $("foot-host").textContent = location.hostname === "127.0.0.1" || location.hostname === "localhost" ? "LOCAL CONSOLE" : "REMOTE · PIN SESSION";

  // ---------- workshop mode: the skill forge (D131) ----------
  // state.forge = {job, skills}; job is forge.Job.snapshot() (stage, attempt, code, tests with their real answers,
  // fetches, the judge's verdict, events). While a job runs, the forge opens in the centre, the core shrinks into the
  // left column with the protocols under it; a moment after the skill is installed, refused or fails it all moves
  // back. A job that had already ended when this page first saw it doesn't reopen the workshop.
  const FX_STAGES = [["design", "Design"], ["write", "Write"], ["check", "Check"], ["test", "Test"], ["fix", "Fix"], ["judge", "Judge"], ["review", "Review"], ["installed", "Install"]];
  const FX_WALLS = [["check", "1 Code check"], ["builtins", "2 Builtins"], ["hook", "3 Audit hook"], ["secrets", "4 No secrets"]];
  const FX_KEYWORDS = new Set("and as assert break class continue def del elif else except finally for from global if import in is lambda None nonlocal not or pass raise return True False try while with yield".split(" "));
  const FX_TESTED = new Set(["test", "judge", "review", "installed"]);
  const fx = { on: false, id: null, live: false, ended: false, dismissed: false, code: "", attempt: 0, lastAt: 0, clock: 0, leave: 0, job: null, skillKey: null };

  // Python, one line at a time, as [className, text] pieces ("triple" carries an open """ string to the next line).
  function pyPieces(line, st) {
    const out = [];
    const put = (cls, t) => { if (!t) return; const last = out[out.length - 1]; if (last && last[0] === cls) last[1] += t; else out.push([cls, t]); };
    let i = 0;
    if (st.triple) {
      const end = line.indexOf(st.triple);
      if (end < 0) { put("tk-s", line); return out; }
      put("tk-s", line.slice(0, end + 3)); i = end + 3; st.triple = "";
    }
    const re = /(#.*$)|([rbfuRBFU]{0,2}("""|'''))|([rbfuRBFU]{0,2}(?:"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'))|([A-Za-z_]\w*)|(\s+|.)/y;
    let word = "";
    while (i < line.length) {
      re.lastIndex = i;
      const m = re.exec(line);
      if (!m) { put("", line.slice(i)); break; }
      i = re.lastIndex;
      if (m[1]) put("tk-c", m[1]);
      else if (m[2]) {
        const end = line.indexOf(m[3], i);
        if (end < 0) { put("tk-s", m[2] + line.slice(i)); st.triple = m[3]; break; }
        put("tk-s", m[2] + line.slice(i, end + 3)); i = end + 3;
      } else if (m[4]) put("tk-s", m[4]);
      else if (m[5]) { put(FX_KEYWORDS.has(m[5]) ? "tk-k" : word === "def" || word === "class" ? "tk-f" : "", m[5]); word = m[5]; }
      else put("", m[6]);
    }
    return out;
  }

  function fxCode(job) {
    const pre = $("fx-code");
    if (!job.code) {
      if (fx.code || !pre.firstChild) pre.replaceChildren(text("span", "empty", job.stage === "design" ? "Designing the skill: name, arguments, web services and tests…" : "Writing the code…"));
      fx.code = "";
      return;
    }
    if (job.code === fx.code) return;
    const before = fx.code ? new Set(fx.code.split("\n").map((l) => l.trim())) : null;
    fx.code = job.code;
    const st = { triple: "" };
    let firstNew = null;
    pre.replaceChildren(...job.code.split("\n").map((line, n) => {
      const row = text("span", "l");
      for (const [cls, value] of pyPieces(line, st)) row.append(cls ? text("span", cls, value) : value);
      if (!line) row.textContent = " ";
      if (before && line.trim() && !before.has(line.trim())) { row.classList.add("new"); firstNew = firstNew || row; }
      if (!reduce) row.style.animationDelay = `${Math.min(n * 18, 1200)}ms`;
      return row;
    }));
    pre.scrollTop = firstNew ? Math.max(0, firstNew.offsetTop - 60) : 0;
  }

  function fxRail(job) {
    const seen = new Set((job.events || []).map((e) => e.stage));
    const ended = job.stage === "failed" || job.stage === "stopped";
    let active = job.stage, bad = false;
    if (ended) {  // the last real stage it reached turns amber
      const real = (job.events || []).map((e) => e.stage).filter((s) => FX_STAGES.some(([k]) => k === s));
      active = real[real.length - 1] || "design"; bad = true;
    }
    const rail = $("fx-rail");
    rail.replaceChildren(...FX_STAGES.map(([key, label], n) => {
      const done = job.stage === "installed" || (seen.has(key) && key !== active) || (key === "design" && active !== "design");
      const step = text("div", `st ${key === active && job.stage !== "installed" ? (bad ? "bad" : "on") : done ? "done" : ""}`);
      step.append(text("div", "dot", done && key !== active ? "✓" : String(n + 1)), text("span", "", label));
      return step;
    }));
  }

  function fxSide(job) {
    const tested = FX_TESTED.has(job.stage) || (job.tests || []).length > 0;
    const refused = (job.fetches || []).filter((f) => /refused/.test(f.error || "")).length;
    const checked = tested || job.stage === "check" || (job.stage === "fix" && job.attempt > 0);
    $("fx-walls").replaceChildren(...FX_WALLS.map(([key, label]) => {
      const state = key === "hook" && refused ? "hit" : (key === "check" ? checked : tested) ? "armed" : "";
      const wall = text("div", `wall ${state}`, label);
      wall.append(text("small", "", state === "hit" ? `domain refused ×${refused}` : state ? "armed" : "idle"));
      return wall;
    }));

    const tests = job.tests || [];
    const list = $("fx-tests");
    if (!tests.length) list.replaceChildren(text("li", "empty", job.stage === "test" ? "Running in the sandbox, in parallel…" : "Run once the code is clean."));
    else list.replaceChildren(...tests.map((t) => {
      const row = text("li", `test ${t.ok ? "ok" : "no"}`);
      const body = text("div");
      const args = Object.entries(t.args || {}).map(([k, v]) => `${k}=${typeof v === "string" ? v : JSON.stringify(v)}`).join(", ");
      body.append(text("div", "q", args || "no arguments"), text("div", "", t.ok ? t.result : t.problem || t.result || "failed"));
      row.append(text("i", "", t.ok ? "✓" : "✗"), body);
      return row;
    }));
    $("fx-score").textContent = tests.length ? `${tests.filter((t) => t.ok).length}/${tests.length}` : "";

    const fetches = job.fetches || [];
    const net = $("fx-net");
    if (!fetches.length) net.replaceChildren(text("span", "empty", tested ? "No requests." : "No requests yet."));
    else net.replaceChildren(...fetches.map((f) => {
      const row = text("div");
      const isRefused = /refused/.test(f.error || "");
      const code = isRefused ? "REFUSED" : f.status ? `GET ${f.status}` : "GET ERR";
      row.append(text("span", isRefused ? "c-bad" : f.status && f.status < 400 ? "c-ok" : "c-amb", code), text("span", "", f.url + (f.error && !isRefused ? ` · ${f.error}` : "")));
      return row;
    }));

    const judge = $("fx-judge"), v = job.verdict;
    judge.className = `judge ${v ? (v.ok ? "yes" : "no") : ""}`;
    judge.replaceChildren(text("b", "", v ? (v.ok ? "Judge · agrees" : "Judge · not yet") : job.stage === "judge" ? "Judge · reading" : "Judge"),
      v ? v.text : job.stage === "judge" ? "A second model reads the real answers." : "Reads the real answers once every test passes.");

    $("fx-story").replaceChildren(...(job.events || []).map((e) => text("li", e.stage === "fix" || e.stage === "failed" || e.stage === "stopped" ? "bad" : e.stage === "installed" || e.stage === "review" ? "good" : "", e.text)));
    const story = $("fx-story"); story.scrollTop = story.scrollHeight;
    $("fx-stage").textContent = job.stage;
  }

  function fxTick() {
    const job = fx.job;
    if (!job || !job.started) return;
    const end = job.ended || Date.now() / 1000;
    $("fx-clock").textContent = `${Math.max(0, end - job.started).toFixed(1)} s`;
  }

  function fxDraw(job) {
    fx.job = job;
    $("fx-goal").textContent = clip(job.goal || "—", 80);
    $("fx-name").textContent = job.name || "—";
    $("fx-try").textContent = job.attempt ? `${job.attempt} of ${job.max_attempts}` : "—";
    $("fx-dom").textContent = (job.domains || []).join(", ") || "—";
    $("fx-zone").textContent = job.zone || "IST";
    fxRail(job);
    fxCode(job);
    fxSide(job);
    fxTick();
  }

  function workshop(on) {
    if (fx.on === on) return;
    fx.on = on;
    const core = $("core-panel"), proto = $("proto-panel"), wrap = $("fx-wrap");
    const focused = document.activeElement;
    document.querySelector(".app").classList.toggle("forge", on);
    if (on) { $("col-left").prepend(core); core.after(proto); }
    else { $("col-center").prepend(core); $("guard-panel").before(proto); }
    core.classList.toggle("mini", on);
    wrap.setAttribute("aria-hidden", on ? "false" : "true");
    wrap.inert = !on;
    if (focused && core.contains(focused) && document.activeElement !== focused) focused.focus();  // moving drops focus
    if (!reduce) { core.classList.remove("arrive"); void core.offsetWidth; core.classList.add("arrive"); }
    $("messages").scrollTop = $("messages").scrollHeight;
    clearInterval(fx.clock);
    if (on) fx.clock = setInterval(fxTick, 200);
    window.dispatchEvent(new Event("resize"));  // the scope and the face re-measure
    log([["k", "ui"], ["", on ? " workshop mode · forge started" : " console mode"]]);
  }

  // Learned skills join the protocols, numbered after the built-in ones.
  function fxSkills(skills) {
    const key = skills.map((s) => s.name).join(",");
    if (key === fx.skillKey) return;
    const before = fx.skillKey === null ? null : new Set(fx.skillKey.split(","));
    fx.skillKey = key;
    const quick = $("quick");
    quick.querySelectorAll(".learned").forEach((b) => b.remove());
    const base = quick.querySelectorAll("[data-say]").length;
    skills.forEach((skill, n) => {
      const words = skill.name.replace(/_/g, " ");
      const label = words.charAt(0).toUpperCase() + words.slice(1);
      const button = text("button", `cbtn learned${before && !before.has(skill.name) ? " fresh" : ""}`);
      button.type = "button";
      button.dataset.say = `Use my ${words} skill.`;
      button.dataset.label = label;
      button.title = skill.description || label;
      button.append(text("span", "", `P-${String(base + n + 1).padStart(2, "0")} · LEARNED`), label);
      quick.append(button);
    });
  }

  function forgeUpdate(next) {
    const forge = next.forge || {};
    fxSkills(forge.skills || []);
    const job = forge.job;
    if (!job) { clearTimeout(fx.leave); workshop(false); return; }
    if (job.id !== fx.id) {
      fx.id = job.id; fx.live = job.ended == null; fx.ended = false; fx.dismissed = false; fx.code = ""; fx.lastAt = 0;
      clearTimeout(fx.leave);
      if (!fx.live) fx.lastAt = Math.max(0, ...(job.events || []).map((e) => e.at));  // old news: no log replay
    }
    for (const e of job.events || []) {
      if (e.at <= fx.lastAt) continue;
      fx.lastAt = e.at;
      log([["k", "forge"], [e.stage === "failed" ? "bad" : e.stage === "fix" ? "amb" : e.stage === "installed" ? "ok" : "", ` ${e.stage} · ${clip(e.text, 60)}`]]);
    }
    if (!fx.live) return;
    if (job.ended == null && !fx.dismissed) workshop(true);
    if (fx.on) fxDraw(job);
    if (job.ended != null && !fx.ended) {  // let the final state show for a moment, then step back
      fx.ended = true;
      fx.leave = setTimeout(() => workshop(false), 2600);
    }
  }
  $("fx-leave").addEventListener("click", () => { fx.dismissed = true; workshop(false); });

  tick();
  setInterval(tick, 1000);
  for (const id of ["g-cpu", "g-mem", "g-dsk", "g-bat"]) gauge(id, null, "%");
  window.addEventListener("load", () => { poll(); setInterval(poll, 3000); });
  if (reduce) { fit(); drawScope(performance.now()); setInterval(() => drawScope(performance.now()), 1000); } else requestAnimationFrame(drawScope);
  window.jarvisHud = { update, hand };
})();
