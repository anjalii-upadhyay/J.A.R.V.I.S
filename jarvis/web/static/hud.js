"use strict";
// The HUD around the conversation (D115): rings, gauges, clock, the side panels (from /api/dashboard), the readouts
// around the face, the waveform strip, the system log (real events from the state), quick requests and Halt all.
// app.js calls jarvisHud.update(state) on every state change; it uses app.js's post() and phone-voice.js's helpers.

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

  document.querySelectorAll("[data-say]").forEach((button) => button.addEventListener("click", () => {
    if ($("message-input").disabled) return;  // busy or a plan is waiting
    log([["k", "protocol"], ["", ` ${button.textContent.replace(/^P-\d+/, "").trim()}`]]);
    post("/api/chat", { message: button.dataset.say });
  }));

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

  tick();
  setInterval(tick, 1000);
  for (const id of ["g-cpu", "g-mem", "g-dsk", "g-bat"]) gauge(id, null, "%");
  window.addEventListener("load", () => { poll(); setInterval(poll, 3000); });
  if (reduce) { fit(); drawScope(performance.now()); setInterval(() => drawScope(performance.now()), 1000); } else requestAnimationFrame(drawScope);
  window.jarvisHud = { update };
})();
