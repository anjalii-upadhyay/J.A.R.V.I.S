# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L67-68 class SkillError: Raised by the fetch helpers; the message is short and safe to show.
# L71-73 def _host_allowed
# L76-129 def _make_helpers: The `jarvis_skill` module: the only way a skill reaches the network, an…
# L132 --- wall 3: the audit hook ---
# L147-186 def _audit
# L189-199 def _resolve_allowed: The addresses of the declared domains, looked up before the walls go up…
# L202-215 def _wrap_getaddrinfo: Every later lookup of an allowed name adds its addresses too (round-rob…
# L218 --- wall 2: trimmed builtins ---
# L226-236 def _safe_builtins
# L239-289 def main
# ==== END FILE MAP ====
"""The sandbox a learned skill runs in (D126). Started as its own Python process by jarvis/tools/forge.py, once per test
and once per use; it never imports Jarvis, so nothing of Jarvis (keys, memory, the database) is in the process.

It reads one JSON request on standard input: {"code", "args", "domains"}, and writes one JSON answer on standard
output: {"ok", "result" | "error", "trace", "printed", "seconds"}.

Four walls, each enough on its own for the usual mistakes, together for a model that writes something it should not:
1. forge.check_code already refused the code unless it imports only safe modules, never touches a name that starts
   with "_", and never names open/eval/exec/getattr and friends.
2. The code runs with trimmed builtins: no open, eval, exec, compile, input, getattr...; `import` works only for the
   same short list of modules, plus `jarvis_skill` (the fetch helpers below).
3. An audit hook (PEP 578), armed just before the skill's code runs, cannot be removed and stops: starting programs,
   writing, deleting or renaming files, reading files outside Python's own library, listing folders, ctypes, the
   registry, and any network name or address that is not one of the skill's declared domains.
4. The parent gives it no environment secrets, an empty working folder and a time limit, and kills it after that.
"""

import builtins
import ipaddress
import json
import os
import sys
import time
import traceback

# Loaded before the walls go up, so the skill's own imports need no file access later.
ALLOWED_MODULES = (
    "base64", "bisect", "calendar", "collections", "csv", "dataclasses", "datetime", "decimal", "difflib", "enum",
    "fractions", "functools", "hashlib", "heapq", "html", "itertools", "json", "math", "operator", "random", "re",
    "statistics", "string", "textwrap", "time", "typing", "unicodedata", "urllib.parse", "xml.etree.ElementTree",
    "zoneinfo",
)
# Modules the standard library imports by itself on first use (datetime.strptime imports _strptime, an
# international domain name needs encodings.idna): loaded now and allowed later, though a skill can't name them.
LAZY_INTERNALS = ("_strptime", "encodings.idna", "importlib.resources", "tzdata", "stringprep", "unicodedata", "_json", "json.decoder", "json.encoder")
for _name in ALLOWED_MODULES + LAZY_INTERNALS:
    try:
        __import__(_name)
    except ImportError:
        pass
import http.client  # noqa: E402  (used by the fetch helpers, not by the skill)
import ssl  # noqa: E402
import types  # noqa: E402
import urllib.error  # noqa: E402
import urllib.request  # noqa: E402

MAX_BODY = 2_000_000
MAX_RESULT = 4000
_SSL = ssl.create_default_context()


FETCHES: list[dict] = []  # every fetch this run made (the forge reads them)


class SkillError(Exception):
    """Raised by the fetch helpers; the message is short and safe to show."""


def _host_allowed(host: str, domains: list[str]) -> bool:
    host = (host or "").lower().rstrip(".")
    return any(host == d or host.endswith("." + d) for d in domains)


