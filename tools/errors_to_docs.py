# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L31-39 def read_lines
# L42-45 def normalise
# L48-62 def digest
# L65-73 def main
# ==== END FILE MAP ====
r"""Write today's errors into docs/troubleshooting.md as a dated digest (run it each session, or any time).

    .venv\Scripts\python.exe tools\errors_to_docs.py [YYYY-MM-DD]

Reads ~/.jarvis/logs (errors-DATE.log if it exists, else the full jarvis-DATE.log), groups identical errors (numbers,
ids and addresses ignored) with how often and when they happened, and replaces that day's "Error digest" section in
the troubleshooting file. Secret-looking text is hidden. Add the cause and fix next to an entry by hand.
"""

import re
import sys
from collections import OrderedDict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from jarvis.core.secrets import redact  # noqa: E402

LOGS = Path.home() / ".jarvis" / "logs"
ERRORS = re.compile(r"Traceback|Exception|Error|failed|unavailable|could not|couldn't|refused|429|50[0-9] ", re.IGNORECASE)
NOISE = re.compile(r"DEBUG|ConnectionAbortedError|WinError 10053|GET /|ignored a voice|\(asleep\) heard|Jarvis guest|started by the launcher")


def read_lines(day: str) -> list[str]:
    path = LOGS / f"errors-{day}.log"
    if path.exists():
        return path.read_text(encoding="utf-8", errors="replace").splitlines()
    path = LOGS / f"jarvis-{day}.log"
    if not path.exists():
        return []
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    return [line for line in lines if ERRORS.search(line) and not NOISE.search(line)]


def normalise(line: str) -> str:
    line = re.sub(r"^\d\d:\d\d:\d\d ", "", line)
    line = re.sub(r"https?://\S+|org_\w+|[0-9a-f]{8,}|\d+(\.\d+)?", "#", line)
    return line.strip()[:220]


def digest(day: str) -> str:
    groups: OrderedDict[str, list] = OrderedDict()
    for line in read_lines(day):
        key = normalise(line)
        when = line[:8] if re.match(r"^\d\d:\d\d:\d\d ", line) else ""
        entry = groups.setdefault(key, [0, when, when, redact(line)[:260]])
        entry[0] += 1
        entry[2] = when or entry[2]
    if not groups:
        return f"### Error digest {day}\n- No errors found in the logs.\n"
    rows = [f"### Error digest {day}", f"- {sum(g[0] for g in groups.values())} error lines, {len(groups)} distinct. Cause and fix: add by hand."]
    for count, first, last, sample in sorted(groups.values(), key=lambda g: -g[0]):
        span = f"{first} to {last}" if first and first != last else first
        rows.append(f"  - x{count} {span}: `{sample}`")
    return "\n".join(rows).replace("\\n", "\n") + "\n"


def main() -> None:
    day = sys.argv[1] if len(sys.argv) > 1 else datetime.now().strftime("%Y-%m-%d")
    path = ROOT / "docs" / "troubleshooting.md"
    text = path.read_text(encoding="utf-8")
    section = digest(day).replace("\n", "\n")
    pattern = re.compile(rf"\n?### Error digest {re.escape(day)}\n.*?(?=\n### |\Z)", re.S)
    text = pattern.sub("", text).rstrip() + "\n\n" + section
    path.write_text(text, encoding="utf-8")
    print(section)


if __name__ == "__main__":
    main()
