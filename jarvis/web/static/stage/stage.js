// The lesson stage (D160). This page runs inside a sandboxed iframe (scripts only: no access to the console, its
// token, cookies or the network) because the scene code in it is written by the language model for each lesson.
// It knows nothing about Jarvis: it gets a lesson's code from the console page by postMessage, runs it against the
// small generic stage below (S: props, glow, packets, labels, highlights, camera, timeline), plays it, and reports
// beats, time and errors back. The approved look is the "Jarvis Learning Mode 3D" preview.
import * as THREE from "./vendor/three.module.js";
import { EffectComposer } from "./vendor/postprocessing/EffectComposer.js";
import { RenderPass } from "./vendor/postprocessing/RenderPass.js";
import { UnrealBloomPass } from "./vendor/postprocessing/UnrealBloomPass.js";
import { OutputPass } from "./vendor/postprocessing/OutputPass.js";
import { RoundedBoxGeometry } from "./vendor/geometries/RoundedBoxGeometry.js";
import { create as sketch } from "./stage2d.js";

const $ = (id) => document.getElementById(id);
const tell = (msg) => parent.postMessage(msg, "*");
const WPS = 0.31;         // seconds per spoken word, for a beat's length before the voice is heard
const MAX_HOLD = 9;       // a beat waits at most this long for the voice to finish its sentence
const vid = $("vid");

// ============ the stage: fixed and generic; lessons only call S.* ============
const R = new THREE.WebGLRenderer({ antialias: true, powerPreference: "low-power" });
R.setPixelRatio(Math.min(devicePixelRatio, 1.25));
R.toneMapping = THREE.ACESFilmicToneMapping;
R.toneMappingExposure = 1.15;
vid.prepend(R.domElement);
const scene = new THREE.Scene();
scene.background = new THREE.Color(0x02060b);
scene.fog = new THREE.FogExp2(0x02060b, 0.028);
const camera = new THREE.PerspectiveCamera(42, 16 / 9, 0.05, 200);
const look = new THREE.Vector3();
const comp = new EffectComposer(R);
comp.addPass(new RenderPass(scene, camera));
comp.addPass(new UnrealBloomPass(new THREE.Vector2(256, 256), 0.85, 0.5, 0.55));
comp.addPass(new OutputPass());
scene.add(new THREE.HemisphereLight(0x8fe6ff, 0x08202c, 1.5));
const key = new THREE.DirectionalLight(0xffffff, 2.4); key.position.set(6, 11, 8); scene.add(key);
const rimA = new THREE.PointLight(0x45e0ff, 45, 30); rimA.position.set(-7, 6, -5); scene.add(rimA);
const rimB = new THREE.PointLight(0xffb547, 22, 20); rimB.position.set(8, 3, 4); scene.add(rimB);
const grid = new THREE.GridHelper(80, 80, 0x1b5878, 0x0b2232); grid.material.transparent = true; grid.material.opacity = 0.35; scene.add(grid);
const floor = new THREE.Mesh(new THREE.CircleGeometry(40, 64), new THREE.MeshStandardMaterial({ color: 0x03090f, metalness: 0.9, roughness: 0.4 }));
floor.rotation.x = -Math.PI / 2; floor.position.y = -0.02; scene.add(floor);
{ // floating dust for depth
  const n = 500, p = new Float32Array(n * 3);
  for (let i = 0; i < n; i++) { p[i * 3] = (Math.random() - 0.5) * 36; p[i * 3 + 1] = Math.random() * 12; p[i * 3 + 2] = (Math.random() - 0.5) * 26; }
  const g = new THREE.BufferGeometry(); g.setAttribute("position", new THREE.BufferAttribute(p, 3));
  scene.add(new THREE.Points(g, new THREE.PointsMaterial({ color: 0x45e0ff, size: 0.05, transparent: true, opacity: 0.45, blending: THREE.AdditiveBlending, depthWrite: false })));
}
function size() { const w = vid.clientWidth, h = vid.clientHeight; if (!w || !h) return; R.setSize(w, h, false); comp.setSize(w, h); camera.aspect = w / h; camera.updateProjectionMatrix(); }
let rz = 0;
new ResizeObserver(() => { clearTimeout(rz); rz = setTimeout(size, 140); }).observe(vid);
size();

