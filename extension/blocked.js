// The page a blocked site turns into while Focus mode runs (Roadmap 3.20, D156).
// MV3 extension pages may not run inline scripts, so this is its own file. Everything shown is set with textContent.
// The address carries ?site=reddit.com&until=<epoch ms>[&moved=1]; the countdown works without it too, from the
// session the extension keeps in storage.

(function () {
  const SITE = /^(?=.{4,100}$)[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?(\.[a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?)+$/;
  const params = new URLSearchParams(location.search);
  const asked = (params.get("site") || "").toLowerCase();
  const site = SITE.test(asked) && !/^[0-9.]+$/.test(asked) ? asked : ""; // never an address
  const moved = params.get("moved") === "1"; // Jarvis switched this tab itself: not a visit to count
  let until = Number(params.get("until")) || 0;

  const el = (id) => document.getElementById(id);
  if (site) el("site").textContent = site;

  function clock(ms) {
    const total = Math.max(0, Math.round(ms / 1000));
    const h = Math.floor(total / 3600);
    const m = Math.floor((total % 3600) / 60);
    const s = total % 60;
    const two = (n) => String(n).padStart(2, "0");
    return h ? `${h}:${two(m)}:${two(s)}` : `${two(m)}:${two(s)}`;
  }

  function show() {
    if (!until) return;
    const left = until - Date.now();
    if (left <= 0) {
      el("why").textContent = "was blocked while you focused.";
      el("left").textContent = "";
      el("until").textContent = "";
      el("hint").hidden = true;
      el("done").hidden = false;
      if (site) el("back").href = `https://${site}/`;
      else el("back").hidden = true;
      return;
    }
    el("left").textContent = clock(left);
    el("until").textContent = `Focus ends at ${new Date(until).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}.`;
  }

  function begin() {
    show();
    setInterval(show, 1000);
  }

  if (!moved && site) {
    try {
      const sent = chrome.runtime.sendMessage({ type: "focus_hit", site });
      if (sent && sent.catch) sent.catch(() => {});
    } catch (error) {}
  }

  if (until) {
    begin();
  } else {
    try {
      chrome.storage.local.get("jarvisFocus", (stored) => {
        const state = stored && stored.jarvisFocus;
        until = state && Number(state.until) ? Number(state.until) : 0;
        begin();
      });
    } catch (error) {}
  }
})();
