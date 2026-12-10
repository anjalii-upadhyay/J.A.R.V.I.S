// Jarvis: send ONE approved WhatsApp message through WhatsApp Web (Roadmap 3.11, D120).
//
// Injected into the web.whatsapp.com tab (the extension's isolated world) by background.js, only after the owner
// approved the exact chat and text in Jarvis. Safety rules, all enforced here:
//   - the chat is found by name; two different matching chats, or none, means nothing is sent;
//   - the opened chat's title must match the approved name, before typing and again right before sending;
//   - a draft already in the message box is never touched; nothing is sent;
//   - the text in the box must equal the approved text exactly, or the box is cleared and nothing is sent;
//   - success is claimed only when a new outgoing bubble with that text appears.
// The decision logic (`send`) works on a small `dom` adapter so tests can run it in Node with a fake page.
// Wrapped in a function so injecting it twice does not redeclare anything.
(function (root) {
  const clean = (text) => String(text || "").replace(/[\s ​]+/g, " ").trim();

  // For comparing names: lower case, letters and digits only ("Mom ❤️" -> "mom").
  const norm = (text) =>
    clean(text)
      .toLowerCase()
      .normalize("NFKD")
      .replace(/[̀-ͯ]/g, "")
      .replace(/[^\p{L}\p{N}]+/gu, " ")
      .trim();

  // Every spoken word is a whole word of the title ("rishi" matches "Rishi Upadhyay", not "Rishikesh trip").
  function wordsMatch(title, wanted) {
    const words = norm(title).split(" ").filter(Boolean);
    const spoken = norm(wanted).split(" ").filter(Boolean);
    return spoken.length > 0 && spoken.every((word) => words.includes(word));
  }

  function titleMatches(title, wanted) {
    return !!norm(wanted) && (norm(title) === norm(wanted) || wordsMatch(title, wanted));
  }

  // Which chat in the search results is the approved one: one exact match, else one whole-word match.
  function pickChat(titles, wanted, app) {
    // The same chat can be listed twice (under Chats and under Contacts), so equal titles count once. Two different
    // contacts saved under the very same name cannot be told apart here (D120 limit).
    const distinct = Array.from(new Set(titles.map(clean).filter(Boolean)));
    const exact = distinct.filter((title) => norm(title) === norm(wanted));
    const loose = exact.length ? exact : distinct.filter((title) => wordsMatch(title, wanted));
    if (loose.length === 1) return { title: loose[0] };
    if (loose.length > 1) {
      return { error: `more than one chat matches "${wanted}": ${loose.slice(0, 4).join(", ")}. Say the full name.` };
    }
    return { error: `no chat named "${wanted}" was found in ${app || "WhatsApp"}.` };
  }

  // Open the chat named `chat` (search, one match, click, wait for its header). {title} or {error}. Shared by send and
  // open (D144); the chat already open is used as it is. Telegram (D154) reuses all of this: its page adapter sets
  // `appName` and the messages above name it.
  async function openByName(dom, chat) {
    let title = clean(dom.openTitle());
    if (!(title && norm(title) === norm(chat))) {
      const titles = await dom.search(chat);
      const pick = pickChat(titles, chat, dom.appName);
      if (pick.error) return { error: pick.error };
      if (!dom.openChat(pick.title)) return { error: `could not open the chat "${pick.title}".` };
      title = "";
      for (let waited = 0; waited < 4000 && title !== pick.title; waited += 200) {
        await dom.sleep(200);
        title = clean(dom.openTitle());
      }
      if (title !== pick.title) return { error: `the chat that opened was "${title || "none"}", not "${pick.title}".` };
    }
    if (!titleMatches(title, chat)) return { error: `the open chat "${title}" does not match "${chat}".` };
    return { title };
  }

  // The owner asked to open a chat (D144): open it and nothing else. Its messages show as read to the sender.
  async function open(dom, chat) {
    if (!clean(chat)) return { opened: false, reason: "no chat was named." };
    if (!dom.signedIn()) return { opened: false, reason: `${dom.appName || "WhatsApp"} Web is not signed in yet, or is still loading.` };
    const found = await openByName(dom, chat);
    if (found.error) return { opened: false, reason: found.error };
    return { opened: true, chat: found.title };
  }

  const refuse = (reason, extra) => Object.assign({ sent: false, reason }, extra || {});

  async function send(dom, chat, text) {
    const wanted = clean(text);
    if (!clean(chat)) return refuse("no chat was named.");
    if (!wanted) return refuse("the message is empty.");
    if (!dom.signedIn()) return refuse(`${dom.appName || "WhatsApp"} Web is not signed in yet, or is still loading.`);

    const found = await openByName(dom, chat);
    if (found.error) return refuse(found.error);
    const title = found.title;

    if (clean(dom.boxText())) return refuse(`the message box in "${title}" already has a draft; I left it alone.`, { chat: title });
    if (!dom.typeText(wanted)) return refuse("could not find the message box.", { chat: title });
    await dom.sleep(300);
    const typed = clean(dom.boxText());
    if (typed !== wanted) {
      dom.clearBox();
      return refuse("the text in the box did not match the approved text, so I cleared it.", { chat: title });
    }
    if (clean(dom.openTitle()) !== title) {
      dom.clearBox();
      return refuse("the open chat changed before sending.", { chat: title });
    }

    const before = dom.lastOutgoing();
    if (!dom.pressSend()) {
      dom.clearBox();
      return refuse("could not find the send button.", { chat: title });
    }
    for (let waited = 0; waited < 6000; waited += 250) {
      await dom.sleep(250);
      const after = dom.lastOutgoing();
      if (after && after.node !== (before && before.node) && clean(after.text) === wanted) {
        return { sent: true, chat: title, text: wanted };
      }
    }
    return { sent: "unconfirmed", chat: title, text: wanted };
  }

  // ---- the real page (WhatsApp Web's DOM; if sending breaks, these selectors are the place to look) ----

  function pageDom(doc) {
    const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
    const visible = (el) => !!(el && el.getClientRects().length);

    // Text of an editable box or a bubble, with emoji (drawn as <img alt="😀">) kept.
    const textOf = (el) => {
      if (!el) return "";
      let out = "";
      const walk = (node) => {
        if (node.nodeType === 3) out += node.nodeValue;
        else if (node.nodeName === "IMG") out += node.getAttribute("alt") || "";
        else if (node.nodeName === "BR") out += "\n";
        else node.childNodes.forEach(walk);
        if (node.nodeType === 1 && node !== el && /^(P|DIV)$/.test(node.nodeName)) out += "\n";
      };
      walk(el);
      return out;
    };

    const searchBox = () =>
      Array.from(
        doc.querySelectorAll(
          '[aria-label="Search input textbox"], #side [contenteditable="true"], #side input[type="text"], #side input[role="textbox"]'
        )
      ).find((el) => visible(el) && !el.closest("#main"));
    const composeBox = () => doc.querySelector('#main footer [contenteditable="true"]');
    // Chat rows in the left column, the visible ones only (D151): while searching, WhatsApp shows the results over the
    // normal list, and clicking the hidden copy of a chat underneath opened nothing.
    const rows = () =>
      Array.from(doc.querySelectorAll('#side [role="listitem"], #side [role="row"], #pane-side [role="listitem"], #pane-side [role="row"]'))
        .filter((row, index, all) => all.indexOf(row) === index && !row.closest("#main"))
        .filter((row) => {
          const box = row.getBoundingClientRect();
          return box.height > 0 && box.bottom > 0 && box.top < (window.innerHeight || 2000);
        });
    const rowTitle = (row) => {
      const span = row.querySelector("span[title]");
      return span ? clean(span.getAttribute("title")) : "";
    };

    function replaceText(el, text) {
      el.focus();
      if (el.tagName === "INPUT") {
        const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set;
        setter.call(el, text);
        el.dispatchEvent(new Event("input", { bubbles: true }));
        return;
      }
      doc.execCommand("selectAll", false, null);
      if (text) doc.execCommand("insertText", false, text);
      else doc.execCommand("delete", false, null);
    }

    function click(el) {
      // Like a real mouse (D151): at the element's centre, on whatever is actually on top there, with pointer events
      // first (WhatsApp's list reacts to pointer and mouse down, not only to "click").
      const box = el.getBoundingClientRect();
      const x = box.left + Math.min(box.width / 2, 120);
      const y = box.top + box.height / 2;
      const hit = (doc.elementFromPoint && doc.elementFromPoint(x, y)) || el;
      const target = el.contains(hit) || hit.contains(el) ? hit : el;
      const at = { bubbles: true, cancelable: true, view: window, clientX: x, clientY: y, button: 0, buttons: 1 };
      const Pointer = typeof PointerEvent === "function" ? PointerEvent : MouseEvent;
      target.dispatchEvent(new Pointer("pointerover", at));
      target.dispatchEvent(new Pointer("pointerdown", { ...at, pointerType: "mouse", isPrimary: true }));
      target.dispatchEvent(new MouseEvent("mousedown", at));
      target.dispatchEvent(new Pointer("pointerup", { ...at, buttons: 0, pointerType: "mouse", isPrimary: true }));
      target.dispatchEvent(new MouseEvent("mouseup", { ...at, buttons: 0 }));
      target.dispatchEvent(new MouseEvent("click", { ...at, buttons: 0 }));
    }

    return {
      sleep,
      signedIn: () => !!doc.querySelector("#pane-side"),
      openTitle() {
        const header = doc.querySelector("#main header span[title], #main header span[dir='auto']");
        return header ? clean(header.getAttribute("title") || header.textContent) : "";
      },
      async search(name) {
        const box = searchBox();
        if (!box) return [];
        replaceText(box, name);
        // Wait until the results stop changing (at least 0.8 s, at most 4 s).
        let last = "";
        let steady = 0;
        for (let waited = 0; waited < 4000; waited += 250) {
          await sleep(250);
          const now = rows().map(rowTitle).join("\n");
          steady = now === last ? steady + 1 : 0;
          last = now;
          if (waited >= 750 && steady >= 2) break;
        }
        return rows().map(rowTitle).filter(Boolean);
      },
      openChat(title) {
        const row = rows().find((item) => rowTitle(item) === title);
        if (!row) return false;
        click(row.querySelector('[role="gridcell"]') || row);
        return true;
      },
      boxText: () => textOf(composeBox()),
      typeText(text) {
        const box = composeBox();
        if (!box) return false;
        box.focus();
        doc.execCommand("insertText", false, text);
        if (!clean(textOf(box))) {
          // Some versions take a paste more readily than insertText.
          const data = new DataTransfer();
          data.setData("text/plain", text);
          box.dispatchEvent(new ClipboardEvent("paste", { clipboardData: data, bubbles: true, cancelable: true }));
        }
        return true;
      },
      clearBox() {
        const box = composeBox();
        if (box) replaceText(box, "");
      },
      pressSend() {
        const icon = doc.querySelector(
          '#main footer button[aria-label="Send"], #main footer [data-icon="send"], #main footer [data-icon="wds-ic-send-filled"]'
        );
        const button = icon ? icon.closest("button") || icon : null;
        if (!button) return false;
        click(button);
        return true;
      },
      lastOutgoing() {
        const bubbles = doc.querySelectorAll("#main .message-out");
        const node = bubbles.length ? bubbles[bubbles.length - 1] : null;
        if (!node) return null;
        const body = node.querySelector(".selectable-text") || node.querySelector("[data-pre-plain-text]") || node;
        return { node, text: textOf(body) };
      },
    };
  }

  const api = { clean, norm, wordsMatch, titleMatches, pickChat, send, open, pageDom };
  root.jarvisWhatsApp = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})(typeof globalThis !== "undefined" ? globalThis : self);