const C = { cy: 0x45e0ff, am: 0xffb547, red: 0xff4d5e, grn: 0x3dffa8, wh: 0xffffff, dim: 0x0d2433, steel: 0x16364a };
let root = null, cur = null, tweens = [], flows = [], labels = [], highlights = [], instant = false, building = false, T = 0;
const io = (x) => (x < 0.5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2);
const dot = new THREE.SphereGeometry(0.06, 10, 8);
const glowMat = (c, k = 3) => new THREE.MeshBasicMaterial({ color: new THREE.Color(c).multiplyScalar(k * 0.5), toneMapped: false, transparent: true });
const V = (a) => (a.isVector3 ? a.clone() : a.isObject3D ? a.getWorldPosition(new THREE.Vector3()) : new THREE.Vector3(...a));
const place = (m, at, rot) => { m.position.set(...(at || [0, 0, 0])); if (rot) m.rotation.set(...rot); cur.add(m); return m; };
const S = {
  C, THREE,
  group: (at) => place(new THREE.Group(), at),
  into(g, fn) { const p = cur; cur = g; try { fn(); } finally { cur = p; } },
  box: (w, h, d, at, color = C.dim, rot) => place(new THREE.Mesh(new RoundedBoxGeometry(w, h, d, 3, Math.min(w, h, d) * 0.12), new THREE.MeshStandardMaterial({ color, metalness: 0.75, roughness: 0.3, transparent: true })), at, rot),
  ball: (r, at, color = C.dim) => place(new THREE.Mesh(new THREE.SphereGeometry(r, 32, 20), new THREE.MeshStandardMaterial({ color, metalness: 0.6, roughness: 0.35, transparent: true })), at),
  tube: (r, h, at, color = C.dim, rot) => place(new THREE.Mesh(new THREE.CylinderGeometry(r, r, h, 32), new THREE.MeshStandardMaterial({ color, metalness: 0.7, roughness: 0.3, transparent: true })), at, rot),
  light: (w, h, d, at, c = C.cy, k = 3, rot) => place(new THREE.Mesh(new THREE.BoxGeometry(w, h, d), glowMat(c, k)), at, rot),
  orb: (r, at, c = C.cy, k = 3) => place(new THREE.Mesh(new THREE.SphereGeometry(r, 24, 16), glowMat(c, k)), at),
  disc: (r, at, c = C.cy, k = 1, rot) => place(new THREE.Mesh(new THREE.CylinderGeometry(r, r, 0.012, 40), glowMat(c, k)), at, rot),
  ring: (r, at, c = C.cy, k = 2, rot) => place(new THREE.Mesh(new THREE.TorusGeometry(r, 0.012, 8, 80), glowMat(c, k)), at, rot),
  wire(pts, c = C.cy, k = 0.45, r = 0.035) {
    const curve = new THREE.CatmullRomCurve3(pts.map((p) => new THREE.Vector3(...p)));
    const mesh = place(new THREE.Mesh(new THREE.TubeGeometry(curve, 64, r, 8), glowMat(c, k)));
    return { curve, mesh };
  },
  // packets with light trails travelling along a wire; set .on to start or stop them
  flow(w, { color = C.cy, count = 6, speed = 0.3, reverse = false, size = 0.7 } = {}) {
    const mats = [0, 1, 2, 3, 4, 5].map((j) => glowMat(color, 6 * (1 - j * 0.16))), heads = [];
    for (let i = 0; i < count; i++) {
      const tr = [];
      for (let j = 0; j < 6; j++) { const p = place(new THREE.Mesh(dot, mats[j])); p.scale.setScalar(size * (1.4 - j * 0.17)); p.visible = false; tr.push(p); }
      heads.push(tr);
    }
    const f = { curve: w.curve || w, heads, speed, reverse, on: false, u: 0 };
    flows.push(f);
    return f;
  },
  // a flat screen the lesson draws on with the 2D canvas API (a browser window, a chart, a terminal)
  screen(w, h, at, rot, draw) {
    const cv = document.createElement("canvas"); cv.width = 512; cv.height = Math.max(16, Math.round(512 * h / w));
    const tex = new THREE.CanvasTexture(cv); tex.colorSpace = THREE.SRGBColorSpace;
    const m = place(new THREE.Mesh(new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ map: tex, toneMapped: false, transparent: true })), at, rot);
    m.material.color.setScalar(1.25);
    const api = { mesh: m, draw(fn) { const g = cv.getContext("2d"); g.clearRect(0, 0, cv.width, cv.height); fn(g, cv.width, cv.height); tex.needsUpdate = true; } };
    if (draw) api.draw(draw);
    return api;
  },
  // a glowing frame around one or more parts, drawn in their own space so it moves with them
  highlight(parts, { c = C.am, pad = 0.05 } = {}) {
    parts = [].concat(parts);
    const bb = new THREE.Box3();
    parts.forEach((m) => { m.geometry.computeBoundingBox(); bb.union(m.geometry.boundingBox.clone().translate(m.position)); });
    const w = bb.max.x - bb.min.x + pad * 2, d = bb.max.z - bb.min.z + pad * 2, g = new THREE.Group(), mat = glowMat(c, 4);
    g.position.set((bb.min.x + bb.max.x) / 2, bb.max.y + 0.015, (bb.min.z + bb.max.z) / 2);
    [[w + 0.02, 0, -d / 2, 0], [w + 0.02, 0, d / 2, 0], [d, -w / 2, 0, 1], [d, w / 2, 0, 1]].forEach(([len, x, z, r]) => {
      const e = new THREE.Mesh(new THREE.BoxGeometry(len, 0.014, 0.014), mat); e.position.set(x, 0, z); e.rotation.y = (r * Math.PI) / 2; g.add(e);
    });
    const pl = new THREE.Mesh(new THREE.PlaneGeometry(w, d), new THREE.MeshBasicMaterial({ color: new THREE.Color(c).multiplyScalar(0.7), transparent: true, opacity: 0.2, blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false }));
    pl.rotation.x = -Math.PI / 2; g.add(pl);
    parts[0].parent.add(g);
    const h = { g, keep: building }; highlights.push(h); return h;
  },
  lamp: (c, i, at, dist = 4) => place(new THREE.PointLight(c, i, dist), at),
  dim(l, to, dur = 1, delay = 0) { let f; S.tween(dur, (e) => { f ??= l.intensity; l.intensity = f + (to - f) * e; }, delay); },
  tween(dur, fn, delay = 0, ease = io) { if (instant) { fn(1); return; } tweens.push({ t0: T + delay, dur: Math.max(dur, 0.001), fn, ease }); },
  cam(p, l, dur = 2.5, delay = 0) {
    const P = new THREE.Vector3(...p), L = new THREE.Vector3(...l); let A, B;
    S.tween(dur, (e) => { if (!A) { A = camera.position.clone(); B = look.clone(); } camera.position.lerpVectors(A, P, e); look.lerpVectors(B, L, e); }, delay);
  },
  move(o, to, dur = 1.2, delay = 0) { const B = new THREE.Vector3(...to); let A; S.tween(dur, (e) => { A ??= o.position.clone(); o.position.lerpVectors(A, B, e); }, delay); },
  turn(o, to, dur = 1.2, delay = 0) { const B = new THREE.Euler(...to); let A; S.tween(dur, (e) => { A ??= o.rotation.clone(); o.rotation.set(A.x + (B.x - A.x) * e, A.y + (B.y - A.y) * e, A.z + (B.z - A.z) * e); }, delay); },
  grow(o, to, dur = 1, delay = 0) { let A; S.tween(dur, (e) => { A ??= o.scale.x; o.scale.setScalar(A + (to - A) * e); }, delay); },
  glow(m, c, k = 3, dur = 0.8, delay = 0) { const to = new THREE.Color(c).multiplyScalar(k * 0.5); let f; S.tween(dur, (e) => { f ??= m.material.color.clone(); m.material.color.lerpColors(f, to, e); }, delay); },
  fade(o, to, dur = 1, delay = 0) {
    const ms = []; o.traverse((x) => x.material && ms.push(x.material)); let f;
    S.tween(dur, (e) => { f ??= ms.map((m) => m.opacity); ms.forEach((m, i) => { m.opacity = f[i] + (to - f[i]) * e; m.visible = m.opacity > 0.01; }); }, delay);
  },
  spark(a, b, c = C.cy, dur = 0.7, delay = 0) {
    if (instant) return;
    const p = cur; cur = root; const m = place(new THREE.Mesh(dot, glowMat(c, 7))); cur = p;
    m.scale.setScalar(1.6); m.visible = false; const A = V(a), B = V(b);
    S.tween(dur, (e) => { m.visible = e < 1; m.position.lerpVectors(A, B, e); }, delay, (x) => x);
  },
  sweep(o, { h = 1, c = C.cy, dur = 1.4, delay = 0 } = {}) {
    if (instant) return;
    let P = V(o); const p = cur; cur = root;
    const m = place(new THREE.Mesh(new THREE.PlaneGeometry(3.2, 2.4), new THREE.MeshBasicMaterial({ color: new THREE.Color(c).multiplyScalar(1.2), transparent: true, opacity: 0, side: THREE.DoubleSide, toneMapped: false, blending: THREE.AdditiveBlending, depthWrite: false })), [P.x, P.y - h / 2, P.z], [-Math.PI / 2, 0, 0]);
    cur = p;
    S.tween(dur, (e) => { if (e < 0.05) { P = V(o); m.position.x = P.x; m.position.z = P.z; } m.position.y = P.y - h / 2 + h * e; m.material.opacity = Math.sin(e * Math.PI) * 0.35; }, delay, (x) => x);
  },
  label(text, target, off = [0, 1, 0], { kind = "", cls = "" } = {}) {
    const d = document.createElement("div"); d.className = "lab " + (/^(amber|red|green)$/.test(cls) ? cls : "");
    if (kind) { const b = document.createElement("b"); b.textContent = String(kind); d.append(b); }
    d.append(document.createTextNode(String(text)));
    $("labels").append(d);
    const l = { d, target, off: new THREE.Vector3(...off), keep: building }; labels.push(l); return l;
  },
};

