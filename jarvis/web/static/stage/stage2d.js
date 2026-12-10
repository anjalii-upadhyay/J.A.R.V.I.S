// Drawn scenes for the lesson stage (D167): a 2D explainer the model draws as SVG, for lessons that say view: '2d'.
// Like the 3D stage it is fixed and generic: the lesson writes the pictures (a house, a router, a server...) as SVG
// markup, in the style of the learner's level, and this file only moves them: paths, packets travelling along them,
// zoom, fades, speech bubbles, labels and highlights. Beginner looks like a hand-drawn storybook, intermediate like a
// clean labelled diagram, pro like a dark technical topology; the level is known here (S.level) and a level change
// rebuilds the scene where it stands. The approved look is the "One lesson, three levels" preview.
const NS = "http://www.w3.org/2000/svg";
const W = 1200, H = 660;
const FONTS = { b: "'Segoe Print','Comic Sans MS','Patrick Hand',cursive", i: "'Segoe UI',Inter,system-ui,sans-serif", p: "Consolas,'Cascadia Mono','JetBrains Mono',monospace" };
const GROUND = { b: "#dcefe9", i: "#f3f7fb", p: "#081017" };
const INK = { b: "#3b3b3b", i: "#16324a", p: "#9fe8ff" };
const DEFS = `<defs>
<filter id="rough" filterUnits="userSpaceOnUse" x="-600" y="-600" width="2400" height="1900"><feTurbulence baseFrequency=".03" numOctaves="2" seed="3"/><feDisplacementMap in="SourceGraphic" scale="3"/></filter>
<linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#cde6f2"/><stop offset="1" stop-color="#e9f4ee"/></linearGradient>
<pattern id="dots" width="24" height="24" patternUnits="userSpaceOnUse"><circle cx="2" cy="2" r="1.2" fill="#cfdbe6"/></pattern>
<pattern id="grid" width="40" height="40" patternUnits="userSpaceOnUse"><path d="M40,0 H0 V40" fill="none" stroke="#12212c"/></pattern>
${[["arrow", "#444"], ["arrow-blue", "#3f74c9"], ["arrow-green", "#4f9a55"], ["arrow-red", "#d9473c"], ["arrow-cy", "#5fd4f4"], ["arrow-am", "#ffb547"]]
  .map(([id, c]) => `<marker id="${id}" viewBox="0 0 10 10" refX="6" refY="5" markerWidth="5" markerHeight="5" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="${c}"/></marker>`).join("")}
</defs>`;
const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
const lin = (x) => x;
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);

