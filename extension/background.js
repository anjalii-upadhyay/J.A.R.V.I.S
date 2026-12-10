// Jarvis extension: a fixed set of safe commands for the owner's own Chrome.
// The Jarvis server (127.0.0.1) sends {"id", "cmd", "args"}; we answer {"id", "ok", "result" | "error"}.
// Nothing here evaluates text from the server: each command maps to a function written below.
// No arbitrary clicking, no typing into fields, no form submit. The one exception is whatsapp_send (D120): it types
// one message the owner approved in Jarvis into the matching WhatsApp Web chat; its checks are in whatsapp_send.js.
// Telegram Web (D154) works the same way, reusing those checks with its own page adapter in telegram_send.js.
// Focus mode (D156) adds one more kind of command: it blocks a list of site names with declarativeNetRequest
// redirects to blocked.html until a time Jarvis names; the extension ends the blocking itself at that time.

try {
  importScripts("config.js"); // defines self.JARVIS_TOKEN and optionally self.JARVIS_PORT
} catch (error) {
  console.warn("Jarvis: config.js missing. Run tools/setup_extension.py, then reload the extension.");
}

const TOKEN = self.JARVIS_TOKEN || "";
const PORT = self.JARVIS_PORT || 8765;
const BACKOFF_SECONDS = [1, 2, 5, 10];
const ALARM = "jarvis-keepalive";
const PING_MS = 20000;
const CONNECT_TIMEOUT_MS = 10000;

let socket = null;
let attempt = 0;
let reconnectTimer = null;
let pingTimer = null;
let connectingSince = 0;

// ---- connection ---------------------------------------------------------------------------

function sendJson(object) {
  if (socket && socket.readyState === WebSocket.OPEN) {
    try {
      socket.send(JSON.stringify(object));
      return true;
    } catch (error) {
      console.warn("Jarvis: send failed", error);
    }
  }
  return false;
}

function scheduleReconnect() {
  if (reconnectTimer) return;
  const seconds = BACKOFF_SECONDS[Math.min(attempt, BACKOFF_SECONDS.length - 1)];
  attempt += 1;
  reconnectTimer = setTimeout(() => {
    reconnectTimer = null;
    connect();
  }, seconds * 1000);
}

function connect() {
  if (!TOKEN) return;
  if (socket && (socket.readyState === WebSocket.OPEN || socket.readyState === WebSocket.CONNECTING)) return;
  let ws;
  try {
    ws = new WebSocket(`ws://127.0.0.1:${PORT}/api/ext?t=${encodeURIComponent(TOKEN)}`);
  } catch (error) {
    scheduleReconnect();
    return;
  }
  socket = ws;
  connectingSince = Date.now();
  ws.onopen = () => {
    attempt = 0;
    connectingSince = 0;
    sendJson({ type: "hello", version: 1 });
    clearInterval(pingTimer);
    // Traffic in either direction keeps the MV3 service worker alive.
    pingTimer = setInterval(() => sendJson({ type: "ping" }), PING_MS);
  };
  ws.onmessage = (event) => handleMessage(event.data);
  ws.onclose = () => {
    if (socket === ws) {
      socket = null;
      clearInterval(pingTimer);
      pingTimer = null;
      scheduleReconnect();
    }
  };
  ws.onerror = () => {}; // onclose follows and schedules the retry
}

function keepAlive() {
  focusSweep(); // a Focus session whose time is up ends here even if Jarvis is not running
  if (socket && socket.readyState === WebSocket.OPEN) {
    sendJson({ type: "ping" });
  } else if (socket && socket.readyState === WebSocket.CONNECTING) {
    if (Date.now() - connectingSince > CONNECT_TIMEOUT_MS) {
      try {
        socket.close();
      } catch (error) {}
    }
  } else if (!reconnectTimer) {
    connect();
  }
}

chrome.alarms.onAlarm.addListener((alarm) => {
  if (alarm.name === ALARM) keepAlive();
  else if (alarm.name === FOCUS_ALARM) focusSweep();
});
chrome.alarms.get(ALARM, (existing) => {
  // 20 s; Chrome rounds up to its minimum (30 s) where it enforces one.
  if (!existing) chrome.alarms.create(ALARM, { periodInMinutes: 1 / 3 });
});
chrome.runtime.onStartup.addListener(connect);
chrome.runtime.onInstalled.addListener(connect);

// ---- which tab ----------------------------------------------------------------------------

let lastNormalWindowId = null;
chrome.windows.onFocusChanged.addListener(async (windowId) => {
  if (windowId === chrome.windows.WINDOW_ID_NONE) return;
  try {
    const win = await chrome.windows.get(windowId);
    if (win.type === "normal") {
      lastNormalWindowId = windowId;
      chrome.storage.session.set({ lastNormalWindowId: windowId }).catch(() => {});
    }
  } catch (error) {}
});

