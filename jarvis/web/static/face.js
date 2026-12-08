"use strict";
// Jarvis's hologram face (D114). One generated portrait per expression lives in /face; this file only chooses which
// one shows and crossfades to it, it never draws or warps a face. app.js calls jarvisFace.update(state) on every
// state change. The brain picks the look for each answer (state.face, a new `seq` per answer); the status decides
// the rest: neutral with blinks while idle or listening, the thinking portrait while thinking (D137), mouth frames
// while speaking, closed eyes while asleep.

(() => {
  const node = document.querySelector("#face");
  if (!node) return;
  const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const FRAMES = ["neutral", "listening", "eyes-closed", "smile", "laugh", "wink", "dry-wit", "flirty-wink",
    "surprised", "sad", "thinking", "talk-a", "talk-o", "talk-e"];
  // "flirty" has no portrait of its own: the dry-wit look with a wink in the middle.
  const LOOK = { flirty: "dry-wit" };
  const MOUTHS = ["talk-a", "talk-o", "talk-e", "listening", "talk-a", "talk-e"];  // "listening" = mouth closed
  const HOLD_MS = 2200;      // how long the look stays before the mouth takes over while talking
  const AFTER_MS = 2400;     // how long it lingers once Jarvis stops talking

  const imgs = {};
  for (const name of FRAMES) {
    const img = document.createElement("img");
    img.src = `/face/${name}.jpg`;
    img.alt = "";
    img.decoding = "async";
    node.appendChild(img);
    imgs[name] = img;
  }

  let shown = null;
  function show(name, snap) {
    if (name === shown) return;
    node.classList.toggle("snap", Boolean(snap) || reduce);
    if (shown) imgs[shown].classList.remove("on");
    imgs[name].classList.add("on");
    shown = name;
  }

  let status = "online", asleep = false, wasSpeaking = false;
  let look = "neutral", lookUntil = 0, lingerUntil = 0, lastSeq = null;
  let winkTimer = 0, nextMouth = 0, nextBlink = 1800, blinkUntil = 0, nextGlitch = 4000;

  function react(name) {
    look = name;
    lookUntil = performance.now() + HOLD_MS;
    lingerUntil = 0;
    clearTimeout(winkTimer);
    if (name === "flirty" && !reduce) {
      winkTimer = setTimeout(() => {
        if (look !== "flirty") return;
        show("flirty-wink");
        winkTimer = setTimeout(() => { if (look === "flirty" && shown === "flirty-wink") show("dry-wit"); }, 750);
      }, 650);
    }
  }

  function update(state) {
    status = state.status || "online";
    asleep = Boolean(state.asleep) && ["listening", "online", "transcribing"].includes(status);
    const face = state.face;
    if (face && typeof face.seq === "number") {
      // The first state after a page load only sets the baseline: an old answer's look is not replayed.
      if (lastSeq !== null && face.seq !== lastSeq) react(face.name || "neutral");
      lastSeq = face.seq;
    }
    node.classList.toggle("dim", asleep);
    node.setAttribute("aria-label", `Jarvis's face: ${asleep ? "asleep" : look === "neutral" ? "neutral" : look}`);
  }

  function frame(now) {
    const speaking = status === "speaking";
    if (wasSpeaking && !speaking && look !== "neutral") lingerUntil = now + AFTER_MS;
    wasSpeaking = speaking;
    const holding = look !== "neutral" && (now < lookUntil || now < lingerUntil);
    if (asleep) {
      show("eyes-closed");
    } else if (holding) {
      // The wink timer swaps frames inside the flirty look; everything else holds its portrait.
      if (!(look === "flirty" && shown === "flirty-wink")) show(LOOK[look] || look);
    } else if (speaking) {
      if (now > nextMouth) {
        show(MOUTHS[Math.floor(Math.random() * MOUTHS.length)], true);
        nextMouth = now + 110 + Math.random() * 90;
      }
    } else if (status === "thinking") {
      // The owner chose the existing thinking portrait as it is (2026-12-08, D137).
      if (look !== "neutral" && now > lookUntil && now > lingerUntil) look = "neutral";
      show("thinking");
    } else {
      if (look !== "neutral" && now > lookUntil && now > lingerUntil) look = "neutral";
      if (!reduce && now > nextBlink) { blinkUntil = now + 130; nextBlink = now + 2600 + Math.random() * 3400; }
      show(now < blinkUntil ? "eyes-closed" : "neutral", now < blinkUntil || shown === "eyes-closed");
    }
    if (!reduce && now > nextGlitch) {
      node.classList.remove("glitch");
      void node.offsetWidth;
      node.classList.add("glitch");
      nextGlitch = now + 3500 + Math.random() * 5000;
    }
    const t = now / 1000;
    const bob = reduce ? 0 : holding && look === "laugh" ? Math.max(0, Math.sin(t * 13)) * 3 : asleep ? Math.sin(t * 1.5) * 1.5 : 0;
    node.style.transform = bob ? `translateY(${bob.toFixed(2)}px)` : "";
    requestAnimationFrame(frame);
  }

  show("neutral", true);
  requestAnimationFrame(frame);
  // current(): the look on the face right now, for the HUD's mood readout.
  window.jarvisFace = { update, current: () => (asleep ? "asleep" : look) };
})();