export function create(vid, ctx) {
  const svg = document.createElementNS(NS, "svg");
  svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
  svg.setAttribute("preserveAspectRatio", "xMidYMid meet");
  svg.style.cssText = "position:absolute;inset:0;width:100%;height:100%;display:none";
  vid.prepend(svg);
  let level = "b", view = [0, 0, W], aim = [0, 0, W], layer = null, guides = null, flows = [], temps = [], clock = 0, chartDots = [];

  const mk = (tag, parent) => { const e = document.createElementNS(NS, tag); (parent || layer).append(e); return e; };
  const apply = (el) => {
    const s = el._s;
    el.setAttribute("transform", `translate(${s.x.toFixed(1)} ${s.y.toFixed(1)}) rotate(${s.r.toFixed(1)}) scale(${s.s.toFixed(3)})`);
    el.setAttribute("opacity", clamp(s.o).toFixed(3));
    el.style.display = s.o < 0.01 ? "none" : "";
  };
  const setVB = () => svg.setAttribute("viewBox", `${view[0].toFixed(1)} ${view[1].toFixed(1)} ${view[2].toFixed(1)} ${(view[2] * H / W).toFixed(1)}`);
  const keep = (el) => { if (!ctx.building()) temps.push(el); return el; };
  // bubbles, labels and cards are nudged inside the box the camera is going to, so the model's guesses never cut them off
  const fit = (g) => {
    let b; try { b = g.getBBox(); } catch { return g; }
    const [vx, vy, vw] = aim, vh = vw * H / W, m = vw * 0.02, s = g._s;
    const l = s.x + b.x, r = l + b.width, t = s.y + b.y, d = t + b.height;
    if (b.width < vw - 2 * m) s.x += Math.max(0, vx + m - l) - Math.max(0, r - (vx + vw - m));
    if (b.height < vh - 2 * m) s.y += Math.max(0, vy + m - t) - Math.max(0, d - (vy + vh - m));
    apply(g); return g;
  };

  function packetMarkup(kind, n, of, text) {
    const t = S.pick(text);
    if (level === "b") {
      const [paper, line, dot] = kind === "res" ? ["#e6f6dc", "#3d6a33", "#5d9e4f"] : kind === "bad" ? ["#fde2de", "#8c2f25", "#d9473c"] : ["#fffaf0", "#6b5236", "#e2885b"];
      return `<g filter="url(#rough)"><rect x="-15" y="-10" width="30" height="20" rx="2" fill="${paper}" stroke="${line}" stroke-width="2"/><path d="M-15,-10 L0,2 L15,-10" fill="none" stroke="${line}" stroke-width="2"/></g>`
        + (n !== "" ? `<circle cx="12" cy="-11" r="8" fill="${dot}"/><text x="12" y="-7" text-anchor="middle" font-size="12" fill="#fff">${esc(n)}</text>` : "")
        + (t ? `<text y="26" text-anchor="middle" font-size="13" fill="#3b3b3b">${esc(t)}</text>` : "");
    }
    if (level === "i") {
      const c = kind === "res" ? "#1f9d6b" : kind === "bad" ? "#d9473c" : "#2f6fe4", label = t || (n !== "" ? `${n}${of ? "/" + of : ""}` : "");
      const w = Math.max(38, label.length * 8 + 14);
      return `<rect x="${-w / 2}" y="-11" width="${w}" height="22" rx="5" fill="${c}"/><text y="4.5" text-anchor="middle" font-size="12" font-weight="600" fill="#fff">${esc(label)}</text>`;
    }
    const c = kind === "res" ? ["#ffb547", "#ffd28a"] : kind === "bad" ? ["#ff4d5e", "#ff9aa4"] : ["#5fd4f4", "#9fe8ff"];
    const [a, b] = String(t || (n !== "" ? `pkt ${n}` : "pkt")).split("|");
    return `<rect x="-24" y="${b ? -13 : -9}" width="48" height="${b ? 26 : 18}" rx="3" fill="#06121a" stroke="${c[0]}" stroke-width="1.3"/>`
      + `<text text-anchor="middle" font-size="9.5" fill="${c[1]}"><tspan x="0" y="${b ? -2 : 3.5}">${esc(a)}</tspan>${b ? `<tspan x="0" y="9">${esc(b)}</tspan>` : ""}</text>`;
  }

  const S = {
    W, H,
    get level() { return level; },
    C: { ink: INK, ground: GROUND, cy: "#5fd4f4", am: "#ffb547", red: "#d9473c", grn: "#4f9a55", blue: "#3f74c9" },
    // {b, i, p} -> the value for the learner's level (anything else is returned as it is)
    pick(v) { return v && typeof v === "object" && !Array.isArray(v) && ("b" in v || "i" in v || "p" in v) ? (v[level] ?? v.i ?? v.b) : v; },
    // a drawing: SVG markup (or {b, i, p} markup) placed at [x, y]; the returned group can be moved, faded, turned
    art(markup, at = [0, 0], { o = 1, s = 1, r = 0 } = {}) {
      const g = mk("g"); g.innerHTML = String(S.pick(markup) ?? "");
      g._s = { x: at[0], y: at[1], s, r, o }; apply(g); return g;
    },
    // an invisible guide path packets travel along (draw the road itself in art with the same d)
    path(d) { const p = mk("path", guides); p.setAttribute("d", String(S.pick(d))); p.setAttribute("fill", "none"); return p; },
    at(p, u) { const q = p.getPointAtLength(clamp(u) * p.getTotalLength()); return [q.x, q.y]; },
    // how far along a path (0..1) the point nearest [x, y] is
    frac(p, [x, y]) {
      const L = p.getTotalLength(); let best = 0, bd = Infinity;
      for (let i = 0; i <= 240; i++) { const q = p.getPointAtLength(L * i / 240), d = (q.x - x) ** 2 + (q.y - y) ** 2; if (d < bd) { bd = d; best = i / 240; } }
      return best;
    },
    // a packet drawn for the level: an envelope (beginner), a numbered chip (intermediate), a header chip (pro).
    // kind 'req' | 'res' | 'bad'; text is optional ({b,i,p} works), and for pro "line1|line2" makes two lines.
    packet({ n = "", of = "", kind = "req", text = "" } = {}, at = [0, 0], opts = {}) { return S.art(packetMarkup(kind, n, of, text), at, opts); },
    place(el, [x, y], r) { el._s.x = x; el._s.y = y; if (r !== undefined) el._s.r = r; apply(el); },
    along(el, p, dur = 2, delay = 0, { from, to = 1 } = {}) {
      let f; ctx.tween(dur, (e) => { f ??= from ?? (el._s.path === p ? el._s.u : 0); const u = f + (to - f) * e, [x, y] = S.at(p, u); Object.assign(el._s, { x, y, u, path: p }); apply(el); }, delay, lin);
    },
    move(el, [x, y], dur = 1, delay = 0) { let A; ctx.tween(dur, (e) => { A ??= [el._s.x, el._s.y]; el._s.x = A[0] + (x - A[0]) * e; el._s.y = A[1] + (y - A[1]) * e; el._s.path = null; apply(el); }, delay); },
    fade(el, to, dur = 0.6, delay = 0) { let A; ctx.tween(dur, (e) => { A ??= el._s.o; el._s.o = A + (to - A) * e; apply(el); }, delay); },
    grow(el, to, dur = 0.8, delay = 0) { let A; ctx.tween(dur, (e) => { A ??= el._s.s; el._s.s = A + (to - A) * e; apply(el); }, delay); },
    turn(el, deg, dur = 0.8, delay = 0) { let A; ctx.tween(dur, (e) => { A ??= el._s.r; el._s.r = A + (deg - A) * e; apply(el); }, delay); },
    // the camera: show the box starting at [x, y], w wide (the height follows the 1200 x 660 frame)
    zoom([x, y, w], dur = 1.6, delay = 0) { const B = [x, y, w]; aim = B; let A; ctx.tween(dur, (e) => { A ??= [...view]; view = A.map((a, i) => a + (B[i] - a) * e); setVB(); }, delay); },
    tween: (...a) => ctx.tween(...a),
    // a tag pinned at [x, y] (gone at the next beat unless made in build)
    label(text, [x, y], { kind = "", cls = "" } = {}) {
      const t = String(S.pick(text) ?? ""), k = String(S.pick(kind) ?? ""), col = { amber: "#e08a1e", red: "#d9473c", green: "#3f8f4a" }[cls] || (level === "p" ? "#5fd4f4" : "#3f74c9");
      const w = Math.max(t.length, k.length * 0.8) * (level === "b" ? 9.5 : 8) + 22, h = k ? 40 : 26;
      const g = S.art(level === "p"
        ? `<rect x="${-w / 2}" y="${-h}" width="${w}" height="${h}" rx="3" fill="#0b1720" stroke="${col}"/>${k ? `<text y="${-h + 13}" text-anchor="middle" font-size="9" fill="${col}">${esc(k)}</text>` : ""}<text y="-8" text-anchor="middle" font-size="12" fill="#cfe3ee">${esc(t)}</text>`
        : `<rect x="${-w / 2}" y="${-h}" width="${w}" height="${h}" rx="6" fill="#fff" stroke="${col}" stroke-width="2"${level === "b" ? ' filter="url(#rough)"' : ""}/>${k ? `<text y="${-h + 14}" text-anchor="middle" font-size="10" font-weight="600" fill="${col}">${esc(k)}</text>` : ""}<text y="-8" text-anchor="middle" font-size="${level === "b" ? 15 : 13}" fill="${INK[level]}">${esc(t)}</text>`, [x, y]);
      return keep(fit(g));
    },
    // a speech bubble (a thought or a line said by something in the scene); \n breaks lines
    say(text, [x, y], { w = 0 } = {}) {
      const lines = String(S.pick(text) ?? "").split("\n"), fs = level === "b" ? 17 : 13, lh = fs * 1.3;
      const bw = w || Math.max(...lines.map((l) => l.length)) * fs * 0.52 + 26, bh = lines.length * lh + 16;
      const body = level === "p" ? `<rect x="${-bw / 2}" y="${-bh - 12}" width="${bw}" height="${bh}" rx="3" fill="#0b1720" stroke="#ffb547"/>`
        : `<path d="M${-bw / 2 + 10},${-bh - 12} h${bw - 20} a10,10 0 0 1 10,10 v${bh - 20} a10,10 0 0 1 -10,10 h${-(bw / 2 - 22)} l-12,12 l1,-12 h${-(bw / 2 - 11)} a10,10 0 0 1 -10,-10 v${-(bh - 20)} a10,10 0 0 1 10,-10z" fill="#fff" stroke="${level === "b" ? "#55606b" : "#3f74c9"}" stroke-width="2"${level === "b" ? ' filter="url(#rough)"' : ""}/>`;
      const txt = lines.map((l, i) => `<text y="${-bh - 12 + 8 + lh * (i + 0.8)}" text-anchor="middle" font-size="${fs}" fill="${level === "p" ? "#ffd28a" : INK[level]}">${esc(l)}</text>`).join("");
      const g = fit(S.art(body + txt, [x, y], { o: 0 })); S.fade(g, 1, 0.35); return keep(g);
    },
    // a dashed pulsing frame around something already drawn (gone at the next beat)
    highlight(el, { c = level === "p" ? "#ffb547" : "#e08a1e", pad = 8 } = {}) {
      const b = el.getBBox(), r = mk("rect", el);
      Object.entries({ x: b.x - pad, y: b.y - pad, width: b.width + pad * 2, height: b.height + pad * 2, rx: 10, fill: "none", stroke: c, "stroke-width": 3, "stroke-dasharray": "9 6", class: "hl" }).forEach(([k, v]) => r.setAttribute(k, v));
      return keep(r);
    },
    // one packet flying from [x, y] to [x, y] and vanishing
    spark(a, b, { kind = "req", dur = 1, delay = 0 } = {}) {
      if (ctx.instant()) return;
      const g = keep(S.packet({ kind }, a, { o: 0 }));
      ctx.tween(dur, (e) => { g._s.x = a[0] + (b[0] - a[0]) * e; g._s.y = a[1] + (b[1] - a[1]) * e; g._s.o = e < 1 ? 1 : 0; apply(g); }, delay, lin);
    },
    // a text card: a title and short lines, styled for the level (for points that need no picture)
    card(title, lines = [], at = [600, 330], { w = 520, icon = "" } = {}) {
      const ls = [].concat(S.pick(lines) || []).map((l) => String(S.pick(l))), fs = level === "b" ? 22 : 18, lh = fs * 1.5, h = 76 + ls.length * lh;
      const box = level === "p" ? `<rect x="${-w / 2}" y="${-h / 2}" width="${w}" height="${h}" rx="4" fill="#0b1720" stroke="#2f6d86" stroke-width="1.5"/>`
        : `<rect x="${-w / 2}" y="${-h / 2}" width="${w}" height="${h}" rx="16" fill="#fff" stroke="${level === "b" ? "#6b5236" : "#c4d4e3"}" stroke-width="${level === "b" ? 3 : 2}"${level === "b" ? ' filter="url(#rough)"' : ""}/>`;
      const head = `${S.pick(icon) ? `<g transform="translate(${-w / 2 + 40} ${-h / 2 + 38})">${S.pick(icon)}</g>` : ""}<text x="${-w / 2 + (S.pick(icon) ? 72 : 28)}" y="${-h / 2 + 46}" font-size="${fs + 6}" font-weight="600" fill="${level === "p" ? "#7fe0ff" : INK[level]}">${esc(S.pick(title))}</text>`;
      const body = ls.map((l, i) => `<circle cx="${-w / 2 + 34}" cy="${-h / 2 + 76 + i * lh + 4}" r="5" fill="${level === "p" ? "#ffb547" : ["#e2885b", "#3f74c9", "#4f9a55", "#c9694f", "#8a5cc2"][i % 5]}"/><text x="${-w / 2 + 50}" y="${-h / 2 + 76 + i * lh + 10}" font-size="${fs}" fill="${level === "p" ? "#cfe3ee" : INK[level]}">${esc(l)}</text>`).join("");
      return fit(S.art(box + head + body, at));
    },
    // a flowchart: nodes {id, text, at:[x,y], icon?, color?} and edges [from, to, label?]; returns {nodes, edges, dots}.
    // Every edge gets a guide path, so dots or packets can run along it: chart.dots.on = true makes them flow.
    chart(nodes, edges = [], { dots = true, kind = "req" } = {}) {
      const byId = {}, out = { nodes: {}, edges: [], dots: null };
      const pal = ["#3f74c9", "#e2885b", "#4f9a55", "#8a5cc2", "#c9694f", "#2a9d8f"];
      nodes.forEach((n, i) => {
        const t = String(S.pick(n.text) ?? n.id), w = Math.max(120, t.length * (level === "b" ? 11 : 9) + (n.icon ? 64 : 34)), h = 56, c = n.color || pal[i % pal.length];
        const box = level === "p" ? `<rect x="${-w / 2}" y="${-h / 2}" width="${w}" height="${h}" rx="4" fill="#0e1a24" stroke="#2f6d86" stroke-width="1.5"/>`
          : `<rect x="${-w / 2}" y="${-h / 2}" width="${w}" height="${h}" rx="14" fill="${level === "b" ? "#fffaf0" : "#fff"}" stroke="${c}" stroke-width="3"${level === "b" ? ' filter="url(#rough)"' : ""}/>`;
        const ic = S.pick(n.icon) ? `<g transform="translate(${-w / 2 + 30} 0)">${S.pick(n.icon)}</g>` : "";
        const g = S.art(box + ic + `<text x="${n.icon ? 14 : 0}" y="6" text-anchor="middle" font-size="${level === "b" ? 18 : 15}" fill="${level === "p" ? "#7fe0ff" : INK[level]}">${esc(t)}</text>`, n.at);
        byId[n.id] = { n, w, h }; out.nodes[n.id] = g;
      });
      edges.forEach(([a, b, label]) => {
        const A = byId[a], B = byId[b]; if (!A || !B) return;
        const [ax, ay] = A.n.at, [bx, by] = B.n.at, horiz = Math.abs(bx - ax) >= Math.abs(by - ay);
        const s = horiz ? [ax + Math.sign(bx - ax) * A.w / 2, ay] : [ax, ay + Math.sign(by - ay) * A.h / 2];
        const e = horiz ? [bx - Math.sign(bx - ax) * (B.w / 2 + 6), by] : [bx, by - Math.sign(by - ay) * (B.h / 2 + 6)];
        const d = horiz ? `M${s[0]},${s[1]} C${(s[0] + e[0]) / 2},${s[1]} ${(s[0] + e[0]) / 2},${e[1]} ${e[0]},${e[1]}` : `M${s[0]},${s[1]} C${s[0]},${(s[1] + e[1]) / 2} ${e[0]},${(s[1] + e[1]) / 2} ${e[0]},${e[1]}`;
        const col = level === "p" ? "#2f6d86" : level === "b" ? "#6b5236" : "#8aa3bb";
        const line = S.art(`<path d="${d}" fill="none" stroke="${col}" stroke-width="${level === "p" ? 1.5 : 3}" marker-end="url(#${level === "p" ? "arrow-cy" : "arrow"})"${level === "b" ? ' filter="url(#rough)"' : ""}/>${label ? `<text x="${(s[0] + e[0]) / 2}" y="${(s[1] + e[1]) / 2 - 10}" text-anchor="middle" font-size="13" fill="${level === "p" ? "#6f8fa3" : INK[level]}">${esc(S.pick(label))}</text>` : ""}`);
        out.nodes[nodes[0].id].before(line);   // lines go under this chart's boxes, above the scene behind it
        out.edges.push({ from: a, to: b, line, path: S.path(d) });
      });
      if (dots && out.edges.length) {
        const items = out.edges.map((e) => ({ e, g: S.art(level === "p" ? '<circle r="4" fill="#5fd4f4"/>' : `<circle r="6" fill="${kind === "res" ? "#4f9a55" : "#e2885b"}" stroke="#fff" stroke-width="2"/>`, [0, 0], { o: 0 }) }));
        out.dots = { on: false, speed: 0.35, items };
        chartDots.push(out.dots);
      }
      return out;
    },
    // steady traffic along a path: set .on = true / false
    flow(p, { count = 4, speed = 0.12, kind = "req", reverse = false } = {}) {
      const f = { p, speed, reverse, on: false, u: 0, items: [...Array(count)].map(() => S.packet({ kind }, [0, 0], { o: 0 })) };
      flows.push(f); return f;
    },
  };

  return {
    S,
    show(on) { svg.style.display = on ? "" : "none"; document.body.classList.toggle("sketch", on); },
    setLevel(l) { if (l === "b" || l === "i" || l === "p") level = l; },
    get level() { return level; },
    reset(start) {
      svg.innerHTML = DEFS;
      svg.style.background = GROUND[level];
      svg.style.fontFamily = FONTS[level];
      layer = mk("g", svg); guides = mk("g", svg); guides.setAttribute("visibility", "hidden");
      flows = []; temps = []; chartDots = [];
      view = Array.isArray(start) && start.length >= 3 ? start.slice(0, 3).map(Number) : [0, 0, W]; aim = [...view]; setVB();
    },
    clearTemp() { temps.forEach((e) => e.remove()); temps = []; },
    frame(live, now) {
      for (const f of flows) {
        f.u += live * f.speed;
        f.items.forEach((g, i) => { g._s.o = f.on ? 1 : 0; if (f.on) { let u = (f.u + i / f.items.length) % 1; if (f.reverse) u = 1 - u; [g._s.x, g._s.y] = S.at(f.p, u); } apply(g); });
      }
      svg.querySelectorAll(".hl").forEach((r) => r.setAttribute("stroke-dashoffset", String((-now / 40) % 30)));
      for (const c of chartDots) {
        c.u = (c.u || 0) + live * c.speed;
        c.items.forEach(({ e, g }, i) => { g._s.o = c.on ? 1 : 0; if (c.on) [g._s.x, g._s.y] = S.at(e.path, (c.u + i * 0.37) % 1); apply(g); });
      }
      clock += live;   // lines drawn with class="march" (an arrow, a cable in use) have their dashes moving
      svg.querySelectorAll(".march").forEach((m) => m.setAttribute("stroke-dashoffset", String((-clock * 40).toFixed(1))));
    },
  };
}
