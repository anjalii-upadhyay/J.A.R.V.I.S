"use strict";
// Planning mode and the Task view (D133), from the approved "Jarvis Planning Mode" preview. While state.planning is
// active a full-screen layer (#planning) opens over the console: the console blurs and drifts back, a road map
// builds itself stop by stop as the server plans (typing in, rewriting, exiting), Jarvis's current sentence runs as
// a caption, and the owner can talk over him, confirm or cancel. Once the plan is confirmed the layer shows the
// task's steps as cards (state.tasks), with the approval buttons while a step waits for the owner.
// app.js calls jarvisPlanning.update(state) on every state change; this file uses app.js's post(). All words that
// come from the model (goal, point text, captions, results) are only ever set as text, never as HTML.

(() => {
  const root = document.getElementById("planning");
  if (!root) return;
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const cfg = { charMs: 25, wordMs: 330, instant: reduce, snap: reduce };   // instant: no typing or effects; snap: stops jump to their place (reduced motion, tests)
  const $ = (id) => document.getElementById(id);
  const app = document.querySelector(".app");
  const html = document.documentElement;
  const OPEN = new Set(["thinking", "paused", "ready", "confirmed", "failed"]);
  const NS = 44;
  const ICON = {
    ask: '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4.4 3.6-7 8-7s8 2.6 8 7"/>',
    doc: '<path d="M7 3h8l4 4v14H7z"/><path d="M15 3v4h4M10 12h6M10 16h6"/>',
    search: '<circle cx="11" cy="11" r="6"/><path d="M16 16l5 5"/>',
    code: '<path d="M9 8l-5 4 5 4M15 8l5 4-5 4"/>',
    test: '<path d="M9 3h6M10 3v6l-5 9a2 2 0 0 0 2 3h10a2 2 0 0 0 2-3l-5-9V3"/>',
    sheet: '<rect x="4" y="4" width="16" height="16"/><path d="M4 10h16M4 15h16M10 4v16"/>',
    phone: '<rect x="7" y="2.5" width="10" height="19" rx="2"/><path d="M11 18.5h2"/>',
    cal: '<rect x="4" y="5" width="16" height="15" rx="2"/><path d="M4 10h16M9 3v4M15 3v4"/>',
    hand: '<path d="M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5L18 18M18 6l-2.5 2.5M8.5 15.5L6 18"/>',
    lock: '<rect x="6" y="11" width="12" height="9" rx="1.5"/><path d="M9 11V8a3 3 0 0 1 6 0v3"/>',
  };
  const LV_NOTE = ["Runs by itself.", "Runs once you have trusted it three times.", "Asks you first, every time."];
  const SUGGEST = ["Skip the last step", "Add a step to check with me first", "Make it shorter"];

  function el(tag, cls, txt) {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (txt !== undefined) n.textContent = txt;
    return n;
  }
  function icon(name) {
    const s = document.createElementNS("http://www.w3.org/2000/svg", "svg");
    s.setAttribute("viewBox", "0 0 24 24");
    s.setAttribute("aria-hidden", "true");
    s.innerHTML = ICON[name] || ICON.hand;   // fixed strings above, never model text
    return s;
  }
  const fmtEst = (s) => "~" + (s >= 3600 ? Math.round(s / 360) / 10 + " h" : Math.max(1, Math.round(s / 60)) + " min");
  const phClass = (ph) => "pl-p" + (Math.abs(parseInt(ph, 10) || 0) % 3);
  const call = (path, body) => (typeof window.post === "function" ? window.post(path, body) : Promise.resolve());

  // ---------- state ----------
  let open = false, ready = false, view = "map", token = 0, shownId = null, dismissed = null, firstSeen = true;
  let lastSig = "", cur = null, tasks = [], pendingPlan = null, stillNext = false, lastStatus = null, lastYou = null;
  let items = [], selected = null, finished = false, slots = 8, phases = [];
  let layoutMode = "h", WW = 0, H = 400, STEP = 100, raf = 0, lastT = 0, typeT = 0, taskSig = "";
  const timers = [];
  const lay = { future: [], start: null, flag: null };
  const bandEls = {};
  const cap = { seq: null, kind: "", n: 0, spans: [], timer: 0, frozenSeq: undefined, instant: false };
  const later = (ms, fn) => { const t = setTimeout(fn, ms); timers.push(t); return t; };

  // ---------- opening and closing (the console steps back) ----------
  function enter(p, instant) {
    open = true; ready = false; token++;
    timers.splice(0).forEach(clearTimeout);
    if (shownId !== p.id) resetView();
    html.classList.add("pl-lock");
    root.removeAttribute("inert");
    root.setAttribute("aria-hidden", "false");
    view = p.status === "confirmed" ? "task" : "map";
    root.dataset.view = view;
    $("pl-goal").textContent = p.goal || "";
    $("pl-tgoal").textContent = p.goal || "";
    setChip(p.status);
    youLine(p);
    startFrames();
    if (instant || cfg.instant) {
      html.classList.add("pl-instant");
      app.classList.add("plan-out", "plan-gone");
      app.inert = true;
      root.classList.add("on");
      ready = true; stillNext = true;
      requestAnimationFrame(() => requestAnimationFrame(() => html.classList.remove("pl-instant")));
      return;
    }
    app.classList.remove("plan-gone");
    app.classList.add("plan-out");                       // blur, dim, drift back (~0.9 s)
    later(900, () => root.classList.add("on"));          // the planning layer fades in, title and caption drop in
    later(1900, () => { app.classList.add("plan-gone"); app.inert = true; });   // then the console fades out for good
    later(2600, () => { ready = true; if (cur) render(cur); });
  }
  function leave() {
    if (!open) return;
    open = false; ready = false; token++;
    timers.splice(0).forEach(clearTimeout);
    app.inert = false;
    app.classList.remove("plan-gone");                    // the console fades back in
    root.classList.remove("on");
    root.setAttribute("inert", "");
    root.setAttribute("aria-hidden", "true");
    later(700, () => {
      if (open) return;
      app.classList.remove("plan-out");
      html.classList.remove("pl-lock");
      stopFrames();
      resetView();
      window.dispatchEvent(new Event("resize"));          // the face and the scope re-measure
    });
  }
  function resetView() {
    clearTimeout(typeT); typeT = 0;
    clearTimeout(cap.timer); cap.timer = 0; cap.seq = null; cap.n = 0; cap.spans = []; cap.frozenSeq = undefined;
    items.forEach((it) => { it.nd.remove(); it.co.remove(); clearTimeout(it.revT); });
    items = []; selected = null; finished = false; shownId = null; lastStatus = null; lastYou = null; taskSig = ""; lastSig = ""; setChip.last = null;
    $("pl-nodes").replaceChildren(); $("pl-bands").replaceChildren();
    Object.keys(bandEls).forEach((k) => delete bandEls[k]);
    $("pl-detail").hidden = true;
    $("pl-capt").replaceChildren(); $("pl-caps").textContent = ""; $("pl-cap").className = "pl-cap";
    $("pl-stats").replaceChildren(); $("pl-you").textContent = ""; $("pl-msg").value = "";
    $("pl-tcards").replaceChildren(); $("pl-tacts").replaceChildren(); $("pl-tsay").replaceChildren(); $("pl-thint").replaceChildren();
    $("pl-mflag").classList.remove("on");
    root.dataset.view = "map"; view = "map";
  }
  function backToConsole() {
    if (cur) dismissed = cur.id;
    call("/api/planning/close", {});
    leave();
  }

  // ---------- the state feed ----------
  function update(state) {
    const first = firstSeen; firstSeen = false;
    const p = (state && state.planning) || null;
    tasks = (state && state.tasks) || [];
    pendingPlan = (state && state.pending_plan) || null;
    if (!p) { dismissed = null; cur = null; if (open) leave(); return; }
    if (dismissed === p.id || !OPEN.has(p.status)) {
      if (p.status === "cancelled") dismissed = p.id;
      if (open) leave();
      return;
    }
    cur = p;
    if (!open) enter(p, first);
    const sig = JSON.stringify([p, tasks.find((x) => x.id === p.tid) || null, pendingPlan && [pendingPlan.id, pendingPlan.confirmation_phrase]]);
    if (ready && sig === lastSig) return;   // the console pushes state often; redraw only when the plan or its task changed
    lastSig = sig;
    if (!ready) {   // still on the way in: only the header moves until the console has stepped back
      $("pl-goal").textContent = p.goal || ""; $("pl-tgoal").textContent = p.goal || "";
      setChip(p.status);
      return;
    }
    render(p);
  }

  function render(p) {
    shownId = p.id;
    courseLabels(p);
    phases = Array.isArray(p.phases) ? p.phases : [];
    slots = Math.max(2, parseInt(p.slots, 10) || 8);
    finished = p.status === "ready" || p.status === "confirmed";
    $("pl-goal").textContent = p.goal || "";
    $("pl-tgoal").textContent = p.goal || "";
    const wantView = p.status === "confirmed" ? "task" : "map";
    if (view !== wantView) { view = wantView; root.dataset.view = view; closeDetail(); }
    setChip(p.status);
    if (!lay.start) layout();
    const first = stillNext;                         // entered with the page already mid-plan: no animation
    reconcile(p, first);
    showCaption(p, first);
    stillNext = false;
    layout();
    paintOrb(p);
    footer(p);
    stats(p);
    youLine(p);
    if (view === "task") renderTask(p);
    lastStatus = p.status;
  }

  // ---------- a course (D160): the same road, with lessons for stops and modules for bands ----------
  const LEVEL = { b: "BEGINNER", i: "INTERMEDIATE", p: "PRO" };
  let isCourse = false;
  function courseLabels(p) {
    isCourse = p.kind === "course";
    root.classList.toggle("course", isCourse);
    root.querySelector(".pl-eyebrow").textContent = isCourse ? `PLANNING MODE · NEW COURSE · ${LEVEL[p.level] || "BEGINNER"}` : "PLANNING MODE";
    $("pl-confirm").textContent = isCourse ? "CONFIRM & START TEACHING" : "CONFIRM & RUN";
    $("pl-mflag").querySelector("span").textContent = isCourse ? "COURSE DONE" : "GOAL";
    $("pl-msg").placeholder = isCourse ? "Talk over Jarvis: “I already know the basics”, “add a lesson on encryption”, “make it shorter”"
      : "Talk over Jarvis: “skip step 3”, “add a test call”, “make it faster”";
  }

  // ---------- header, chip, orb ----------
  function setChip(status) {
    if (setChip.last === status + isCourse) return;
    setChip.last = status + isCourse;
    const c = $("pl-chip");
    c.replaceChildren();
    const map = { thinking: ["", "THINKING"], paused: ["listen", "PAUSED"], ready: ["ready", isCourse ? "COURSE READY" : "PLAN READY"], confirmed: ["run", "CONFIRMED"], failed: ["bad", "FAILED"] };
    const [cls, label] = map[status] || ["", String(status || "").toUpperCase()];
    c.className = "pl-chip " + cls;
    c.append(label);
    if (status === "thinking") c.append(el("span", "d"));
  }
  function paintOrb(p) {
    const speaking = cap.timer !== 0;
    $("pl-orb").className = "pl-orb " + (p.status === "paused" ? "listening" : speaking ? "speaking" : p.status === "thinking" ? "thinking" : "");
  }
  function youLine(p) {
    const said = (p.you || "").trim();
    const heard = (p.heard || "").replace(/^\s*(?:hey\s+)?jarvis[,:\s]+/i, "").trim();
    const line = said || heard;
    if (said === lastYou && $("pl-you").textContent) return;
    lastYou = said;
    $("pl-you").textContent = line ? "“" + line + "”" : "";
  }
  function stats(p) {
    const box = $("pl-stats"); box.replaceChildren();
    const n = items.length;
    if (!n || p.status === "failed") return;
    const bold = (txt, cls) => { const s = el("span", cls); s.append(el("b", "", txt)); return s; };
    if (finished) {
      const total = items.reduce((a, i) => a + (Number(i.data.est) || 0), 0);
      const asks = items.filter((i) => i.data.lv === 2).length;
      const s1 = bold(`${n} STEPS`), s2 = bold(fmtEst(total)), s3 = bold(`${asks} ASK YOU FIRST`, "lk");
      s2.append(" estimate"); s3.append(" (amber lock)");
      box.append(s1, s2, s3, el("span", "", "Tap any stop for detail"));
    } else {
      box.append(bold(`${n} STEP${n === 1 ? "" : "S"} SO FAR`));
    }
  }

  // ---------- captions: what Jarvis says, shown as he says it ----------
  function showCaption(p, first) {
    const c = p.caption, box = $("pl-cap"), paused = p.status === "paused";
    if (p.status === "failed" && p.error) {
      const key = "err:" + p.error;
      if (cap.seq !== key) {
        clearTimeout(cap.timer); cap.timer = 0; cap.seq = key; cap.spans = []; cap.n = 0;
        box.className = "pl-cap err"; $("pl-capk").textContent = "ERROR";
        $("pl-capt").textContent = p.error; $("pl-caps").textContent = p.error; $("pl-carry").hidden = true;
      }
      return;
    }
    if (paused && lastStatus !== "paused") cap.frozenSeq = cap.seq;   // the sentence he was in the middle of when cut off
    if (!c || !c.text) {
      if (cap.seq !== null) { clearTimeout(cap.timer); cap.timer = 0; cap.seq = null; cap.spans = []; $("pl-capt").replaceChildren(); $("pl-caps").textContent = ""; box.className = "pl-cap"; }
      return;
    }
    if (c.seq !== cap.seq || c.kind !== cap.kind) newCaption(c, first);
    const frozen = paused && cap.seq === cap.frozenSeq;
    if (frozen) { clearTimeout(cap.timer); cap.timer = 0; }
    else if (cap.n < cap.spans.length && !cap.timer && !cap.instant) cap.timer = setTimeout(revealNext, cfg.wordMs);
    box.classList.toggle("cut", frozen && cap.n < cap.spans.length);
    $("pl-carry").hidden = !paused;
  }
  function newCaption(c, first) {
    clearTimeout(cap.timer); cap.timer = 0;
    cap.seq = c.seq; cap.kind = c.kind; cap.n = 0;
    const words = String(c.text).trim().split(/\s+/);
    const line = $("pl-capt"); line.replaceChildren();
    cap.spans = words.map((w, i) => { const s = el("span", "pl-w", w); line.append(s); if (i < words.length - 1) line.append(" "); return s; });
    $("pl-cap").className = "pl-cap" + (c.kind === "think" ? " think" : c.kind === "reply" ? " reply" : "");
    $("pl-capk").textContent = c.kind === "think" ? "THINKING ALOUD" : c.kind === "reply" ? "JARVIS" : "PLANNING";
    $("pl-caps").textContent = c.text;   // the screen reader hears the whole sentence once; the word-by-word spans are hidden from it
    cap.instant = cfg.instant || !!first;
    if (cap.instant) { cap.spans.forEach((s) => s.classList.add("on")); cap.n = cap.spans.length; }
    else revealNext();
  }
  function revealNext() {
    cap.timer = 0;
    if (cap.n < cap.spans.length) cap.spans[cap.n++].classList.add("on");
    if (cap.n < cap.spans.length) cap.timer = setTimeout(revealNext, cfg.wordMs);
    else if (cur) paintOrb(cur);
  }

  // ---------- footer: input, suggestions, confirm strip ----------
  function footer(p) {
    const st = p.status, active = st === "thinking" || st === "paused" || st === "ready";
    $("pl-form").hidden = !active; $("pl-sugg").hidden = !active;
    $("pl-carry").hidden = st !== "paused";
    $("pl-cancel").hidden = st !== "ready"; $("pl-confirm").hidden = st !== "ready"; $("pl-back-map").hidden = st !== "failed";
    $("pl-acts").classList.toggle("hide", !(st === "ready" || st === "failed"));
  }
  function send(text) {
    text = String(text || "").trim();
    if (!text) return;
    $("pl-msg").value = "";
    lastYou = text; $("pl-you").textContent = "“" + text + "”";
    call("/api/chat", { message: text });
  }
  function talk() {
    if (cur && cur.status !== "paused") call("/api/planning/pause", {});
    $("pl-msg").focus();
  }
  function act(btn, path) {
    if (btn.disabled) return;
    btn.disabled = true;
    Promise.resolve(call(path, {})).finally(() => { btn.disabled = false; });
  }

  // ---------- the road ----------
  function makeItem(pt, idx, still) {
    const it = { id: pt.id, data: pt, target: String(pt.text || ""), shown: "", typing: false, rev: false, gone: false, pendingText: null, revT: 0, snap: still,
      cur: { x: 0, y: 0 }, tgt: null, dir: "up", cw: 200, mx: 0 };
    if (still) it.shown = it.target;
    const nd = el("div", "pl-nd" + (still ? " still" : "")), btn = el("button"), co = el("div", "pl-co"), inner = el("div", "pl-co-in");
    btn.type = "button";
    btn.append(icon(pt.icon), el("span", "no"));
    const lk = el("span", "lk"); lk.append(icon("lock")); btn.append(lk);
    nd.append(btn);
    it.eb = el("span", "pl-eb"); it.tx = el("span", "pl-tx"); it.lvEl = el("span", "pl-lv"); it.estEl = el("span");
    const mt = el("span", "pl-mt"); mt.append(it.lvEl, it.estEl);
    inner.append(it.eb, it.tx, mt); co.append(inner);
    it.nd = nd; it.co = co; it.btn = btn; it.badge = btn.querySelector(".no"); it.tx.textContent = it.shown;
    const prev = items[idx - 1], next = items[idx];
    const from = prev && next ? { x: (prev.cur.x + next.cur.x) / 2, y: (prev.cur.y + next.cur.y) / 2 } : prev ? { ...prev.cur } : lay.start ? { ...lay.start } : { x: 0, y: 0 };
    it.cur = { ...from };
    const open_ = () => select(it);
    nd.addEventListener("click", open_); co.addEventListener("click", open_);
    $("pl-nodes").append(nd, co);
    items.splice(idx, 0, it);
    fillMeta(it);
    place(it);
    if (!still && layoutMode === "v") later(450, () => { if (!it.gone) it.nd.scrollIntoView({ block: "nearest", behavior: cfg.instant ? "auto" : "smooth" }); });
    return it;
  }
  function fillMeta(it) {
    const d = it.data, lv = [0, 1, 2].includes(d.lv) ? d.lv : 0;
    it.eb.textContent = phases[d.ph] || "PHASE " + ((parseInt(d.ph, 10) || 0) + 1);
    it.lvEl.className = "pl-lv L" + lv; it.lvEl.textContent = "L" + lv;
    it.estEl.textContent = fmtEst(Number(d.est) || 0);
    ["pl-p0", "pl-p1", "pl-p2"].forEach((c) => it.nd.classList.remove(c));
    it.nd.classList.add(phClass(d.ph));
  }
  function updateItem(it, pt) {
    const old = it.data;
    it.data = pt;
    fillMeta(it);
    if (String(pt.text || "") !== it.target || (it.pendingText !== null && String(pt.text || "") !== it.pendingText) || pt.rev !== old.rev) rewrite(it, String(pt.text || ""));
    if (selected === it) showDetail(it);
  }
  function rewrite(it, text) {
    it.pendingText = text;
    clearTimeout(it.revT);
    if (cfg.instant) { it.pendingText = null; it.rev = false; it.target = it.shown = text; it.tx.textContent = text; paintCo(it); return; }
    it.rev = true; paintCo(it);                           // the old words get struck through...
    it.revT = setTimeout(() => {                          // ...then the new ones are typed in
      it.rev = false; it.shown = ""; it.target = text; it.pendingText = null; it.tx.textContent = "";
      paintCo(it); kick();
    }, 750);
  }
  function removeItem(it) {
    it.gone = true; clearTimeout(it.revT);
    it.nd.classList.add("gone"); it.co.classList.add("gone");
    if (selected === it) closeDetail();
    setTimeout(() => { it.nd.remove(); it.co.remove(); }, 520);
  }
  function reconcile(p, first) {
    const pts = Array.isArray(p.points) ? p.points : [];
    const keep = new Set(pts.map((x) => x.id));
    items.filter((i) => !keep.has(i.id)).forEach(removeItem);
    items = items.filter((i) => keep.has(i.id));
    const byId = new Map(items.map((i) => [i.id, i]));
    const still = first && !items.length;
    const next = [];
    pts.forEach((pt, idx) => {
      let it = byId.get(pt.id);
      if (!it) it = makeItem(pt, Math.min(idx, items.length), still); else updateItem(it, pt);
      next.push(it);
    });
    items = next;                                         // plan order: stops slide to their new places
    kick();
  }

  // typing: one stop at a time, in plan order; faster when a lot is waiting
  function kick() { if (!typeT) typeT = setTimeout(typeStep, 0); }
  function typeStep() {
    typeT = 0;
    const it = items.find((i) => !i.rev && i.shown.length < i.target.length);
    items.forEach((i) => { const on = i === it; if (i.typing !== on) { i.typing = on; paintCo(i); paintNd(i); } });
    if (!it) { items.forEach((i) => { paintCo(i); paintNd(i); }); return; }
    const pending = items.reduce((a, i) => a + (i.rev ? 0 : i.target.length - i.shown.length), 0);
    const ms = cfg.instant ? 0 : pending > 150 ? 8 : pending > 80 ? 14 : cfg.charMs;
    it.shown = cfg.instant ? it.target : it.target.slice(0, it.shown.length + 1);
    it.tx.textContent = it.shown;
    if (it.shown.length >= it.target.length) { it.typing = false; paintCo(it); paintNd(it); }
    typeT = setTimeout(typeStep, ms);
  }
  function paintCo(it) {
    const doneNow = !it.typing && !it.rev && it.target.length > 0 && it.shown.length >= it.target.length;
    it.co.className = `pl-co ${it.dir} ${phClass(it.data.ph)}` + (it.typing ? " typing" : "") + (doneNow ? " done" : "") + (it.rev ? " rev" : "") + (it.gone ? " gone" : "");
  }
  function paintNd(it) {
    const last = items[items.length - 1];
    it.nd.classList.toggle("think", it.typing || (cur && cur.status === "thinking" && it === last));
  }

  // layout, ported from the preview: a winding road in a row (wide) or a column (under 640 px)
  function layout() {
    const world = $("pl-world");
    WW = world.clientWidth; layoutMode = WW < 640 ? "v" : "h";
    const n = items.length, count = finished ? Math.max(n, 2) : Math.max(slots, n + 1), fut = [];
    if (layoutMode === "h") {
      H = 400; world.style.height = H + "px";
      const m = 92, cy = H / 2, amp = 48; STEP = (WW - 2 * m) / (count - 1);
      const pos = (i) => ({ x: m + i * STEP, y: cy + (i % 2 ? amp : -amp) });
      items.forEach((it, i) => { it.tgt = pos(i); it.dir = i % 2 ? "down" : "up"; it.cw = Math.min(250, STEP * 1.8); const x = it.tgt.x; it.mx = Math.min(Math.max(-it.cw / 2, 6 - x), WW - 6 - it.cw - x); });
      for (let i = n; i < count; i++) fut.push(pos(i));
      lay.start = { x: 30, y: cy }; lay.flag = { x: WW - 34, y: cy };
    } else {
      const m = 74, amp = Math.min(62, WW * 0.17), cx = WW / 2; STEP = 112; H = m + (count - 1) * STEP + 104; world.style.height = H + "px";
      const pos = (i) => ({ x: cx + (i % 2 ? amp : -amp), y: m + i * STEP });
      items.forEach((it, i) => { it.tgt = pos(i); const right = i % 2 === 1; it.dir = right ? "sl" : "sr"; const avail = right ? it.tgt.x - 48 : WW - 12 - (it.tgt.x + 36); it.cw = Math.max(110, Math.min(230, avail)); it.mx = right ? -(it.cw + 36) : 36; });
      for (let i = n; i < count; i++) fut.push(pos(i));
      lay.start = { x: cx - amp, y: 22 }; lay.flag = { x: cx, y: m + (count - 1) * STEP + 52 };
    }
    lay.future = finished || (cur && cur.status === "failed") ? [] : fut;
    items.forEach((it, i) => {
      it.badge.textContent = i + 1;
      it.btn.setAttribute("aria-label", `Step ${i + 1}: ${it.target}`);
      it.nd.classList.toggle("ask", finished && it.data.lv === 2);
      paintCo(it); paintNd(it);
      if (it.snap || cfg.snap) { it.cur = { ...it.tgt }; it.snap = false; place(it); }
      it.co.style.width = it.cw + "px"; it.co.style.marginLeft = it.mx + "px"; it.co.style.setProperty("--sx", layoutMode === "h" ? -it.mx + "px" : "50%");
    });
    $("pl-road").setAttribute("viewBox", `0 0 ${WW} ${H}`);
    if (cfg.snap) paintRoad();
    const fl = $("pl-mflag"); fl.style.left = lay.flag.x - 18 + "px"; fl.style.top = lay.flag.y - 18 + "px"; fl.classList.toggle("on", finished);
    const st = $("pl-mstart"); st.style.left = lay.start.x - 6 + "px"; st.style.top = lay.start.y - 6 + "px"; st.firstElementChild.style.display = layoutMode === "v" ? "none" : "";
  }
  function place(it) {
    it.nd.style.transform = `translate(${it.cur.x - NS / 2}px,${it.cur.y - NS / 2}px)`;
    it.co.style.transform = `translate(${it.cur.x}px,${it.cur.y}px)`;
  }
  function pathD(pts) {
    if (pts.length < 2) return "";
    let d = `M${pts[0].x},${pts[0].y}`;
    for (let i = 0; i < pts.length - 1; i++) {
      const p0 = pts[i - 1] || pts[i], p1 = pts[i], p2 = pts[i + 1], p3 = pts[i + 2] || p2;
      d += ` C${p1.x + (p2.x - p0.x) / 6},${p1.y + (p2.y - p0.y) / 6} ${p2.x - (p3.x - p1.x) / 6},${p2.y - (p3.y - p1.y) / 6} ${p2.x},${p2.y}`;
    }
    return d;
  }
  function frame(now) {
    raf = open ? requestAnimationFrame(frame) : 0;
    if (view !== "map") return;
    const dt = Math.min(0.1, Math.max(0, (now - lastT) / 1000)); lastT = now;
    const k = cfg.instant || cfg.snap ? 1 : 1 - Math.exp(-dt * 7.5);
    items.forEach((it) => {
      if (!it.tgt) return;
      it.cur.x += (it.tgt.x - it.cur.x) * k; it.cur.y += (it.tgt.y - it.cur.y) * k;
      place(it);
    });
    paintRoad();
  }
  function paintRoad() {
    const road = ["pl-r1", "pl-r2", "pl-r3"].map($);
    if (items.length && lay.start) {
      const pts = [lay.start, ...items.map((i) => i.cur)];
      if (finished) pts.push(lay.flag);
      const d = pathD(pts); road.forEach((r) => r.setAttribute("d", d));
      $("pl-rf").setAttribute("d", lay.future.length ? pathD([items[items.length - 1].cur, ...lay.future]) : "");
    } else { road.forEach((r) => r.setAttribute("d", "")); $("pl-rf").setAttribute("d", ""); }
    phases.forEach((name, p) => {
      const mine = items.filter((i) => i.data.ph === p); let b = bandEls[p];
      if (!mine.length) { if (b) b.style.display = "none"; return; }
      if (!b) { b = bandEls[p] = el("div", `pl-band ${phClass(p)}`); b.append(el("span")); $("pl-bands").append(b); }
      b.firstChild.textContent = `PHASE ${p + 1} · ${name}`;
      b.style.display = "block";
      const half = STEP / 2;
      if (layoutMode === "h") {
        const x0 = Math.max(0, Math.min(...mine.map((i) => i.cur.x)) - half), x1 = Math.min(WW, Math.max(...mine.map((i) => i.cur.x)) + half);
        Object.assign(b.style, { left: x0 + "px", width: x1 - x0 + "px", top: "0", bottom: "0", height: "" });
      } else {
        const y0 = Math.max(0, Math.min(...mine.map((i) => i.cur.y)) - half), y1 = Math.min(H, Math.max(...mine.map((i) => i.cur.y)) + half);
        Object.assign(b.style, { left: "0", width: "100%", top: y0 + "px", height: y1 - y0 + "px", bottom: "auto" });
      }
    });
  }
  function startFrames() { if (!raf) { lastT = performance.now(); raf = requestAnimationFrame(frame); } }
  function stopFrames() { if (raf) cancelAnimationFrame(raf); raf = 0; }

  // ---------- tap a stop for its detail ----------
  function select(it) {
    if (!it.shown) return;
    selected = it;
    showDetail(it);
  }
  function showDetail(it) {
    items.forEach((i) => i.nd.classList.toggle("sel", i === it));
    const d = it.data, box = $("pl-detail"), lv = [0, 1, 2].includes(d.lv) ? d.lv : 0;
    box.replaceChildren();
    const x = el("button", "x", "×"); x.type = "button"; x.setAttribute("aria-label", "Close"); x.addEventListener("click", closeDetail);
    box.append(x, el("h3", "", `${isCourse ? "Lesson" : "Step"} ${items.indexOf(it) + 1}. ${d.text || ""}`));
    const row = (label, body) => { const r = el("div", "pl-drow"); r.append(el("span", "", label), body); box.append(r); };
    if (isCourse) {
      if (d.what) row("YOU WILL SEE", el("p", "", d.what));
      if (d.out) row("NEW TERMS", el("p", "", String(d.out).replace(/^new terms:\s*/i, "")));
      row("TIME", el("p", "", fmtEst(Number(d.est) || 0)));
      box.hidden = false;
      return;
    }
    if (d.what) row("WHAT I DO", el("p", "", d.what));
    if (d.tools && d.tools.length) { const c = el("div", "pl-chips"); d.tools.forEach((t) => c.append(el("span", "", String(t)))); row("USES", c); }
    const perm = el("p"); perm.append(el("span", `pl-lv L${lv}`, "L" + lv), "  " + LV_NOTE[lv]);
    row("PERMISSION", perm);
    if (d.out) row("YOU GET", el("p", "", d.out));
    row("TIME", el("p", "", fmtEst(Number(d.est) || 0)));
    box.hidden = false;
  }
  function closeDetail() { $("pl-detail").hidden = true; items.forEach((i) => i.nd.classList.remove("sel")); selected = null; }

  // ---------- the task view: the confirmed plan as cards ----------
  function renderTask(p) {
    const t = tasks.find((x) => x.id === p.tid) || null;
    const pts = Array.isArray(p.points) ? p.points : [];
    const steps = t && Array.isArray(t.steps) && t.steps.length ? t.steps : pts.map((pt) => ({ title: pt.text, status: "waiting", result: "", level: pt.lv }));
    const mapped = steps.length === pts.length;      // then each step lines up with its stop (phase, expected output)
    const waitApproval = !!t && t.status === "waiting" && t.waiting_for === "approval";
    const waitYou = !!t && t.status === "waiting" && t.waiting_for === "you";
    const firstOpen = steps.findIndex((s) => s.status !== "done" && s.status !== "skipped");
    const cards = steps.map((s, i) => {
      const pt = mapped ? pts[i] : null;
      let c = "q", tag = "QUEUED" + (pt && pt.est ? " · " + fmtEst(Number(pt.est) || 0) : "");
      if (s.status === "running") { c = "r"; tag = "RUNNING"; }
      else if (s.status === "done") { c = "d"; tag = "DONE"; }
      else if (s.status === "failed") { c = "f"; tag = "FAILED"; }
      else if (s.status === "cancelled") { c = "f"; tag = "DENIED"; }
      else if (s.status === "skipped") { c = "b"; tag = "BLOCKED"; }
      if (i === firstOpen && waitApproval) { c = "a"; tag = "ASKS FIRST"; }
      else if (i === firstOpen && waitYou) { c = "a"; tag = "YOUR TURN"; }
      const lv = [0, 1, 2].includes(s.level) ? s.level : pt && [0, 1, 2].includes(pt.lv) ? pt.lv : 0;
      return { c, tag, lv, title: String(s.title || ""), desc: String(s.result || (pt && pt.out) || ""), ph: pt ? pt.ph : 0, eb: pt ? (phases[pt.ph] || "") : "STEP " + (i + 1) };
    });
    const done = cards.filter((c) => c.c === "d").length;
    const asks = steps.filter((s, i) => (s.level === 2 || (mapped && pts[i].lv === 2)) && s.status !== "done" && s.status !== "skipped").length;
    const tstatus = t ? t.status : "running";
    const chip = { running: ["run", "RUNNING"], waiting: ["listen", "WAITING"], done: ["ready", "COMPLETE"], failed: ["bad", "STOPPED"], cancelled: ["bad", "STOPPED"] }[tstatus] || ["run", "RUNNING"];
    let say = "";
    if (t && t.status === "waiting") say = t.waiting || (firstOpen >= 0 ? `Step ${firstOpen + 1} needs you: ${cards[firstOpen].title}.` : "");
    else if (t && (t.status === "done" || t.status === "failed" || t.status === "cancelled")) say = t.report || "";
    else if (firstOpen >= 0) say = `Step ${firstOpen + 1} of ${steps.length}: ${cards[firstOpen].title}.`;
    const canApprove = waitApproval && !!pendingPlan && !pendingPlan.confirmation_phrase;
    const sig = JSON.stringify([cards, chip, say, done, asks, waitApproval, waitYou, firstOpen, !!pendingPlan, pendingPlan && pendingPlan.id, !!(pendingPlan && pendingPlan.confirmation_phrase)]);
    if (sig === taskSig) return;
    taskSig = sig;

    const list = $("pl-tcards"); list.replaceChildren();
    cards.forEach((c, i) => {
      const li = el("li", `pl-tc s-${c.c} ${phClass(c.ph)}`);
      li.append(el("span", "nodeT", c.c === "d" ? "✓" : c.c === "f" ? "×" : String(i + 1)));
      const card = el("div", "pl-tcard");
      card.append(el("span", "pl-eb", c.eb), el("span", "t", c.title), el("span", "d", c.desc));
      const meta = el("span", "meta"); meta.append(el("span", `pl-lv L${c.lv}`, "L" + c.lv), el("span", "pl-tag", c.tag));
      card.append(meta); li.append(card); list.append(li);
    });
    const tc = $("pl-tchip"); tc.className = "pl-chip " + chip[0]; tc.textContent = chip[1];
    const ts = $("pl-tstats"); ts.replaceChildren();
    const b1 = el("span"); b1.append(el("b", "", `${done} / ${steps.length} DONE`));
    const b2 = el("span", "lk"); b2.append(el("b", "", `${asks} STILL ASK FIRST`));
    ts.append(b1, b2);
    const sayBox = $("pl-tsay"); sayBox.replaceChildren();
    if (say) sayBox.append(el("b", "", "JARVIS"), say);

    const acts = $("pl-tacts"), hint = $("pl-thint"); acts.replaceChildren(); hint.replaceChildren();
    const btn = (cls, label, fn) => { const b = el("button", "pl-btn " + cls, label); b.type = "button"; b.addEventListener("click", () => { if (!b.disabled) { b.disabled = true; Promise.resolve(fn()).finally(() => { b.disabled = false; }); } }); acts.append(b); return b; };
    if (waitApproval) {
      if (pendingPlan) btn("bad", "DENY", () => call("/api/cancel", { plan_id: pendingPlan.id }));
      if (canApprove) btn("go", `APPROVE STEP ${firstOpen + 1}`, () => call("/api/approve", { plan_id: pendingPlan.id }));
      if (!pendingPlan) hint.append("Waiting for the approval card to arrive.");
      else if (pendingPlan.confirmation_phrase) hint.append("This one needs a typed confirmation. Use the Authorization card on the console.");
    }
    if (waitYou) btn("go", "GO ON", () => call("/api/chat", { message: "go on" }));
    btn("", "BACK TO CONSOLE", () => { backToConsole(); return Promise.resolve(); });
  }

  // ---------- wiring ----------
  const sugg = $("pl-sugg");
  SUGGEST.forEach((s) => { const b = el("button", "", s); b.type = "button"; b.addEventListener("click", () => send(s)); sugg.append(b); });
  $("pl-form").addEventListener("submit", (e) => { e.preventDefault(); send($("pl-msg").value); });
  $("pl-talk").addEventListener("click", talk);
  $("pl-carry").addEventListener("click", (e) => act(e.currentTarget, "/api/planning/resume"));
  $("pl-cancel").addEventListener("click", (e) => act(e.currentTarget, "/api/planning/cancel"));
  $("pl-confirm").addEventListener("click", (e) => act(e.currentTarget, "/api/planning/confirm"));
  $("pl-back-map").addEventListener("click", backToConsole);
  document.addEventListener("keydown", (e) => {
    if (!open || !ready || view !== "map" || e.code !== "Space" || e.repeat || !cur) return;
    if (!["thinking", "paused", "ready"].includes(cur.status)) return;
    if (/^(INPUT|BUTTON|TEXTAREA|SELECT)$/.test(document.activeElement && document.activeElement.tagName)) return;
    e.preventDefault(); talk();
  });
  let resizeT = 0;
  new ResizeObserver(() => { clearTimeout(resizeT); resizeT = setTimeout(() => { if (open) layout(); }, 80); }).observe($("pl-world"));


  window.jarvisPlanning = { update, config: cfg };
})();