// drawn 2D scenes (D167): lessons with view: '2d' get these tools instead of the 3D ones
const D = sketch(vid, { tween: (...a) => S.tween(...a), instant: () => instant, building: () => building });
let API = S;

// ============ the lesson and its timeline ============
let L = null, K = null, bi = 0, playing = false, settled = false, speaking = false, hold = 0, failed = false, lastTick = 0;

function fail(where, error) {
  if (failed) return;
  failed = true; playing = false;
  tell({ type: "error", where, message: String((error && (error.stack || error.message)) || error).slice(0, 900) });
}
window.addEventListener("error", (e) => fail("page", e.error || e.message));
window.addEventListener("unhandledrejection", (e) => fail("page", e.reason));

function clear() {
  if (root) {
    root.traverse((o) => { if (o.geometry && o.geometry !== dot) o.geometry.dispose(); if (o.material) o.material.dispose(); });
    scene.remove(root);
  }
  root = new THREE.Group(); scene.add(root); cur = root;
  tweens = []; flows = []; labels = []; highlights = []; $("labels").replaceChildren();
  D.clearTemp();
}
function words(text) { return String(text || "").split(/\s+/).filter(Boolean).length; }
function compile(code) {
  const make = new Function("S", "THREE", `"use strict";\n${code}\n;return (typeof LESSON !== "undefined") ? LESSON : null;`);
  const lesson = make(S, THREE);
  if (!lesson || typeof lesson.build !== "function" || !Array.isArray(lesson.beats) || !lesson.beats.length) throw new Error("The code must define LESSON with build(S) and a beats list.");
  let t = 0;
  for (const b of lesson.beats) {
    if (typeof b.run !== "function") throw new Error("Every beat needs run: (S, k) => {...}.");
    b.at = t; b.dur = Math.max(4, Math.max(words(b.b), words(b.i), words(b.p)) * WPS + 1.8); t += b.dur;
  }
  lesson.duration = t;
  lesson.view = lesson.view === "2d" ? "2d" : "3d";
  return lesson;
}
function runBeat(i) {
  const b = L.beats[i];
  labels = labels.filter((l) => { if (!l.keep) l.d.remove(); return l.keep; });
  highlights = highlights.filter((h) => { if (!h.keep) h.g.removeFromParent(); return h.keep; });
  D.clearTemp();
  try { b.run(API, K); } catch (error) { fail(`beat ${i + 1}`, error); }
  if (!instant) tell({ type: "beat", i });
}
function rebuild(t) {           // the scene at time t: built fresh, earlier beats applied instantly
  clear();
  const flat = L.view === "2d";
  API = flat ? D.S : S; D.show(flat); R.domElement.style.display = flat ? "none" : "";
  if (flat) D.reset(L.start);
  else { camera.position.set(...(Array.isArray(L.start) ? L.start : [0, 9, 22])); look.set(0, 1.5, 0); }
  T = 0; instant = true; building = true;
  try { K = L.build(API) || {}; } catch (error) { building = false; instant = false; fail("build", error); return; }
  building = false; bi = 0;
  while (bi < L.beats.length && L.beats[bi].at < t) runBeat(bi++);
  instant = false; T = t; hold = 0;
}
function beatAt(t) { let i = 0; while (i + 1 < L.beats.length && L.beats[i + 1].at <= t) i++; return i; }
function seek(dir, by) {       // ±10 s lands on the start of a beat, so the voice always says whole sentences
  const now = Math.max(0, bi - 1);
  let i = beatAt(Math.max(0, T + dir * by));
  if (dir > 0 && i <= now) i = now + 1;
  if (dir < 0 && i === now && T - L.beats[now].at < 2) i = now - 1;
  if (i >= L.beats.length) { rebuild(L.duration); ended(); return; }
  rebuild(L.beats[Math.max(0, i)].at);
}
function ended() { playing = false; tell({ type: "ended" }); }