async function currentWindow() {
  if (lastNormalWindowId === null) {
    try {
      const saved = await chrome.storage.session.get("lastNormalWindowId");
      if (saved.lastNormalWindowId) lastNormalWindowId = saved.lastNormalWindowId;
    } catch (error) {}
  }
  if (lastNormalWindowId !== null) {
    try {
      const win = await chrome.windows.get(lastNormalWindowId);
      if (win.type === "normal") return win;
    } catch (error) {
      lastNormalWindowId = null;
    }
  }
  const windows = await chrome.windows.getAll({ windowTypes: ["normal"] });
  const normal = windows.filter((win) => win.type === "normal");
  const win = normal.find((item) => item.focused) || normal[0];
  if (!win) throw new Error("No Chrome window is open.");
  lastNormalWindowId = win.id;
  return win;
}

async function targetTab(args) {
  if (args && Number.isInteger(args.tab)) return chrome.tabs.get(args.tab);
  const win = await currentWindow();
  const [tab] = await chrome.tabs.query({ active: true, windowId: win.id });
  if (!tab) throw new Error("There is no active tab.");
  return tab;
}

const BLOCKED = [
  /^chrome:/i,
  /^chrome-extension:/i,
  /^chrome-untrusted:/i,
  /^chrome-search:/i,
  /^edge:/i,
  /^devtools:/i,
  /^about:/i,
  /^view-source:/i,
  /^https?:\/\/chromewebstore\.google\.com\//i,
  /^https?:\/\/chrome\.google\.com\/webstore/i,
];

async function runInPage(tab, func, args) {
  const url = tab.url || tab.pendingUrl || "";
  if (!url || BLOCKED.some((pattern) => pattern.test(url))) {
    throw new Error("Chrome does not let extensions touch this page (chrome:// pages, new tab and the Web Store are off limits).");
  }
  let results;
  try {
    results = await chrome.scripting.executeScript({ target: { tabId: tab.id }, func, args: args || [] });
  } catch (error) {
    throw new Error(`Could not run on this page: ${error.message || error}`);
  }
  const value = results && results[0] ? results[0].result : undefined;
  if (value && value.error) throw new Error(value.error);
  return value;
}

async function onActiveTab(args, func, funcArgs) {
  const tab = await targetTab(args);
  return runInPage(tab, func, funcArgs);
}

// ---- page functions (self-contained: they run inside the page) ----------------------------

function pageSkipAd() {
  const selectors = ".ytp-skip-ad-button, .ytp-ad-skip-button, .ytp-ad-skip-button-modern, button.ytp-ad-skip-button-modern";
  const visible = (el) => !!(el && el.getClientRects().length);
  const player = document.querySelector("#movie_player");
  const adShowing = !!(player && player.classList.contains("ad-showing"));
  const button = Array.from(document.querySelectorAll(selectors)).find(visible);
  if (button) {
    button.click();
    return { skipped: true, ad: true };
  }
  if (adShowing) {
    const result = { skipped: false, ad: true, reason: "not skippable yet" };
    const label = document.querySelector(".ytp-ad-text, .ytp-ad-preview-text");
    const text = label ? label.textContent || "" : "";
    const clock = text.match(/(\d+):(\d{2})/);
    const plain = text.match(/(\d+)/);
    if (clock) result.seconds_left = Number(clock[1]) * 60 + Number(clock[2]);
    else if (plain) result.seconds_left = Number(plain[1]);
    return result;
  }
  return { skipped: false, ad: false };
}

function pageScroll(direction, amount) {
  // Many sites (the AWS console, Udemy, Gmail) scroll an inner panel, not the page: then the largest visible
  // scrollable element is the one to move (D94).
  const doc = document.scrollingElement || document.documentElement;
  let box = doc;
  if (doc.scrollHeight - window.innerHeight < 5) {
    let bestArea = 0;
    for (const element of document.querySelectorAll("body *")) {
      if (element.scrollHeight - element.clientHeight < 50) continue;
      const style = getComputedStyle(element);
      if (!/(auto|scroll|overlay)/.test(style.overflowY) || style.visibility === "hidden") continue;
      const rect = element.getBoundingClientRect();
      const area = Math.max(0, Math.min(rect.bottom, window.innerHeight) - Math.max(rect.top, 0)) * rect.width;
      if (area > bestArea) {
        bestArea = area;
        box = element;
      }
    }
  }
  const view = box === doc ? window.innerHeight : box.clientHeight;
  const max = Math.max(0, box.scrollHeight - view);
  const before = box.scrollTop;
  let target = before;
  if (direction === "up") target -= view * 0.85 * amount;
  else if (direction === "down") target += view * 0.85 * amount;
  else if (direction === "top") target = 0;
  else if (direction === "bottom") target = max;
  target = Math.min(Math.max(target, 0), max);
  box.scrollTo({ top: target, behavior: "smooth" });
  return { moved: Math.abs(target - before) > 1, at_top: target <= 1, at_bottom: target >= max - 2, inner: box !== doc };
}

