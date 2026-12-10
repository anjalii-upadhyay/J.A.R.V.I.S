// ==== FILE MAP (python tools/file_map.py refreshes it) ====
// L67 function node
// L74 function detailFor
// L89 function drawMessages
// L108 function drawPlan
// L191 function drawPipeline
// L220 function drawVoicePrint: Setting up the voice print (the line to read) and how well the last voi…
// L240 function drawState
// L295 function request
// L311 function post
// L324 function showError
// L354 function startVoice: itself when it opens; `quiet` then keeps a refusal off the screen). Ret…
// L413 function reloadIfStale: and a reload fixes both. It is limited to once every 15 seconds so a re…
// L422 function refresh
// L435 function refreshLoop: fallback for when that connection is down, and it stops by itself as so…
// ==== END FILE MAP ====
"use strict";

const token = document.querySelector('meta[name="jarvis-token"]').content;
const messagesNode = document.querySelector("#messages");
const planNode = document.querySelector("#plan-card");
const form = document.querySelector("#chat-form");
const input = document.querySelector("#message-input");
const sendButton = document.querySelector("#send-button");
const micButton = document.querySelector("#mic-button");
const micLabel = document.querySelector("#mic-label");
const statusLabel = document.querySelector("#status-label");
const sideStatus = document.querySelector("#side-status");
const coreState = document.querySelector("#core-state");
const thinkingRow = document.querySelector("#thinking-row");
const thinkingLabel = document.querySelector("#thinking-label");
const pipeline = document.querySelector("#pipeline");
const pipelineCount = document.querySelector("#pipeline-count");
const messageCount = document.querySelector("#message-count");
const earsButton = document.querySelector("#ears-button");
const voicePrintButton = document.querySelector("#voice-print-button");
const voicePrintLabel = document.querySelector("#voice-print-label");
const voicePrintLine = document.querySelector("#voice-print-line");
const voicePrintText = document.querySelector("#voice-print-text");
const voicePrintForget = document.querySelector("#voice-print-forget");
const enrollCard = document.querySelector("#enroll-card");
const enrollCount = document.querySelector("#enroll-count");
const enrollSentence = document.querySelector("#enroll-sentence");

let lastMessageSignature = "";
let lastPlanSignature = "";
let state = null;
let requestInFlight = false;
const actionLabels = {
  open_app: "Open an app",
  open_project: "Open a VS Code project",
  open_chrome_profile: "Open a Chrome profile",
  open_claude_code: "Open Claude Code",
  prefill_claude_code: "Prepare a Claude Code prompt",
  youtube_search: "Search YouTube",
  web_search: "Search the web",
  open_website: "Open a website",
  open_result: "Open a search result",
  read_page: "Read the current page",
  close_browser: "Close the assistant browser",
  set_browser: "Choose the browser Jarvis uses",
  calculator: "Calculate",
  delete_file: "Move a file to the Recycle Bin",
  open_path: "Open a file or folder",
};

function node(tag, className, text) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  if (text !== undefined) element.textContent = text;
  return element;
}

function detailFor(action) {
  const args = action.arguments || {};
  if (action.name === "delete_file") return args.path || "";
  if (action.name === "prefill_claude_code") {
    return `${args.project ? `Project: ${args.project} · ` : ""}${args.prompt || ""}`;
  }
  if (action.name === "youtube_search" || action.name === "web_search") {
    return `${args.query || ""}${args.play_first ? " · play first result" : ""}`;
  }
  if (action.name === "open_website") return args.url || "";
  if (action.name === "open_result") return `Result ${args.number}`;
  if (action.name === "read_page" || action.name === "close_browser" || action.name === "open_claude_code") return "No additional details";
  return args.name || args.expression || "";
}

function drawMessages(items) {
  const signature = JSON.stringify(items);
  if (signature === lastMessageSignature) return;
  const wasNearBottom = messagesNode.scrollHeight - messagesNode.scrollTop - messagesNode.clientHeight < 70;
  messagesNode.replaceChildren();
  for (const item of items) {
    // One HUD comms line per message: who on the left, the words on the right.
    const speaker = item.speaker || "Jarvis";
    const className = speaker.startsWith("You") ? "you" : speaker === "Result" ? "res" : "j";
    const line = node("div", `cl ${className}`);
    line.append(node("span", "who", speaker.startsWith("You") ? speaker.replace("You", "YOU") : speaker === "Jarvis" ? "JARVIS" : speaker));
    line.append(node("p", "txt", item.text || ""));
    messagesNode.append(line);
  }
  lastMessageSignature = signature;
  if (wasNearBottom) messagesNode.scrollTop = messagesNode.scrollHeight;
  messageCount.textContent = `${String(items.length).padStart(2, "0")} / SESSION`;
}

