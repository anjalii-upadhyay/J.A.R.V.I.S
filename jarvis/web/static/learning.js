"use strict";
// Teaching mode (D160), from the approved "Jarvis Learning Mode 3D" preview. While state.teaching is set, a full-screen
// layer (#learning) covers the console. The lesson's 3D scene runs in a sandboxed frame (/stage/stage.html, scripts
// only, no access to this page) because its code is written by the language model; this file hands it the code, drives
// it (play, pause, ±10 s, the bench) and draws everything around it: subtitles without a box, the controls that only
// show while paused, the terms and parked questions, the course, the check-in and the quick check.
// The voice reads each beat: this file posts /api/teach/say as a beat starts. Words from the model or the owner are only
// ever set as text, never as HTML. app.js calls jarvisLearning.update(state) on every state change.

(() => {
  const root = document.getElementById("learning");
  if (!root) return;
  const $ = (id) => document.getElementById(id);
  const frame = $("ln-frame");
  const WPS = 0.31;
  const PLAY = '<svg viewBox="0 0 24 24"><path d="M7 4l13 8-13 8z"/></svg>';
  const PAUSE = '<svg viewBox="0 0 24 24"><path d="M6 4h4v16H6zM14 4h4v16h-4z"/></svg>';
  let open = false, t = null, stageReady = false, loadedKey = "", loading = false, lesson = null;
  let playing = false, T = 0, beat = -1, lastCmd = null, lastCap = null, capAt = 0, capWords = 0, capOwn = false;
  let quiz = { i: 0, score: 0, answered: false, missed: [] };

  const el = (tag, cls, txt) => { const n = document.createElement(tag); if (cls) n.className = cls; if (txt !== undefined) n.textContent = txt; return n; };
  const send = (msg) => { if (stageReady && frame.contentWindow) frame.contentWindow.postMessage(msg, "*"); };
  const api = (name, payload) => post(`/api/teach/${name}`, payload || {});   // post(): app.js
  const fmt = (s) => Math.floor(s / 60) + ":" + String(Math.floor(s % 60)).padStart(2, "0");

  // ---------- entering and leaving ----------
  function enter() {
    open = true;
    root.classList.add("on"); root.removeAttribute("inert"); root.setAttribute("aria-hidden", "false");
    document.body.classList.add("learning-on");
    if (!frame.getAttribute("src")) frame.setAttribute("src", "/stage/stage.html");
  }
  function leave() {
    open = false; loadedKey = ""; lesson = null; playing = false; beat = -1;
    root.classList.remove("on"); root.setAttribute("inert", ""); root.setAttribute("aria-hidden", "true");
    document.body.classList.remove("learning-on");
    $("ln-quiz").classList.remove("on");
    send({ type: "pause" });
  }

  function update(state) {
    const next = (state && state.teaching) || null;
    if (!next) { t = null; if (open) leave(); return; }
    t = next;
    if (!open) enter();
    const L = t.lessons[t.cur] || {};
    $("ln-eyebrow").textContent = `LEARNING · ${t.title.toUpperCase()} · LESSON ${t.cur + 1} OF ${t.lessons.length}`;
    $("ln-name").textContent = L.title || (lesson && lesson.title) || "";  // the lesson now, not the scene still loaded
    $("ln-seg").querySelectorAll("button").forEach((b) => b.setAttribute("aria-checked", String(b.dataset.lv === t.level)));
    const settled = t.status === "settled" || t.status === "done";
    root.dataset.mode = settled ? "settled" : "full";
    send({ type: "settled", on: settled });
    $("ln-check").classList.toggle("on", t.status === "settled");
    send({ type: "speaking", busy: !!t.speaking });
    waitScreen();
    maybeLoad();
    command();
    caption();
    course();
    parked();
    paint();
  }

  function waitScreen() {
    const writing = t.status === "writing" || (t.lesson && !t.lesson.ready) || t.status === "failed";
    $("ln-wait").hidden = !writing && !loading;
    $("ln-fail").hidden = t.status !== "failed";
    $("ln-wait").querySelector(".ring").hidden = t.status === "failed";
    const L = t.lessons[t.cur] || {};
    $("ln-wait-text").textContent = t.status === "failed" ? "That lesson didn't come together." : `Writing lesson ${t.cur + 1}: ${L.title || ""}`;
  }

  // ---------- the lesson's code goes to the stage ----------
  async function maybeLoad() {
    const ls = t.lesson;
    if (!ls || !ls.ready || !stageReady || loading) return;
    const key = `${t.id}:${ls.n}:${ls.rev}`;
    if (key === loadedKey) return;
    loading = true; loadedKey = key;
    try {
      const { code } = await request(`/api/teach/lesson/${ls.n}`);   // request(): app.js, with the session token
      lesson = null; beat = -1; T = 0;
      send({ type: "load", code, t: 0, autoplay: t.status === "playing", settled: t.status === "settled", level: t.level });
      playing = t.status === "playing";
    } catch (error) {
      loadedKey = "";
    } finally {
      loading = false;
      if (t) waitScreen();
    }
  }

  window.addEventListener("message", (e) => {
    if (e.source !== frame.contentWindow) return;
    const m = e.data || {};
    if (m.type === "ready") { stageReady = true; if (t) maybeLoad(); }
    else if (m.type === "loaded") loaded(m);
    else if (m.type === "beat") onBeat(Number(m.i) || 0);
    else if (m.type === "tick") { T = Number(m.t) || 0; playing = !!m.playing; paint(); }
    else if (m.type === "ended") { playing = false; paint(); api("ended"); }
    else if (m.type === "error") { lesson = null; api("error", { message: `${m.where || ""}: ${m.message || ""}`.slice(0, 900) }); }
    else if (m.type === "bench") $("ln-status").textContent = String(m.status || "");
    else if (m.type === "key") key(m.code);
    else if (m.type === "click") { if (t && t.status !== "settled") toggle(); }
  });

  function loaded(m) {
    lesson = {
      title: String(m.title || ""), duration: Number(m.duration) || 1,
      beats: Array.isArray(m.beats) ? m.beats : [], terms: Array.isArray(m.terms) ? m.terms : [],
      bench: Array.isArray(m.bench) ? m.bench : [], quiz: Array.isArray(m.quiz) ? m.quiz : [],
    };
    $("ln-name").textContent = lesson.title || $("ln-name").textContent;
    const g = $("ln-gloss"); g.replaceChildren();
    lesson.terms.forEach(([term, def]) => { const li = el("li"); li.dataset.t = String(term).toLowerCase(); li.append(el("b", "", term), el("span", "", def)); g.append(li); });
    const steps = $("ln-steps"); steps.replaceChildren();
    lesson.beats.forEach((b, i) => { const s = el("button", "", String(i + 1)); s.type = "button"; s.setAttribute("aria-label", `Step ${i + 1}`); s.addEventListener("click", () => goto(b.at)); steps.append(s); });
    const row = $("ln-bench-row"); row.replaceChildren();
    lesson.bench.forEach((b) => {
      const btn = el("button", "ln-cb", b.label); btn.type = "button"; btn.setAttribute("aria-pressed", "false");
      btn.addEventListener("click", () => { const on = btn.getAttribute("aria-pressed") !== "true"; btn.setAttribute("aria-pressed", String(on)); send({ type: "bench", id: b.id, on }); });
      row.append(btn);
    });
    $("ln-bench").hidden = !lesson.bench.length;
    $("ln-status").textContent = "Break something and watch what happens.";
    terms();
    paint();
  }

  // ---------- subtitles and the voice ----------
  const levelText = (b) => (t && b[t.level]) || b.b || "";
  function onBeat(i) {
    if (!lesson || !lesson.beats[i]) return;
    beat = i;
    const text = levelText(lesson.beats[i]);
    subtitle(text, "");
    capOwn = true;
    terms(i);
    api("say", { text });
  }
  function subtitle(text, who) {
    const s = $("ln-sub");
    s.className = "ln-sub" + (who === "YOU" ? " you" : "");
    s.replaceChildren();
    if (who) s.append(el("span", "who", who));
    String(text || "").split(/\s+/).filter(Boolean).forEach((w) => s.append(el("span", "w", w + " ")));
    capAt = performance.now(); capWords = s.querySelectorAll(".w").length;
  }
  function lightWords() {
    let n;
    if (capOwn && lesson && beat >= 0 && lesson.beats[beat]) n = Math.floor((T - lesson.beats[beat].at) / WPS) + 1;
    else n = Math.floor((performance.now() - capAt) / 1000 / WPS) + 1;
    $("ln-sub").querySelectorAll(".w").forEach((w, i) => w.classList.toggle("on", i < n));
  }
  setInterval(() => { if (open) lightWords(); }, 120);
  function caption() {   // what Jarvis says outside the beats: "Yes?", answers, check-ins; and what you asked
    const c = t.caption || {};
    if (lastCap === null) { lastCap = c.seq; return; }   // opened mid-lesson: the old line is not news
    if (c.seq === lastCap) return;
    lastCap = c.seq;
    if (c.who === "beat" || !c.text) return;
    capOwn = false;
    subtitle(c.text, c.who === "you" ? "YOU" : "JARVIS");
    if (c.who === "you") lightWords();
  }

  // ---------- playback: keys, buttons and Jarvis's commands all land here ----------
  function osd(text) { const o = $("ln-osd"); o.textContent = text; o.classList.add("on"); clearTimeout(osd.t); osd.t = setTimeout(() => o.classList.remove("on"), 700); }
  function toggle() {
    if (!lesson || !t || t.status === "settled" || t.status === "writing") return;
    if (playing) { send({ type: "pause" }); playing = false; api("pause"); osd("❚❚"); }
    else { send({ type: "play" }); playing = true; askBox(false); api("play"); osd("▶"); }
    paint();
  }
  function seek(by) {
    if (!lesson) return;
    if (t && t.status === "settled") { root.dataset.mode = "full"; send({ type: "settled", on: false }); }
    send({ type: "seek", dir: by > 0 ? 1 : -1, by: Math.abs(by) });
    send({ type: "play" }); playing = true; askBox(false);
    if (t && t.status !== "playing") api("play");
    osd((by > 0 ? "+" : "−") + Math.abs(by) + "s");
  }
  function goto(at) { send({ type: "goto", t: at }); send({ type: "play" }); playing = true; if (t && t.status !== "playing") api("play"); }
  function command() {
    const c = t.cmd || {};
    if (lastCmd === null) { lastCmd = c.seq; return; }
    if (c.seq === lastCmd) return;
    lastCmd = c.seq;
    if (c.kind === "pause") { send({ type: "pause" }); playing = false; osd("❚❚"); }
    else if (c.kind === "play") { send({ type: "play" }); playing = true; askBox(false); osd("▶"); }
    else if (c.kind === "seek") seek(Number(c.by) || 10);
    else if (c.kind === "restart") { goto(0); osd("⟲"); }
    else if (c.kind === "quiz") openQuiz();
    paint();
  }
  function key(code) {
    if (!open || $("ln-quiz").classList.contains("on")) return;
    if (code === "Space") toggle();
    else if (code === "ArrowRight") seek(10);
    else if (code === "ArrowLeft") seek(-10);
    else if (code === "KeyT") talk();
  }
  document.addEventListener("keydown", (e) => {
    if (!open || e.target.tagName === "INPUT") return;
    if (["Space", "ArrowLeft", "ArrowRight"].includes(e.code)) { e.preventDefault(); key(e.code); }
    else if (e.code === "KeyT" && !e.ctrlKey && !e.metaKey) key("KeyT");
  });
  document.addEventListener("keyup", (e) => { if (open && e.code === "Space" && e.target.tagName !== "INPUT") e.preventDefault(); }, true);

  // ---------- talking over Jarvis ----------
  function askBox(on) { $("ln-ask").classList.toggle("on", on); if (on) $("ln-ask-in").focus(); }
  function talk() {
    if (!t) return;
    send({ type: "pause" }); playing = false;
    api("pause", { talk: true });
    askBox(true);
    paint();
  }
  $("ln-talk").addEventListener("click", talk);
  $("ln-ask").addEventListener("submit", (e) => {
    e.preventDefault();
    const q = $("ln-ask-in").value.trim();
    if (!q) return;
    $("ln-ask-in").value = ""; askBox(false);
    post("/api/chat", { message: q });   // the server sends it to the lesson: a playback move or a question
  });
  $("ln-carry").addEventListener("click", () => { askBox(false); send({ type: "play" }); playing = true; api("play"); });

  // ---------- panels ----------
  function terms(i) {
    if (!lesson) return;
    const lit = new Set();
    lesson.beats.forEach((b, n) => { if (n <= (i ?? beat)) b.term.forEach((x) => lit.add(String(x).toLowerCase())); });
    if (t && (t.status === "settled" || t.status === "done")) lesson.terms.forEach(([x]) => lit.add(String(x).toLowerCase()));
    const fresh = i !== undefined ? new Set((lesson.beats[i] || { term: [] }).term.map((x) => String(x).toLowerCase())) : new Set();
    $("ln-gloss").querySelectorAll("li").forEach((li) => {
      li.classList.toggle("lit", lit.has(li.dataset.t));
      if (fresh.has(li.dataset.t)) { li.classList.add("hot"); setTimeout(() => li.classList.remove("hot"), 2500); }
    });
    $("ln-terms-n").textContent = `${$("ln-gloss").querySelectorAll("li.lit").length} / ${lesson.terms.length}`;
  }
  function course() {
    const sig = JSON.stringify([t.lessons, t.cur, t.modules]);
    if (course.sig === sig) return;
    course.sig = sig;
    const ol = $("ln-course"); ol.replaceChildren();
    t.modules.forEach((m, mi) => {
      const li = el("li"); li.append(el("b", "", `0${mi + 1} ${m}`));
      const ul = el("ul");
      t.lessons.filter((l) => l.module === mi).forEach((l) => {
        const item = el("li", l.n === t.cur ? "cur" : l.status === "done" ? "done" : "");
        item.append(el("span", "", `${l.n + 1}. ${l.title}`));
        const tag = l.n === t.cur ? "NOW" : l.status === "done" ? (l.score ? `${l.score[0]}/${l.score[1]}` : "DONE") : l.status === "ready" ? "READY" : l.status === "writing" ? "WRITING" : "";
        if (tag) item.append(el("em", "", tag));
        ul.append(item);
      });
      li.append(ul); ol.append(li);
    });
    const done = t.lessons.filter((l) => l.status === "done").length;
    $("ln-prog").style.width = `${Math.round((done / Math.max(1, t.lessons.length)) * 100)}%`;
    $("ln-course-n").textContent = `${done} / ${t.lessons.length} DONE`;
  }
  function parked() {
    const sig = JSON.stringify(t.parked);
    if (parked.sig === sig) return;
    parked.sig = sig;
    const ul = $("ln-parked"); ul.replaceChildren();
    t.parked.slice().reverse().forEach((p) => { const li = el("li", "", p.q); li.append(el("small", "", p.answered ? "ANSWERED" : `PARKED FOR MODULE ${p.module}`)); ul.append(li); });
  }
  function paint() {
    if (!t) return;
    const hide = playing || !lesson || t.status === "asking" || t.status === "writing";
    $("ln-tp").classList.toggle("hide", hide);
    $("ln-play").innerHTML = playing ? PAUSE : PLAY;   // fixed strings above, never model text
    $("ln-play").setAttribute("aria-label", playing ? "Pause" : "Play");
    $("ln-orb").className = "ln-orb " + (t.status === "asking" ? "listening" : t.speaking ? "speaking" : "");
    if (lesson) {
      $("ln-time").textContent = `${fmt(Math.min(T, lesson.duration))} / ${fmt(lesson.duration)}`;
      $("ln-bar").style.width = `${Math.min(100, (T / lesson.duration) * 100)}%`;
      $("ln-steps").querySelectorAll("button").forEach((b, i) => { b.classList.toggle("done", i < beat); b.classList.toggle("now", i === beat); });
    }
  }
  $("ln-play").addEventListener("click", toggle);

  // ---------- after the lesson: check-in and the quick check ----------
  $("ln-yes").addEventListener("click", openQuiz);
  $("ln-no").addEventListener("click", () => api("replay"));
  function openQuiz() {
    if (!lesson || !lesson.quiz.length) { api("done", {}); return; }
    quiz = { i: 0, score: 0, answered: false, missed: [] };
    showQ();
    $("ln-quiz").classList.add("on");
  }
  function showQ() {
    const q = lesson.quiz[quiz.i];
    quiz.answered = false;
    $("ln-q").textContent = q.q;
    $("ln-fb").textContent = ""; $("ln-fb").className = "ln-fb";
    $("ln-score").textContent = `${quiz.score} / ${lesson.quiz.length}`;
    $("ln-next").textContent = quiz.i < lesson.quiz.length - 1 ? "Next" : "Next lesson";
    const opts = $("ln-opts"); opts.replaceChildren();
    q.options.forEach((o, i) => {
      const b = el("button", "ln-cb", o); b.type = "button";
      b.addEventListener("click", () => {
        if (quiz.answered) return;
        quiz.answered = true;
        const right = i === q.answer;
        b.classList.add(right ? "right" : "wrong");
        opts.children[q.answer]?.classList.add("right");
        if (right) quiz.score++; else quiz.missed.push(q.q);
        $("ln-score").textContent = `${quiz.score} / ${lesson.quiz.length}`;
        $("ln-fb").textContent = right ? q.right : q.wrong;
        $("ln-fb").className = "ln-fb " + (right ? "ok" : "no");
      });
      opts.append(b);
    });
  }
  $("ln-next").addEventListener("click", () => {
    if (quiz.i < lesson.quiz.length - 1) { quiz.i++; showQ(); return; }
    $("ln-quiz").classList.remove("on");
    api("done", { score: quiz.score, total: lesson.quiz.length, missed: quiz.missed });
  });

  // ---------- header and the rest ----------
  $("ln-seg").addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (!b || !t) return;
    api("level", { level: b.dataset.lv });
    send({ type: "level", level: b.dataset.lv });   // a drawn (2D) lesson redraws itself for the level (D167)
    if (lesson && beat >= 0) { t.level = b.dataset.lv; subtitle(levelText(lesson.beats[beat]), ""); capOwn = true; }
  });
  $("ln-exit").addEventListener("click", () => api("close"));
  $("ln-retry").addEventListener("click", () => api("retry"));
  $("ln-skip").addEventListener("click", () => api("done", {}));

  window.jarvisLearning = { update };
})();