function pageRead(maxChars) {
  const main = document.querySelector("main, article, [role=main]");
  let text = main ? main.innerText || "" : "";
  if (text.trim().length < 200) text = (document.body && document.body.innerText) || text;
  text = text.replace(/[ \t ]+/g, " ").replace(/ ?\n ?/g, "\n").replace(/\n{3,}/g, "\n\n").trim();
  const truncated = text.length > maxChars;
  if (truncated) text = text.slice(0, maxChars);
  return { title: document.title, url: location.href, text, truncated };
}

function pageOpenNth(n) {
  const host = location.hostname;
  const links = [];
  const add = (anchor, title) => {
    if (!anchor || !/^https?:/i.test(anchor.href)) return;
    if (links.some((item) => item.url === anchor.href)) return;
    links.push({ url: anchor.href, title: (title || anchor.textContent || "").trim().replace(/\s+/g, " ") });
  };
  if (/(^|\.)youtube\.com$/.test(host)) {
    const skip = "ytd-ad-slot-renderer, ytd-promoted-sparkles-web-renderer, ytd-reel-shelf-renderer, ytd-rich-shelf-renderer[is-shorts]";
    for (const anchor of document.querySelectorAll("ytd-video-renderer a#video-title")) {
      if (anchor.closest(skip) || /\/shorts\//.test(anchor.href)) continue;
      add(anchor, anchor.getAttribute("title") || anchor.textContent);
    }
  } else if (/(^|\.)google\./.test(host)) {
    for (const heading of document.querySelectorAll("div#search a h3")) {
      const anchor = heading.closest("a");
      if (!anchor || anchor.closest("#tads, #tadsb, [data-text-ad]")) continue;
      add(anchor, heading.textContent);
    }
  } else if (/(^|\.)bing\.com$/.test(host)) {
    for (const anchor of document.querySelectorAll("li.b_algo h2 a")) add(anchor, anchor.textContent);
  } else {
    return { error: "This is not a Google, YouTube or Bing results page." };
  }
  if (!links.length) return { error: "No search results found on this page yet." };
  if (n < 1 || n > links.length) return { error: `Only ${links.length} results on this page.` };
  return links[n - 1];
}

function pageYoutubeState() {
  const video = document.querySelector("video.html5-main-video") || document.querySelector("video");
  if (!video) return { error: "There is no video on this page." };
  const player = document.querySelector("#movie_player");
  const heading = document.querySelector("h1.ytd-watch-metadata yt-formatted-string, h1.title");
  const round = (value) => (Number.isFinite(value) ? Math.round(value * 10) / 10 : null);
  return {
    title: ((heading && heading.textContent) || document.title).replace(/\s*-\s*YouTube$/, "").trim(),
    current: round(video.currentTime),
    duration: round(video.duration),
    paused: video.paused,
    volume: Math.round((video.muted ? 0 : video.volume) * 100),
    speed: video.playbackRate,
    ad: !!(player && player.classList.contains("ad-showing")),
  };
}

function pageYoutubeSeek(seconds, delta) {
  const video = document.querySelector("video.html5-main-video") || document.querySelector("video");
  if (!video) return { error: "There is no video on this page." };
  const player = document.querySelector("#movie_player");
  if (player && player.classList.contains("ad-showing")) return { error: "An ad is playing; skip it first." };
  const duration = Number.isFinite(video.duration) ? video.duration : Infinity;
  let target = seconds !== null ? seconds : video.currentTime + delta;
  target = Math.min(Math.max(target, 0), duration === Infinity ? target : Math.max(0, duration - 0.5));
  video.currentTime = target;
  return { current: Math.round(target * 10) / 10, duration: Number.isFinite(duration) ? Math.round(duration) : null };
}

async function pagePlayPause(play) {
  const video = document.querySelector("video.html5-main-video") || document.querySelector("video");
  if (!video) return { error: "There is no video on this page." };
  if (play) {
    try {
      await video.play();
    } catch (error) {
      const button = document.querySelector("#movie_player .ytp-play-button");
      if (button && video.paused) button.click();
    }
  } else {
    video.pause();
  }
  return { paused: video.paused };
}

function pageFindText(needle) {
  const wanted = needle.toLowerCase();
  const visible = (el) => {
    if (!el || !el.getClientRects().length) return false;
    const style = getComputedStyle(el);
    return style.visibility !== "hidden" && style.display !== "none";
  };
  let found = null;
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT, {
    acceptNode(node) {
      const parent = node.parentElement;
      if (!parent || /^(SCRIPT|STYLE|NOSCRIPT|TEMPLATE|TEXTAREA)$/.test(parent.tagName)) return NodeFilter.FILTER_REJECT;
      return node.nodeValue.toLowerCase().includes(wanted) ? NodeFilter.FILTER_ACCEPT : NodeFilter.FILTER_SKIP;
    },
  });
  while (walker.nextNode()) {
    if (visible(walker.currentNode.parentElement)) {
      found = walker.currentNode.parentElement;
      break;
    }
  }
  if (!found) {
    // The text may span several inline elements ("foo <b>bar</b>").
    const blocks = document.querySelectorAll("p, li, h1, h2, h3, h4, h5, h6, td, th, dd, dt, blockquote, figcaption, summary, label");
    found = Array.from(blocks).find((el) => visible(el) && (el.textContent || "").toLowerCase().includes(wanted)) || null;
  }
  if (!found) return { found: false };
  found.scrollIntoView({ block: "center", behavior: "smooth" });
  const before = { outline: found.style.outline, background: found.style.backgroundColor };
  found.style.outline = "3px solid #ffb300";
  found.style.backgroundColor = "rgba(255, 213, 79, 0.6)";
  setTimeout(() => {
    found.style.outline = before.outline;
    found.style.backgroundColor = before.background;
  }, 2500);
  const full = (found.textContent || "").replace(/\s+/g, " ");
  const at = Math.max(0, full.toLowerCase().indexOf(wanted));
  const start = Math.max(0, full.lastIndexOf(". ", at) + 1, full.lastIndexOf("? ", at) + 1, full.lastIndexOf("! ", at) + 1);
  const ends = [". ", "? ", "! "].map((mark) => full.indexOf(mark, at + wanted.length)).filter((index) => index >= 0);
  let end = ends.length ? Math.min(...ends) + 1 : full.length;
  let sentence = full.slice(start, end).trim();
  if (sentence.length > 300) {
    const from = Math.max(0, at - start - 100);
    sentence = "..." + sentence.slice(from, from + 300).trim() + "...";
  }
  return { found: true, sentence };
}