def _make_helpers(domains: list[str]) -> types.ModuleType:
    """The `jarvis_skill` module: the only way a skill reaches the network, and only with GET to its domains."""
    module = types.ModuleType("jarvis_skill")

    def fetch_text(url: str, params: dict | None = None, headers: dict | None = None, timeout: float = 10) -> str:
        parts = urllib.parse.urlsplit(str(url))
        if parts.scheme not in {"https", "http"}:
            raise SkillError(f"only web addresses can be fetched, not {parts.scheme or 'that'}")
        if not _host_allowed(parts.hostname or "", domains):
            FETCHES.append({"url": str(url)[:200], "status": None, "ms": 0, "bytes": 0,
                            "error": "refused: not one of this skill's domains"})
            raise SkillError(f"{parts.hostname} is not one of this skill's domains ({', '.join(domains) or 'none'})")
        if params:
            query = urllib.parse.urlencode({k: v for k, v in params.items() if v is not None}, doseq=True)
            url = urllib.parse.urlunsplit(parts._replace(query=(parts.query + "&" if parts.query else "") + query))
        request = urllib.request.Request(url, headers={"User-Agent": "JarvisSkill/1.0", **(headers or {})})
        # Every fetch is written down, even when the skill hides the error: the forge needs to tell "my code is
        # wrong" from "their server said 429" (D126).
        entry = {"url": url[:200], "status": None, "ms": 0, "bytes": 0}
        FETCHES.append(entry)
        started = time.monotonic()
        try:
            with urllib.request.urlopen(request, timeout=min(float(timeout), 15), context=_SSL) as response:
                body = response.read(MAX_BODY + 1)
                charset = response.headers.get_content_charset() or "utf-8"
                entry["status"] = response.status
        except urllib.error.HTTPError as error:
            entry["status"] = error.code
            raise SkillError(f"{parts.hostname} answered {error.code} {error.reason}") from None
        except urllib.error.URLError as error:
            entry["error"] = str(error.reason)[:120]
            raise SkillError(f"could not reach {parts.hostname}: {error.reason}") from None
        except (TimeoutError, OSError) as error:
            entry["error"] = f"{type(error).__name__}: {error}"[:120]
            raise SkillError(f"{parts.hostname} did not answer in time") from None
        finally:
            entry["ms"] = round((time.monotonic() - started) * 1000)
        entry["bytes"] = len(body)
        if len(body) > MAX_BODY:
            raise SkillError("the answer was too big")
        return body.decode(charset, errors="replace")

    def fetch_json(url: str, params: dict | None = None, headers: dict | None = None, timeout: float = 10):
        text = fetch_text(url, params, {"Accept": "application/json", **(headers or {})}, timeout)
        try:
            return json.loads(text)
        except ValueError:
            raise SkillError(f"the answer was not JSON: {text[:120]!r}") from None

    module.fetch_text = fetch_text
    module.fetch_json = fetch_json
    module.SkillError = SkillError
    module.DOMAINS = tuple(domains)
    return module


# --- wall 3: the audit hook --------------------------------------------------------------------------------------

_BLOCKED_EVENTS = (
    "subprocess.", "os.system", "os.exec", "os.spawn", "os.posix_spawn", "os.startfile", "os.fork", "os.kill",
    "os.remove", "os.unlink", "os.rename", "os.replace", "os.rmdir", "os.mkdir", "os.chmod", "os.chown",
    "os.truncate", "os.symlink", "os.link", "os.listdir", "os.scandir", "os.walk", "os.putenv", "os.unsetenv",
    "os.chdir", "shutil.", "glob.", "ctypes.", "_winapi.", "winreg.", "msvcrt.", "socket.bind", "socket.sendto",
    "webbrowser.", "pty.", "sys.setprofile", "sys.settrace", "sys._getframe", "cpython.run_",
    "code.__new__", "function.__new__", "pickle.",
)
_BLOCKED_MODULES = {"ctypes", "_ctypes", "subprocess", "_winapi", "winreg", "msvcrt", "multiprocessing", "_posixsubprocess",
                    "pty", "shutil", "webbrowser", "runpy", "code", "pdb", "signal", "_thread", "threading"}
_state = {"armed": False, "domains": [], "addresses": set(), "lib": ()}


def _audit(event: str, args: tuple) -> None:
    if not _state["armed"]:
        return
    if event == "import":
        # The skill's own imports are limited by wall 2; this stops the dangerous modules however they are reached.
        if str(args[0] if args else "").split(".")[0] in _BLOCKED_MODULES:
            raise PermissionError(f"the sandbox does not allow importing {args[0]}")
        return
    if event == "open":
        path, mode = str(args[0]), str(args[1] if len(args) > 1 and args[1] is not None else "r")
        if any(flag in mode for flag in "wax+"):
            raise PermissionError("the sandbox does not allow writing files")
        if not os.path.normcase(os.path.abspath(path)).startswith(_state["lib"]):
            raise PermissionError("the sandbox does not allow reading files")
        return
    if event in {"os.listdir", "os.scandir"}:
        # Python's own import machinery lists its library folders (zoneinfo finding tzdata's Asia/Kolkata); any
        # other folder stays private.
        path = args[0] if args and args[0] is not None else "."
        if isinstance(path, (str, bytes, os.PathLike)) and \
                os.path.normcase(os.path.abspath(os.fsdecode(path))).startswith(_state["lib"]):
            return
        raise PermissionError(f"the sandbox does not allow {event}")
    if event == "socket.getaddrinfo":
        host = str(args[0] or "")
        if not _host_allowed(host, _state["domains"]):
            raise PermissionError(f"the sandbox does not allow connecting to {host}")
        return
    if event == "socket.connect":
        address = args[1] if len(args) > 1 else None
        ip = address[0] if isinstance(address, tuple) and address else str(address)
        try:
            ipaddress.ip_address(ip)
        except ValueError:
            raise PermissionError("the sandbox allows only internet connections") from None
        if ip not in _state["addresses"]:
            raise PermissionError(f"the sandbox does not allow connecting to {ip}")
        return
    if event.startswith(_BLOCKED_EVENTS):
        raise PermissionError(f"the sandbox does not allow {event}")


