# Jarvis Chrome extension

Lets Jarvis (running on this PC at 127.0.0.1:8765) work in your own signed-in Chrome: skip YouTube ads, scroll, read the page, list and switch tabs, open the Nth search result, query and seek the YouTube player, find text on a page. It cannot click arbitrary things, type into fields or submit forms.

## Install

1. Run `D:\JARVIS\.venv\Scripts\python.exe tools\setup_extension.py` once. It creates the secret token (`~\.jarvis\extension_token.txt`) and writes `extension\config.js`.
2. Open `chrome://extensions`, switch on **Developer mode** (top right).
3. Click **Load unpacked** and pick `D:\JARVIS\extension`.
4. Start Jarvis. The extension connects by itself (and reconnects whenever Jarvis restarts).

## After changes

- Edited `background.js` or `manifest.json`: go to `chrome://extensions` and click the reload arrow on the Jarvis card. Since D144 a running extension can also be reloaded from Jarvis: `BRIDGE.call("reload_extension")` (or `.venv\Scripts\python.exe toolseload_extension.py`).
- Re-ran `setup_extension.py` or deleted the token: reload the extension too (it reads `config.js` at start).
- To check it is alive: on the Jarvis card click **service worker** to see its console; a failed connection just retries (1, 2, 5, then every 10 s).

`config.js` holds the token and is not committed (listed in `.gitignore`).