// ---- commands -----------------------------------------------------------------------------

// WhatsApp Web, read only (Roadmap 2.12, D90): the chats with unread messages (from the chat list, without opening
// them, so no read receipts are sent) and the last messages of the chat that is already open. Nothing is clicked.
function pageWhatsApp(limit) {
  const clean = (text) => String(text || "").replace(/\s+/g, " ").trim();
  const side = document.querySelector("#pane-side");
  if (!side) return { error: "WhatsApp Web is not signed in yet, or is still loading." };
  const chats = [];
  for (const row of side.querySelectorAll('[role="listitem"], [role="row"]')) {
    const badge = row.querySelector('[aria-label*="unread message"]');
    if (!badge) continue;
    const titles = Array.from(row.querySelectorAll("span[title]")).map((span) => clean(span.getAttribute("title")));
    const name = titles[0] || "";
    const last = titles.length > 1 ? titles[titles.length - 1] : "";
    chats.push({ name: name.slice(0, 80), unread: clean(badge.textContent).slice(0, 6), last: last.slice(0, 200) });
    if (chats.length >= 15) break;
  }
  const header = document.querySelector("#main header span[title], #main header span[dir='auto']");
  const open = header ? clean(header.getAttribute("title") || header.textContent).slice(0, 80) : "";
  const messages = Array.from(document.querySelectorAll("#main [data-pre-plain-text]"))
    .slice(-limit)
    .map((node) => {
      const text = node.querySelector(".selectable-text") || node;
      return (clean(node.getAttribute("data-pre-plain-text")) + " " + clean(text.innerText)).slice(0, 400);
    });
  return { chats, open, messages };
}

// How far WhatsApp Web has got (D144): "ready" (the chat list is there), "qr" (signed out: the QR code to scan) or
// "loading". Runs inside the page.
function pageWhatsAppState() {
  const said = (document.body && document.body.innerText) || "";
  if (/open in another window|use here/i.test(said) && !document.querySelector("#pane-side")) return "elsewhere";
  if (document.querySelector("#pane-side")) return "ready";
  const qr = document.querySelector('canvas[aria-label*="QR" i], canvas[aria-label*="scan" i], [data-ref] canvas');
  const text = (document.body && document.body.innerText) || "";
  if (qr || /scan (the|this) qr code|log into whatsapp web|steps to log in/i.test(text)) return "qr";
  return "loading";
}

const WHATSAPP_URL = "https://web.whatsapp.com/";
const WHATSAPP_WAIT_MS = 45000; // a fresh WhatsApp Web often takes 20-60 s to sync (D144)

// The WhatsApp Web tab, opened if there is none, once it has finished loading. Throws a plain reason otherwise.
async function whatsAppTab(focus) {
  const tabs = await chrome.tabs.query({ url: "https://web.whatsapp.com/*" });
  // The tab already open is used (D151); with several, the one used last (WhatsApp keeps only one of them live).
  tabs.sort((a, b) => (b.lastAccessed || 0) - (a.lastAccessed || 0));
  let tab = tabs[0];
  if (!tab) tab = await chrome.tabs.create({ url: WHATSAPP_URL, active: !!focus });
  if (focus) {
    await chrome.windows.update(tab.windowId, { focused: true });
    await chrome.tabs.update(tab.id, { active: true });
  }
  const started = Date.now();
  let state = "loading";
  while (Date.now() - started < WHATSAPP_WAIT_MS) {
    try {
      const results = await chrome.scripting.executeScript({ target: { tabId: tab.id }, func: pageWhatsAppState });
      state = results && results[0] ? results[0].result : "loading";
    } catch (error) {
      state = "loading"; // the page is still being replaced; try again
    }
    if (state === "ready") return tab;
    if (state === "elsewhere") {
      throw new Error("WhatsApp Web is live in another window; click \"Use here\" in the WhatsApp tab, or close the extra one.");
    }
    if (state === "qr" && Date.now() - started > 5000) {
      throw new Error("WhatsApp Web is signed out: scan the QR code on the screen with WhatsApp on your phone.");
    }
    await new Promise((resolve) => setTimeout(resolve, 1000));
  }
  throw new Error(`WhatsApp Web was still loading after ${WHATSAPP_WAIT_MS / 1000} seconds.`);
}