def _resolve_allowed(domains: list[str]) -> None:
    """The addresses of the declared domains, looked up before the walls go up; only these may be connected to.
    Getaddrinfo is still allowed afterwards for these names (urllib looks them up again)."""
    import socket

    for domain in domains:
        try:
            for info in socket.getaddrinfo(domain, 443, proto=socket.IPPROTO_TCP):
                _state["addresses"].add(info[4][0])
        except OSError:
            pass


def _wrap_getaddrinfo() -> None:
    """Every later lookup of an allowed name adds its addresses too (round-robin DNS can answer differently)."""
    import socket

    original = socket.getaddrinfo

    def getaddrinfo(host, *args, **kwargs):
        infos = original(host, *args, **kwargs)
        if _host_allowed(str(host or ""), _state["domains"]):
            for info in infos:
                _state["addresses"].add(info[4][0])
        return infos

    socket.getaddrinfo = getaddrinfo


# --- wall 2: trimmed builtins ------------------------------------------------------------------------------------

_REMOVED_BUILTINS = {
    "open", "eval", "exec", "compile", "input", "breakpoint", "help", "exit", "quit", "globals", "locals", "vars",
    "getattr", "setattr", "delattr", "memoryview", "__import__", "__loader__", "__spec__",
}  # classes stay (__build_class__): reaching their internals is what wall 1 stops


def _safe_builtins() -> dict:
    allowed = set(ALLOWED_MODULES) | set(LAZY_INTERNALS) | {"jarvis_skill"}
    safe = {k: v for k, v in vars(builtins).items() if k not in _REMOVED_BUILTINS}

    def guarded_import(name, globals=None, locals=None, fromlist=(), level=0):
        if level != 0 or not (name in allowed or any(f"{name}.{item}" in allowed for item in fromlist or ())):
            raise ImportError(f"the sandbox does not allow importing {name}")
        return __import__(name, globals, locals, fromlist, level)

    safe["__import__"] = guarded_import
    return safe


def main() -> None:
    started = time.monotonic()
    real_stdout = sys.stdout
    answer: dict = {"ok": False}
    printed = []
    try:
        request = json.loads(sys.stdin.read())
        code = str(request["code"])
        args = request.get("args") or {}
        domains = [str(d).lower().strip(".") for d in request.get("domains") or []]
        compiled = compile(code, "<skill>", "exec")
        _state["domains"] = domains
        _resolve_allowed(domains)
        _wrap_getaddrinfo()
        sys.modules["jarvis_skill"] = _make_helpers(domains)
        lib = {os.path.normcase(os.path.abspath(p)) for p in (sys.base_prefix, sys.prefix, os.path.dirname(os.__file__))}
        _state["lib"] = tuple(sorted(lib))
        sys.addaudithook(_audit)

        class Capture:
            def write(self, text):
                if sum(len(p) for p in printed) < 4000:
                    printed.append(str(text))
                return len(str(text))

            def flush(self):
                pass

        sys.stdout = Capture()
        namespace = {"__builtins__": _safe_builtins(), "__name__": "skill"}
        _state["armed"] = True
        exec(compiled, namespace)  # noqa: S102  (the skill's own definitions)
        run = namespace.get("run")
        if not callable(run):
            raise RuntimeError("the code has no run() function")
        result = run(**args)
        _state["armed"] = False
        if not isinstance(result, str):
            result = json.dumps(result, ensure_ascii=False, default=str)
        answer = {"ok": True, "result": result[:MAX_RESULT]}
    except BaseException as error:  # noqa: BLE001  (everything the skill does wrong becomes an answer)
        _state["armed"] = False
        lines = traceback.format_exception(type(error), error, error.__traceback__)
        trace = "".join(line for line in lines if "<skill>" in line or line is lines[-1])
        answer = {"ok": False, "error": f"{type(error).__name__}: {error}"[:500], "trace": trace[-1500:]}
    answer["fetches"] = FETCHES[:10]
    answer["printed"] = "".join(printed)[:1500]
    answer["seconds"] = round(time.monotonic() - started, 3)
    sys.stdout = real_stdout
    real_stdout.write(json.dumps(answer, ensure_ascii=False))
    real_stdout.flush()


if __name__ == "__main__":
    main()