function load(msg) {
  failed = false; playing = false;
  D.setLevel(msg.level);
  try { L = compile(String(msg.code || "")); } catch (error) { L = null; fail("compile", error); return; }
  settle(!!msg.settled);
  rebuild(Number(msg.t) || 0);
  if (failed) return;
  const text = (v) => (typeof v === "string" ? v.slice(0, 400) : "");
  tell({
    type: "loaded", duration: L.duration, view: L.view,
    beats: L.beats.map((b) => ({ at: b.at, dur: b.dur, b: text(b.b), i: text(b.i) || text(b.b), p: text(b.p) || text(b.b), term: [].concat(b.term || []).map(String).slice(0, 4) })),
    bench: Object.entries(L.bench || {}).slice(0, 4).map(([id, v]) => ({ id, label: text(v && v.label) || id })),
    title: text(L.title),
    terms: (Array.isArray(L.terms) ? L.terms : []).slice(0, 8).map((t) => [text(t && t[0]), text(t && t[1])]).filter((t) => t[0]),
    quiz: (Array.isArray(L.quiz) ? L.quiz : []).slice(0, 4).filter((q) => q && Array.isArray(q.options)).map((q) => ({
      q: text(q.q), options: q.options.slice(0, 5).map(text), answer: Math.max(0, Math.min(q.options.length - 1, Number(q.answer) || 0)), right: text(q.right), wrong: text(q.wrong),
    })),
  });
  if (msg.settled) { rebuild(L.duration); }
  playing = !!msg.autoplay;
}
function settle(on) { settled = on; document.body.classList.toggle("settled", on); }
function bench(id, on) {
  const item = L && L.bench && L.bench[id];
  if (!item || typeof item.run !== "function") return;
  let status = "";
  try { status = String(item.run(API, K, !!on) || ""); } catch (error) { fail(`bench ${id}`, error); return; }
  tell({ type: "bench", id, on: !!on, status: status.slice(0, 300) });
}