function drawPlan(plan) {
  // The Authorization panel lights up amber while a plan waits, red for a delete (D115).
  const panel = document.querySelector("#auth-panel");
  panel.classList.toggle("active", Boolean(plan));
  panel.classList.toggle("danger", Boolean(plan?.confirmation_phrase));
  document.querySelector("#auth-tag").textContent = !plan ? "CLEAR" : plan.status === "executing" ? "RUNNING" : "AWAITING YOU";
  if (!plan) {
    planNode.hidden = true;
    planNode.replaceChildren();
    lastPlanSignature = "";
    return;
  }
  const signature = JSON.stringify(plan);
  if (signature === lastPlanSignature) return;
  lastPlanSignature = signature;
  planNode.hidden = false;
  planNode.className = `plan-card${plan.confirmation_phrase ? " destructive" : ""}`;
  planNode.replaceChildren();

  const top = node("div", "plan-top");
  top.append(node("h2", "plan-title", plan.confirmation_phrase ? "DESTRUCTIVE ACTION — VERIFY TARGET" : "PROPOSED ACTION PLAN"));
  top.append(node("span", "plan-chip", plan.confirmation_phrase ? "SECOND CONFIRMATION REQUIRED" : "AWAITING APPROVAL"));
  planNode.append(top);
  planNode.append(node("p", "plan-reply", plan.reply || "I’m ready to carry out these steps."));

  const list = node("ol", "plan-steps");
  (plan.actions || []).forEach((action, index) => {
    const item = node("li", "plan-step");
    item.append(node("span", "step-index", String(index + 1).padStart(2, "0")));
    const detail = node("div");
    detail.append(node("span", "step-name", actionLabels[action.name] || action.name));
    detail.append(node("span", "step-details", detailFor(action)));
    item.append(detail);
    list.append(item);
  });
  planNode.append(list);
  const isExecuting = plan.status === "executing";

  if (plan.confirmation_phrase) {
    planNode.append(node("p", "risk-note", "Jarvis will move only this exact file to the Windows Recycle Bin. To proceed, type the confirmation phrase and press the button. Nothing is deleted permanently."));
    planNode.append(node("span", "confirmation-label", "TYPE THIS EXACT PHRASE"));
    planNode.append(node("code", "confirmation-target", plan.confirmation_phrase));
    const confirmation = node("input", "confirmation-input");
    confirmation.type = "text";
    confirmation.autocomplete = "off";
    confirmation.spellcheck = false;
    confirmation.setAttribute("aria-label", "Type the exact destructive action confirmation phrase");
    confirmation.placeholder = "Exact confirmation required";
    planNode.append(confirmation);
    const actions = node("div", "plan-actions");
    const cancel = node("button", "button-muted", "CANCEL");
    cancel.type = "button";
    cancel.disabled = isExecuting;
    cancel.addEventListener("click", () => post("/api/cancel", { plan_id: plan.id }));
    const confirm = node("button", "button-confirm", "CONFIRM & MOVE TO RECYCLE BIN");
    confirm.type = "button";
    confirm.disabled = true;
    confirmation.addEventListener("input", () => {
      confirm.disabled = isExecuting || confirmation.value !== plan.confirmation_phrase;
    });
    confirm.addEventListener("click", () => post("/api/confirm", {
      plan_id: plan.id,
      confirmation: confirmation.value,
    }));
    actions.append(cancel, confirm);
    planNode.append(actions);
    confirmation.focus({ preventScroll: true });
    return;
  }

  const actions = node("div", "plan-actions");
  const cancel = node("button", "button-muted", "CANCEL PLAN");
  cancel.type = "button";
  cancel.disabled = isExecuting;
  cancel.addEventListener("click", () => post("/api/cancel", { plan_id: plan.id }));
  const approve = node("button", "button-approve", isExecuting ? "RUNNING…" : "APPROVE & RUN");
  approve.type = "button";
  approve.disabled = isExecuting;
  approve.addEventListener("click", () => post("/api/approve", { plan_id: plan.id }));
  actions.append(cancel, approve);
  planNode.append(actions);
}

function drawPipeline(plan, status) {
  const actions = plan?.actions || [];
  pipelineCount.textContent = String(actions.length).padStart(2, "0");
  pipeline.replaceChildren();
  if (!actions.length) {
    const empty = node("div", "pipeline-empty");
    empty.append(node("span", "pipeline-line"));
    empty.append(node("span", "", status === "thinking" ? "Preparing a plan…" : "No active plan"));
    pipeline.append(empty);
    return;
  }
  if (plan && plan.status) {  // shown under Authorization when nothing waits: what the last plan was and how it went
    const head = node("div", "pipeline-empty");
    head.append(node("span", "pipeline-line"));
    head.append(node("span", "", `LAST PLAN · ${String(plan.status).toUpperCase()}`));
    pipeline.append(head);
  }
  actions.forEach((action, index) => {
    const item = node("div", `pipeline-item${action.destructive ? " destructive" : ""}`);
    item.append(node("span", "pipeline-node", String(index + 1)));
    const text = node("div");
    text.append(node("span", "pipeline-name", actionLabels[action.name] || action.name));
    text.append(node("span", "pipeline-detail", detailFor(action)));
    item.append(text);
    pipeline.append(item);
  });
}

