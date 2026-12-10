// Jarvis: Telegram Web page adapter (Roadmap 3.18, D154).
//
// Telegram reuses all of the sending logic in whatsapp_send.js (find the chat by name, one match only, check the
// title before and after typing, never touch a draft, claim success only when the new bubble appears). This file only
// knows what Telegram Web's page looks like. background.js injects whatsapp_send.js first, then this file, then calls
//   self.jarvisWhatsApp.send(self.jarvisTelegram.pageDom(document), chat, text)   (or .open for "open X's chat").
//
// The selectors cover Telegram Web K (web.telegram.org/k/) first and Web A (/a/) as a fallback, written from the
// pages' public structure and NOT yet checked against my own signed-in Telegram (D154): if sending or reading breaks,
// the selectors below are the place to look. The safety checks do not depend on them: a wrong selector means "I
// couldn't find the box" and nothing is sent.
(function (root) {
  const clean = (text) => String(text || "").replace(/[\s ​]+/g, " ").trim();

  const FIRST_VISIBLE = (doc, selector) =>
    Array.from(doc.querySelectorAll(selector)).find((el) => el.getClientRects().length) || null;

  function pageDom(doc) {
    const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

    // Text of an editable box or a bubble; emoji drawn as images keep their alt text.
    const textOf = (el) => {
      if (!el) return "";
      let out = "";
      const walk = (node) => {
        if (node.nodeType === 3) out += node.nodeValue;
        else if (node.nodeName === "IMG") out += node.getAttribute("alt") || "";
        else if (node.nodeName === "BR") out += "\n";
        else node.childNodes.forEach(walk);
      };
      walk(el);
      return out;
    };

    const searchBox = () =>
      FIRST_VISIBLE(doc, '#column-left input.input-search-input, #column-left .input-search input, #telegram-search-input, #LeftColumn input[type="text"]');
    const composeBox = () =>
      FIRST_VISIBLE(doc, '.chat-input .input-message-input[contenteditable="true"], #editable-message-text, .composer-wrapper [contenteditable="true"]');
    // Chat rows in the left column that can be seen now (the search results replace the list while searching).
    const rows = () =>
      Array.from(doc.querySelectorAll("#column-left .chatlist-chat, #LeftColumn .ListItem.chat-item-clickable, #LeftColumn .Chat"))
        .filter((row, index, all) => all.indexOf(row) === index)
        .filter((row) => {
          const box = row.getBoundingClientRect();
          return box.height > 0 && box.bottom > 0 && box.top < (window.innerHeight || 2000);
        });
    const rowTitle = (row) => {
      const title = row.querySelector(".peer-title, .fullName, .title h3, h3");
      return title ? clean(title.textContent) : "";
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
      // Like a real mouse (the same lesson as WhatsApp, D151): at the element's centre, pointer events first.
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
      appName: "Telegram",
      sleep,
      signedIn: () => !!doc.querySelector("#column-left .chatlist-container, #column-left .chatlist, #LeftColumn .chat-list"),
      openTitle() {
        const header = doc.querySelector("#column-center .chat-info .peer-title, .chat-info .peer-title, .MiddleHeader .fullName, .MiddleHeader h3");
        return header ? clean(header.textContent) : "";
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
        click(row);
        return true;
      },
      boxText: () => textOf(composeBox()),
      typeText(text) {
        const box = composeBox();
        if (!box) return false;
        box.focus();
        doc.execCommand("insertText", false, text);
        if (!clean(textOf(box))) {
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
        const button = FIRST_VISIBLE(doc, '.chat-input .btn-send, button.btn-send, .composer-wrapper button.send, button[aria-label="Send Message"]');
        if (!button) return false;
        click(button);
        return true;
      },
      lastOutgoing() {
        const bubbles = doc.querySelectorAll(".bubbles .bubble.is-out, #MiddleColumn .Message.own");
        const node = bubbles.length ? bubbles[bubbles.length - 1] : null;
        if (!node) return null;
        const body = node.querySelector(".message, .text-content") || node;
        const copy = body.cloneNode(true);
        copy.querySelectorAll(".time, .reactions, .inner, .MessageMeta, .message-time").forEach((el) => el.remove());
        return { node, text: textOf(copy) };
      },
    };
  }

  const api = { pageDom };
  root.jarvisTelegram = api;
  if (typeof module !== "undefined" && module.exports) module.exports = api;
})(typeof globalThis !== "undefined" ? globalThis : self);