window.addEventListener("message", (e) => {
  if (e.source !== parent) return;
  const m = e.data || {};
  if (m.type === "load") load(m);
  else if (!L || failed) return;
  else if (m.type === "play") { if (T >= L.duration) rebuild(0); playing = true; }
  else if (m.type === "pause") playing = false;
  else if (m.type === "seek") seek(m.dir > 0 ? 1 : -1, Math.max(1, Number(m.by) || 10));
  else if (m.type === "goto") rebuild(Math.max(0, Math.min(L.duration, Number(m.t) || 0)));
  else if (m.type === "speaking") speaking = !!m.busy;
  else if (m.type === "settled") settle(!!m.on);
  else if (m.type === "bench") bench(String(m.id), m.on);
  else if (m.type === "level") { D.setLevel(m.level); if (L.view === "2d") rebuild(T); }   // the drawing changes with the level
});
// keys and clicks belong to the console: pass them up
addEventListener("keydown", (e) => {
  if (["Space", "ArrowLeft", "ArrowRight", "KeyT", "Escape"].includes(e.code)) { e.preventDefault(); tell({ type: "key", code: e.code }); }
});
vid.addEventListener("click", () => tell({ type: "click" }));

// ============ frame loop (30 fps cap, stops when hidden) ============
const tmp = new THREE.Vector3();
let lt = performance.now();
function frame(now) {
  requestAnimationFrame(frame);
  if (document.hidden || now - lt < 33) return;
  const dt = Math.min(0.1, (now - lt) / 1000); lt = now;
  if (!L || failed) { if (!L || L.view !== "2d") R.render(scene, camera); return; }
  if (playing) {
    const next = bi < L.beats.length ? L.beats[bi].at : L.duration;
    if (T + dt >= next && speaking && hold < MAX_HOLD) { hold += dt; T = Math.max(T, next - 0.001); }   // let Jarvis finish the sentence
    else { T += dt; if (T >= next) hold = 0; }
    while (bi < L.beats.length && L.beats[bi].at <= T) runBeat(bi++);
    if (T >= L.duration) { T = L.duration; ended(); }
  } else if (settled) T += dt;   // the bench keeps moving after the lesson ends
  const live = playing || settled ? dt : 0;
  tweens = tweens.filter((tw) => { if (T < tw.t0) return true; const e = Math.min(1, (T - tw.t0) / tw.dur); try { tw.fn(tw.ease(e)); } catch (error) { fail("animation", error); return false; } return e < 1; });
  for (const f of flows) {
    f.u += live * f.speed;
    f.heads.forEach((tr, i) => {
      const u = (f.u + i / f.heads.length) % 1;
      tr.forEach((p, j) => { p.visible = f.on; if (!f.on) return; let v = u - j * 0.012; if (v < 0) v += 1; f.curve.getPointAt(f.reverse ? 1 - v : v, p.position); });
    });
  }
  highlights.forEach((h, i) => h.g.scale.setScalar(1 + Math.sin(now / 260 + i) * 0.025));
  if (typeof L.tick === "function") { try { L.tick(API, K, T, live); } catch (error) { L.tick = null; fail("tick", error); } }
  if (L.view === "2d") { D.frame(live, now); if (now - lastTick > 200) { lastTick = now; tell({ type: "tick", t: T, playing, beat: bi - 1 }); } return; }
  camera.lookAt(look);
  comp.render();
  const w = vid.clientWidth, h = vid.clientHeight;
  for (const l of labels) {
    const v = V(l.target).add(l.off).project(camera);
    l.d.style.opacity = v.z < 1 && Math.abs(v.x) < 1.1 && Math.abs(v.y) < 1.1 ? 1 : 0;
    l.d.style.transform = `translate(${(v.x * 0.5 + 0.5) * w}px,${(-v.y * 0.5 + 0.5) * h}px) translate(-50%,-100%)`;
  }
  if (now - lastTick > 200) { lastTick = now; tell({ type: "tick", t: T, playing, beat: bi - 1 }); }
}
requestAnimationFrame(frame);
tell({ type: "ready" });