// Setting up the voice print (the line to read) and how well the last voice matched yours.
function drawVoicePrint(next) {
  const enrollment = next.enrollment;
  enrollCard.hidden = !enrollment;
  if (enrollment) {
    enrollCount.textContent = `${enrollment.index + 1} / ${enrollment.total}`
      + (enrollment.style ? ` · ${enrollment.style.toUpperCase()}` : "");
    enrollSentence.textContent = enrollment.sentence;
  }
  const print = next.voice_print || {};
  voicePrintLabel.textContent = enrollment ? "CANCEL SETUP" : print.enrolled ? "REDO VOICE" : "MY VOICE";
  voicePrintButton.disabled = Boolean(next.pending_plan) && !enrollment;
  voicePrintLine.hidden = !print.enrolled;
  if (print.enrolled) {
    const last = print.last;
    voicePrintText.textContent = `VOICE PRINT ${print.active ? "ON" : "OFF"}`
      + (last ? ` · last voice ${last.accepted ? "matched" : "ignored"} (${last.score.toFixed(2)})` : "");
    voicePrintLine.classList.toggle("problem", Boolean(last && !last.accepted));
  }
}

function drawState(next) {
  state = next;
  drawMessages(next.messages || []);
  drawPlan(next.pending_plan);
  drawPipeline(next.pending_plan || next.last_plan, next.status);
  const asleep = Boolean(next.asleep);
  const labels = {
    asleep: ["ASLEEP", "SAY \u201CHEY JARVIS\u201D", "LISTENING FOR MY NAME"],
    online: ["SYSTEM ONLINE", "READY", "AWAITING INPUT"],
    thinking: ["THINKING", "PROCESSING", "ANALYZING REQUEST"],
    listening: ["LISTENING", "MIC ACTIVE", "LISTENING FOR SPEECH"],
    transcribing: ["TRANSCRIBING", "PROCESSING AUDIO", "TRANSCRIBING LOCALLY"],
    speaking: ["SPEAKING", "SPEAKING", "JARVIS IS SPEAKING"],
    awaiting_approval: ["PLAN READY", "APPROVAL NEEDED", "AWAITING APPROVAL"],
    executing: ["EXECUTING", "RUNNING", "CARRYING OUT APPROVED PLAN"],
  };
  const statusKey = asleep && ["listening", "online", "transcribing"].includes(next.status) ? "asleep" : next.status;
  const current = labels[statusKey] || labels.online;
  statusLabel.textContent = current[0];
  sideStatus.textContent = current[1];
  coreState.textContent = current[2];
  const busy = ["thinking", "transcribing", "executing"].includes(next.status) || requestInFlight;
  const waitingForPlan = Boolean(next.pending_plan);
  // Typing works while voice mode waits for you to speak (and while Jarvis sleeps).
  input.disabled = busy || waitingForPlan;
  sendButton.disabled = busy || waitingForPlan;
  // In voice mode the button always works: Wake while asleep, Sleep (or Stop) while awake.
  micButton.disabled = !next.voice_mode && (busy || waitingForPlan);
  micButton.classList.toggle("listening", Boolean(next.voice_mode) && !asleep);
  micButton.classList.toggle("asleep", asleep);
  micLabel.textContent = !next.voice_mode ? "VOICE" : asleep ? "WAKE" : next.wake_word ? "SLEEP" : "STOP";
  micButton.setAttribute("aria-label", !next.voice_mode ? "Start voice mode" : asleep ? "Wake Jarvis" : next.wake_word ? "Put Jarvis to sleep" : "Stop voice mode");
  earsButton.hidden = !(next.voice_mode && next.wake_word);
  thinkingRow.hidden = asleep || !["thinking", "listening", "transcribing", "speaking", "executing"].includes(next.status);
  thinkingLabel.textContent = next.status === "listening"
    ? "Listening for a natural pause"
    : next.status === "transcribing"
      ? "Transcribing audio locally"
    : next.status === "speaking"
      ? "Speaking"
    : next.status === "executing"
      ? "Carrying out the approved plan"
      : "Thinking through your request";
  if (next.error) {
    thinkingRow.hidden = false;
    thinkingLabel.textContent = next.error;
  }
  drawVoicePrint(next);
  if (window.jarvisFace) window.jarvisFace.update(next);
  if (window.jarvisHud) window.jarvisHud.update(next);
  window.jarvisPlanning && jarvisPlanning.update(next);
  window.jarvisLearning && jarvisLearning.update(next);  // teaching mode (D160)
  driveBrowserVoice(next);
}