// Telegram Web, read only (Roadmap 3.18, D154): the chats with unread messages, read from the chat list without
// opening them, and the last messages of the chat that is already open. Nothing is clicked. Written for Telegram Web K
// with Web A as a fallback; not yet checked against my own signed-in page (the selectors are the place to look).
function pageTelegram(limit) {
  const clean = (text) => String(text || "").replace(/\s+/g, " ").trim();
  const list = document.querySelector("#column-left .chatlist-container, #column-left .chatlist, #LeftColumn .chat-list");
  if (!list) return { error: "Telegram Web is not signed in yet, or is still loading." };
  const chats = [];
  const rows = document.querySelectorAll("#column-left .chatlist-chat, #LeftColumn .ListItem.chat-item-clickable");
  for (const row of rows) {
    const badge = row.querySelector(".dialog-subtitle-badge, .badge-unread, .ChatBadge.unread, .Badge.unread");
    const unread = badge ? clean(badge.textContent) : "";
    if (!badge || !/^\d+\+?$/.test(unread) || badge.classList.contains("is-muted")) continue;
    const title = row.querySelector(".peer-title, .fullName, h3");
    const last = row.querySelector(".row-subtitle, .last-message, .subtitle");
    chats.push({ name: clean(title && title.textContent).slice(0, 80), unread, last: clean(last && last.textContent).slice(0, 200) });
    if (chats.length >= 15) break;
  }
  const header = document.querySelector("#column-center .chat-info .peer-title, .chat-info .peer-title, .MiddleHeader .fullName");
  const open = header ? clean(header.textContent).slice(0, 80) : "";
  const messages = Array.from(document.querySelectorAll(".bubbles .bubble .message, #MiddleColumn .Message .text-content"))
    .slice(-limit)
    .map((node) => {
      const copy = node.cloneNode(true);
      copy.querySelectorAll(".time, .reactions, .inner, .MessageMeta").forEach((el) => el.remove());
      const mine = !!node.closest(".is-out, .own");
      return ((mine ? "me: " : "") + clean(copy.textContent)).slice(0, 400);
    });
  return { chats, open, messages };
}

// How far Telegram Web has got: "ready" (the chat list is there), "qr" (signed out) or "loading". Runs in the page.
function pageTelegramState() {
  if (document.querySelector("#column-left .chatlist-container, #column-left .chatlist, #LeftColumn .chat-list")) return "ready";
  const said = (document.body && document.body.innerText) || "";
  if (document.querySelector("#auth-pages, .auth-form, #auth-qr-form") || /log in to telegram|sign in to telegram|scan from mobile/i.test(said)) return "qr";
  return "loading";
}

const TELEGRAM_URL = "https://web.telegram.org/k/";
const TELEGRAM_WAIT_MS = 30000;

// The Telegram Web tab, opened if there is none, once it has finished loading. Throws a plain reason otherwise.
async function telegramTab(focus) {
  const tabs = await chrome.tabs.query({ url: "https://web.telegram.org/*" });
  tabs.sort((a, b) => (b.lastAccessed || 0) - (a.lastAccessed || 0));
  let tab = tabs[0];
  if (!tab) tab = await chrome.tabs.create({ url: TELEGRAM_URL, active: !!focus });
  if (focus) {
    await chrome.windows.update(tab.windowId, { focused: true });
    await chrome.tabs.update(tab.id, { active: true });
  }
  const started = Date.now();
  while (Date.now() - started < TELEGRAM_WAIT_MS) {
    let state = "loading";
    try {
      const results = await chrome.scripting.executeScript({ target: { tabId: tab.id }, func: pageTelegramState });
      state = results && results[0] ? results[0].result : "loading";
    } catch (error) {
      state = "loading"; // the page is still being replaced; try again
    }
    if (state === "ready") return tab;
    if (state === "qr" && Date.now() - started > 5000) {
      throw new Error("Telegram Web is signed out: sign in on the screen (scan the QR code with Telegram on your phone).");
    }
    await new Promise((resolve) => setTimeout(resolve, 1000));
  }
  throw new Error(`Telegram Web was still loading after ${TELEGRAM_WAIT_MS / 1000} seconds.`);
}

// Run the shared chat logic from whatsapp_send.js with Telegram's page adapter (telegram_send.js).
async function telegramChatLogic(tab, method, args, silent) {
  try {
    await chrome.scripting.executeScript({ target: { tabId: tab.id }, files: ["whatsapp_send.js", "telegram_send.js"] });
    const results = await chrome.scripting.executeScript({
      target: { tabId: tab.id },
      func: (m, a) => self.jarvisWhatsApp[m](self.jarvisTelegram.pageDom(document), ...a),
      args: [method, args],
    });
    return results && results[0] ? results[0].result : silent;
  } catch (error) {
    throw new Error(`Could not work in Telegram Web: ${error.message || error}`);
  }
}

function number(value, fallback) {
  const parsed = typeof value === "string" ? parseFloat(value) : value;
  return Number.isFinite(parsed) ? parsed : fallback;
}

// The open tab whose title (or address) best matches some spoken words.
async function bestTab(query) {
  const words = query.toLowerCase().split(/\s+/).filter(Boolean);
  if (!words.length) throw new Error("Say which tab.");
  const tabs = await chrome.tabs.query({});
  let best = null;
  let bestScore = 0;
  for (const tab of tabs) {
    const title = (tab.title || "").toLowerCase();
    const url = (tab.url || "").toLowerCase();
    let score = 0;
    for (const word of words) {
      if (title.includes(word)) score += 2;
      else if (url.includes(word)) score += 1;
    }
    if (score > bestScore) {
      best = tab;
      bestScore = score;
    }
  }
  if (!best) throw new Error(`No open tab matches "${query}".`);
  return best;
}

// ---- Focus mode (Roadmap 3.20, D156) --------------------------------------------------------
// Jarvis names the sites and the end time; the redirect rules below send those sites' pages to blocked.html.
// The state lives in chrome.storage.local (the service worker sleeps), the rules in Chrome's dynamic rules, which
// survive a restart. Blocking stops at `until` on its own: focusSweep runs from an alarm, from every keep-alive
// tick and each time this worker starts.