async function request(path, payload) {
  const response = await fetch(path, {
    method: payload ? "POST" : "GET",
    headers: authHeaders(payload ? { "Content-Type": "application/json" } : {}),
    body: payload ? JSON.stringify(payload) : undefined,
    cache: "no-store",
  });
  const result = await response.json();
  if (!response.ok) {
    const error = new Error(result.error || `Request failed (${response.status}).`);
    error.status = response.status;
    throw error;
  }
  return result;
}

async function post(path, payload) {
  requestInFlight = true;
  if (state) drawState(state);
  try {
    drawState(await request(path, payload));
  } catch (error) {
    showError(error);
  } finally {
    requestInFlight = false;
    if (state) drawState(state);
  }
}

function showError(error) {
  const item = { speaker: "Jarvis", text: error.message || "The request failed." };
  if (state) state.messages = [...(state.messages || []), item];
  lastMessageSignature = "";
  drawMessages(state?.messages || [item]);
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  const message = input.value.trim();
  if (!message || input.disabled) return;
  input.value = "";
  input.style.height = "auto";
  post("/api/chat", { message });
});

input.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    form.requestSubmit();
  }
});

input.addEventListener("input", () => {
  input.style.height = "auto";
  input.style.height = `${Math.min(input.scrollHeight, 120)}px`;
});

// Turn voice mode on: awake (the Voice button), or asleep and waiting for "Hey Jarvis" (done by the page
// itself when it opens; `quiet` then keeps a refusal off the screen). Returns whether voice mode is on.
async function startVoice(asleep = false, { quiet = false } = {}) {
  if (!quiet) earsOff = false;
  micStarting = true;
  try {
    if (usesBrowserVoice && !phone.stream) {
      try {
        await startPhoneMicrophone();
      } catch (error) {
        stopPhoneMicrophone();
        showError(quiet ? new Error(`I couldn't start listening for my name: ${error.message}`) : error);
        return false;
      }
    }
    if (quiet) {
      try {
        drawState(await request("/api/microphone/start", { source: voiceSource, asleep, page: pageId }));
      } catch {
        // Busy, or voice already runs from another page: this page must not stream its microphone as well.
        stopPhoneMicrophone();
      }
    } else {
      await post("/api/microphone/start", { source: voiceSource, asleep, page: pageId });
    }
    return Boolean(state?.voice_mode);
  } finally {
    micStarting = false;
  }
}

micButton.addEventListener("click", async () => {
  if (state?.voice_mode) {
    if (state.asleep) return post("/api/microphone/wake", {});
    if (state.wake_word) return post("/api/microphone/sleep", {});
    await post("/api/microphone/cancel", {});
    stopPhoneMicrophone();
    return;
  }
  await startVoice(false);
});

// Mic off: stop listening altogether, even for the name, until Voice is pressed again.
earsButton.addEventListener("click", async () => {
  earsOff = true;
  await post("/api/microphone/cancel", {});
  stopPhoneMicrophone();
});

voicePrintButton.addEventListener("click", async () => {
  if (state?.enrollment) return post("/api/voiceprint/cancel", {});
  if (!state?.voice_mode && !(await startVoice(false))) return;
  await post("/api/voiceprint/start", {});
});

voicePrintForget.addEventListener("click", () => {
  if (confirm("Delete your voice print? Jarvis will listen to anyone again.")) post("/api/voiceprint/forget", {});
});

// A refused request usually means this page is stale (Jarvis was restarted) or the PIN session ended,
// and a reload fixes both. It is limited to once every 15 seconds so a real refusal cannot loop.
function reloadIfStale() {
  try {
    const last = Number(sessionStorage.getItem("jarvis-reloaded") || 0);
    if (Date.now() - last < 15000) return;
    sessionStorage.setItem("jarvis-reloaded", String(Date.now()));
  } catch { /* storage unavailable: skip the reload rather than risk a loop */ return; }
  location.reload();
}

async function refresh() {
  try {
    drawState(await request("/api/state"));
  } catch (error) {
    statusLabel.textContent = "CONNECTION LOST";
    sideStatus.textContent = "OFFLINE";
    coreState.textContent = error.message || "RECONNECTING";
    if (error.status === 403) reloadIfStale();
  }
}

// Normally the laptop pushes every change over the live connection (phone-voice.js). Plain polling is only the
// fallback for when that connection is down, and it stops by itself as soon as the connection is back.
async function refreshLoop() {
  if (!socketOpen) await refresh();
  const conversing = usesBrowserVoice && (state?.voice_mode || state?.status === "thinking" || state?.status === "speaking");
  setTimeout(refreshLoop, socketOpen ? 1000 : conversing ? 350 : 900);
}

startLive();
refreshLoop();