const FOCUS_KEY = "jarvisFocus"; // {active, until, sites, hits}
const FOCUS_ALARM = "jarvis-focus-end";
const FOCUS_RULE_BASE = 9000; // rule ids 9001 to 9040
const FOCUS_MAX_SITES = 40;
const FOCUS_MAX_MS = 8 * 3600 * 1000;
const SITE_NAME = /^(?=.{4,100}$)[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?(\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)+$/;
const ONLY_DIGITS = /^[0-9.]+$/;
let focusQueue = Promise.resolve();

async function focusGet() {
  const stored = await chrome.storage.local.get(FOCUS_KEY);
  return stored[FOCUS_KEY] || null;
}

function focusSet(state) {
  return state ? chrome.storage.local.set({ [FOCUS_KEY]: state }) : chrome.storage.local.remove(FOCUS_KEY);
}

// Only plain site names ever become rules: no addresses, no localhost, nothing with a path or a wildcard.
function focusSites(list) {
  const out = [];
  for (const raw of Array.isArray(list) ? list.slice(0, FOCUS_MAX_SITES) : []) {
    const site = String(raw || "").trim().toLowerCase();
    if (SITE_NAME.test(site) && !ONLY_DIGITS.test(site) && !out.includes(site)) out.push(site);
  }
  return out;
}

function focusPage(site, until, moved) {
  return `/blocked.html?site=${encodeURIComponent(site)}&until=${until}${moved ? "&moved=1" : ""}`;
}

async function focusRemoveRules() {
  const old = await chrome.declarativeNetRequest.getDynamicRules();
  const ids = old.filter((rule) => rule.id > FOCUS_RULE_BASE && rule.id <= FOCUS_RULE_BASE + FOCUS_MAX_SITES).map((rule) => rule.id);
  if (ids.length) await chrome.declarativeNetRequest.updateDynamicRules({ removeRuleIds: ids });
}

function hostMatches(url, site) {
  try {
    const host = new URL(url).hostname.toLowerCase();
    return host === site || host.endsWith("." + site);
  } catch (error) {
    return false;
  }
}

// Time is up: stop blocking, but keep the counted visits until Jarvis has collected them (focus_unblock).
async function focusSweep() {
  try {
    const state = await focusGet();
    if (!state || !state.active || Date.now() < state.until) return;
    await focusRemoveRules();
    await focusSet({ ...state, active: false });
    chrome.alarms.clear(FOCUS_ALARM);
  } catch (error) {
    console.warn("Jarvis: focus sweep failed", error);
  }
}

chrome.runtime.onMessage.addListener((message, sender) => {
  // Only our own blocked.html counts a stopped visit.
  if (sender.id !== chrome.runtime.id || !message || message.type !== "focus_hit") return;
  focusQueue = focusQueue.then(async () => {
    const state = await focusGet();
    const site = String(message.site || "");
    if (!state || !state.active || !state.sites.includes(site)) return;
    const hits = { ...(state.hits || {}) };
    hits[site] = (hits[site] || 0) + 1;
    await focusSet({ ...state, hits });
  }).catch(() => {});
});

focusSweep();
focusGet().then((state) => {
  if (state && state.active) chrome.alarms.create(FOCUS_ALARM, { when: state.until });
}).catch(() => {});

const COMMANDS = {
  async whatsapp_read(args) {
    const tab = await whatsAppTab(false);
    return runInPage(tab, pageWhatsApp, [Math.min(Math.max(Math.round(number(args.limit, 15)), 1), 40)]);
  },

  // Send one approved message (Roadmap 3.11, D120). Jarvis calls this only after the owner approved this chat and
  // this exact text; whatsapp_send.js refuses on any doubt and reports what happened.
  async whatsapp_send(args) {
    const chat = String(args.chat || "").trim().slice(0, 120);
    const text = String(args.text || "").slice(0, 2000);
    if (!chat || !text.trim()) throw new Error("A chat and a message are both needed.");
    // In front: typing needs a focused page, and the owner sees what happens. Opened and waited for if needed (D144).
    const tab = await whatsAppTab(true);
    try {
      await chrome.scripting.executeScript({ target: { tabId: tab.id }, files: ["whatsapp_send.js"] });
      const results = await chrome.scripting.executeScript({
        target: { tabId: tab.id },
        func: (c, t) => self.jarvisWhatsApp.send(self.jarvisWhatsApp.pageDom(document), c, t),
        args: [chat, text],
      });
      return results && results[0] ? results[0].result : { sent: false, reason: "WhatsApp Web did not answer." };
    } catch (error) {
      throw new Error(`Could not work in WhatsApp Web: ${error.message || error}`);
    }
  },

  async telegram_read(args) {
    const tab = await telegramTab(false);
    return runInPage(tab, pageTelegram, [Math.min(Math.max(Math.round(number(args.limit, 15)), 1), 40)]);
  },

  // Send one approved Telegram message (Roadmap 3.18, D154): the same checks as whatsapp_send, Telegram's page.
  async telegram_send(args) {
    const chat = String(args.chat || "").trim().slice(0, 120);
    const text = String(args.text || "").slice(0, 2000);
    if (!chat || !text.trim()) throw new Error("A chat and a message are both needed.");
    const tab = await telegramTab(true);
    return telegramChatLogic(tab, "send", [chat, text], { sent: false, reason: "Telegram Web did not answer." });
  },

  // Open one chat the owner named. Nothing is typed or sent; the chat's messages show as read to the sender.
  async telegram_open(args) {
    const chat = String(args.chat || "").trim().slice(0, 120);
    const tab = await telegramTab(true);
    if (!chat) return { opened: true, chat: "" };
    return telegramChatLogic(tab, "open", [chat], { opened: false, reason: "Telegram Web did not answer." });
  },

  // Focus mode (D156): block these site names until `until` (epoch ms). A running session is extended, not reset.
  async focus_block(args) {
    const sites = focusSites(args.sites);
    const until = Number(args.until);
    const now = Date.now();
    if (!sites.length) throw new Error("No site names to block.");
    if (!(until > now) || until > now + FOCUS_MAX_MS) throw new Error("The end time must be within the next 8 hours.");
    const before = await focusGet();
    const hits = before && before.active ? before.hits || {} : {};
    const rules = sites.map((site, index) => ({
      id: FOCUS_RULE_BASE + index + 1,
      priority: 1,
      action: { type: "redirect", redirect: { extensionPath: focusPage(site, until, false) } },
      condition: { requestDomains: [site], resourceTypes: ["main_frame"] },
    }));
    const old = await chrome.declarativeNetRequest.getDynamicRules();
    const removeRuleIds = old.filter((rule) => rule.id > FOCUS_RULE_BASE && rule.id <= FOCUS_RULE_BASE + FOCUS_MAX_SITES).map((rule) => rule.id);
    await chrome.declarativeNetRequest.updateDynamicRules({ removeRuleIds, addRules: rules });
    await focusSet({ active: true, until, sites, hits });
    chrome.alarms.create(FOCUS_ALARM, { when: until });
    // Pages already open on those sites do not reload by themselves: switch them to the Focus page.
    let tabs = 0;
    for (const tab of await chrome.tabs.query({})) {
      const site = /^https?:/i.test(tab.url || "") ? sites.find((name) => hostMatches(tab.url, name)) : null;
      if (!site) continue;
      try {
        await chrome.tabs.update(tab.id, { url: chrome.runtime.getURL(focusPage(site, until, true)) });
        tabs += 1;
      } catch (error) {}
    }
    return { blocked: sites.length, tabs, until };
  },

  // Stop blocking now and hand over the visits it stopped ({site: count}); the session's record is then cleared.
  async focus_unblock() {
    const state = await focusGet();
    await focusRemoveRules();
    await focusSet(null);
    chrome.alarms.clear(FOCUS_ALARM);
    return { hits: (state && state.hits) || {} };
  },

  async focus_state() {
    const state = await focusGet();
    const active = Boolean(state && state.active && Date.now() < state.until);
    return { active, until: state ? state.until : 0, sites: state ? state.sites : [], hits: state ? state.hits || {} : {} };
  },

  // Restart the extension so edited files load (D144): only over Jarvis's own token-checked local connection.
  async reload_extension() {
    setTimeout(() => chrome.runtime.reload(), 300);
    return { reloading: true };
  },

  // Open one chat the owner named (D144). Nothing is typed or sent; the chat's messages show as read to the sender.
  async whatsapp_open(args) {
    const chat = String(args.chat || "").trim().slice(0, 120);
    const tab = await whatsAppTab(true);
    if (!chat) return { opened: true, chat: "" }; // "open WhatsApp": the page itself, in front and loaded
    try {
      await chrome.scripting.executeScript({ target: { tabId: tab.id }, files: ["whatsapp_send.js"] });
      const results = await chrome.scripting.executeScript({
        target: { tabId: tab.id },
        func: (c) => self.jarvisWhatsApp.open(self.jarvisWhatsApp.pageDom(document), c),
        args: [chat],
      });
      return results && results[0] ? results[0].result : { opened: false, reason: "WhatsApp Web did not answer." };
    } catch (error) {
      throw new Error(`Could not work in WhatsApp Web: ${error.message || error}`);
    }
  },

  async skip_ad(args) {
    return onActiveTab(args, pageSkipAd);
  },

  async scroll(args) {
    const direction = ["up", "down", "top", "bottom"].includes(args.direction) ? args.direction : "down";
    const amount = Math.min(Math.max(number(args.amount, 1), 0.1), 20);
    if (args.tab_words) {
      const tab = await bestTab(String(args.tab_words));
      await chrome.windows.update(tab.windowId, { focused: true });
      await chrome.tabs.update(tab.id, { active: true });
      return runInPage(tab, pageScroll, [direction, amount]);
    }
    return onActiveTab(args, pageScroll, [direction, amount]);
  },

  async read_page(args) {
    const maxChars = Math.min(Math.max(Math.round(number(args.max_chars, 4000)), 200), 20000);
    return onActiveTab(args, pageRead, [maxChars]);
  },

  async list_tabs(args) {
    const win = await currentWindow();
    const tabs = await chrome.tabs.query({ windowId: win.id });
    return tabs.slice(0, 30).map((tab) => ({
      id: tab.id,
      title: (tab.title || "").slice(0, 120),
      url: (tab.url || tab.pendingUrl || "").slice(0, 200),
      active: !!tab.active,
    }));
  },

  async switch_tab(args) {
    const best = await bestTab(String(args.query || ""));
    await chrome.windows.update(best.windowId, { focused: true });
    await chrome.tabs.update(best.id, { active: true });
    return best.title || best.url || "";
  },

  async open_nth_result(args) {
    const n = Math.round(number(args.n, 1));
    const tab = await targetTab(args);
    const link = await runInPage(tab, pageOpenNth, [n]);
    // Navigate from here, not from the page: the page's script would be torn down mid-reply.
    await chrome.tabs.update(tab.id, { url: link.url });
    return { title: link.title, url: link.url };
  },

  async youtube_state(args) {
    return onActiveTab(args, pageYoutubeState);
  },

  async youtube_seek(args) {
    const seconds = args.seconds !== undefined && args.seconds !== null ? number(args.seconds, null) : null;
    const delta = args.delta !== undefined && args.delta !== null ? number(args.delta, null) : null;
    if (seconds === null && delta === null) throw new Error("Give seconds (absolute) or delta.");
    return onActiveTab(args, pageYoutubeSeek, [seconds, seconds === null ? delta : 0]);
  },

  async youtube_play(args) {
    return onActiveTab(args, pagePlayPause, [true]);
  },

  async youtube_pause(args) {
    return onActiveTab(args, pagePlayPause, [false]);
  },

  async find_text(args) {
    const text = String(args.text || "").trim();
    if (!text) throw new Error("Say which text to find.");
    return onActiveTab(args, pageFindText, [text.slice(0, 200)]);
  },
};

async function handleMessage(data) {
  let message;
  try {
    message = JSON.parse(data);
  } catch (error) {
    return;
  }
  if (!message || typeof message !== "object") return;
  if (message.type === "ping") {
    sendJson({ type: "pong" });
    return;
  }
  if (typeof message.cmd !== "string") return; // pong, hello acknowledgement, anything else
  const id = message.id;
  const handler = Object.prototype.hasOwnProperty.call(COMMANDS, message.cmd) ? COMMANDS[message.cmd] : null;
  if (!handler) {
    sendJson({ id, ok: false, error: `Unknown command: ${message.cmd}` });
    return;
  }
  const args = message.args && typeof message.args === "object" ? message.args : {};
  try {
    const result = await handler(args);
    sendJson({ id, ok: true, result: result === undefined ? null : result });
  } catch (error) {
    sendJson({ id, ok: false, error: String((error && error.message) || error) });
  }
}

connect();
