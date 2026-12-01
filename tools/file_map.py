# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L34-37 def _short
# L40 --- Python ---
# L45-63 def _python_entries
# L66-81 def map_python
# L84 --- JavaScript ---
# L89-112 def map_javascript
# L115 --- Markdown ---
# L120-142 def map_markdown
# L145-162 def main
# ==== END FILE MAP ====
"""Write a short map at the top of each source file: what is where, with line numbers.

Run it after editing (from D:\\JARVIS):  .venv\\Scripts\\python.exe tools\\file_map.py
It rewrites only the block between the FILE MAP markers, so it is safe to run any time. Reading the map first means
a reader (you, or Claude) can jump to the right lines instead of reading a whole file.

Python files list classes, methods and functions with their line ranges and the first line of their docstring.
JavaScript files list functions and "// ---" sections. Markdown files list their headings.
"""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MIN_LINES = 60  # smaller files are quick to read whole
SUMMARY = 72  # characters of each summary


def _short(text: str | None) -> str:
    line = (text or "").strip().splitlines()[0] if (text or "").strip() else ""
    line = line if len(line) <= SUMMARY else line[: SUMMARY - 1].rstrip() + "…"
    return line.replace("{", "{{").replace("}", "}}")  # labels go through str.format


# --- Python ---------------------------------------------------------------------------------------------------------

PY_START, PY_END = "# ==== FILE MAP (python tools/file_map.py refreshes it) ====", "# ==== END FILE MAP ===="


def _python_entries(source: str, with_methods: bool) -> list[tuple[int, str]]:
    tree = ast.parse(source)
    entries: list[tuple[int, str]] = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            kind = "class" if isinstance(node, ast.ClassDef) else "def"
            doc = _short(ast.get_docstring(node))
            entries.append((node.lineno, f"L{{a}}-{{b}} {kind} {node.name}" + (f": {doc}" if doc else ""), node.end_lineno))
            if isinstance(node, ast.ClassDef) and with_methods:
                for item in node.body:
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        doc = _short(ast.get_docstring(item))
                        entries.append((item.lineno, f"  L{{a}}-{{b}} {item.name}" + (f": {doc}" if doc else ""), item.end_lineno))
    for number, line in enumerate(source.splitlines(), 1):  # "# --- section ---" comments
        match = re.match(r"^\s{0,4}# --- (.+?) -*$", line)
        if match:
            entries.append((number, f"L{{a}} --- {match.group(1).strip()} ---", number))
    entries.sort(key=lambda entry: entry[0])
    return entries


def map_python(path: Path) -> bool:
    text = path.read_text(encoding="utf-8-sig")
    body = re.sub(rf"\A{re.escape(PY_START)}\n.*?{re.escape(PY_END)}\n", "", text, flags=re.S)
    if len(body.splitlines()) < MIN_LINES:
        return False
    entries = _python_entries(body, with_methods="tests" not in path.parts)
    if not entries:
        return False
    offset = len(entries) + 2  # the header's own lines
    lines = [PY_START] + [
        "# " + label.format(a=start + offset, b=end + offset) for start, label, end in entries
    ] + [PY_END]
    new = "\n".join(lines) + "\n" + body
    if new != text:
        path.write_text(new, encoding="utf-8")
    return True


# --- JavaScript -----------------------------------------------------------------------------------------------------

JS_START, JS_END = "// ==== FILE MAP (python tools/file_map.py refreshes it) ====", "// ==== END FILE MAP ===="


def map_javascript(path: Path) -> bool:
    text = path.read_text(encoding="utf-8-sig")
    body = re.sub(rf"\A{re.escape(JS_START)}\n.*?{re.escape(JS_END)}\n", "", text, flags=re.S)
    source = body.splitlines()
    if len(source) < MIN_LINES:
        return False
    entries = []
    for index, line in enumerate(source):
        function = re.match(r"^(?:async\s+)?function\s+(\w+)", line)
        section = re.match(r"^// --- (.+?) -*$", line)
        if function:
            comment = source[index - 1].strip() if index and source[index - 1].strip().startswith("//") else ""
            doc = _short(comment.lstrip("/ "))
            entries.append((index + 1, f"L{{a}} function {function.group(1)}" + (f": {doc}" if doc else "")))
        elif section:
            entries.append((index + 1, f"L{{a}} --- {section.group(1).strip()} ---"))
    if not entries:
        return False
    offset = len(entries) + 2
    lines = [JS_START] + ["// " + label.format(a=start + offset) for start, label in entries] + [JS_END]
    new = "\n".join(lines) + "\n" + body
    if new != text:
        path.write_text(new, encoding="utf-8")
    return True


# --- Markdown -------------------------------------------------------------------------------------------------------

MD_START, MD_END = "<!-- FILE MAP (python tools/file_map.py refreshes it)", "END FILE MAP -->"


def map_markdown(path: Path) -> bool:
    text = path.read_text(encoding="utf-8-sig")
    body = re.sub(rf"\A{re.escape(MD_START)}\n.*?{re.escape(MD_END)}\n", "", text, flags=re.S)
    source = body.splitlines()
    if len(source) < MIN_LINES:
        return False
    entries = []
    fence = False
    for index, line in enumerate(source):
        if line.startswith("```"):
            fence = not fence
        heading = None if fence else re.match(r"^(#{2,3}) (.+)$", line)
        if heading:
            indent = "  " if len(heading.group(1)) == 3 else ""
            entries.append((index + 1, f"{indent}L{{a}} {_short(heading.group(2))}"))
    if not entries:
        return False
    offset = len(entries) + 2
    lines = [MD_START] + [label.format(a=start + offset) for start, label in entries] + [MD_END]
    new = "\n".join(lines) + "\n" + body
    if new != text:
        path.write_text(new, encoding="utf-8")
    return True


def main() -> None:
    targets = sorted(
        [*ROOT.glob("jarvis/**/*.py"), *ROOT.glob("*.py"), *ROOT.glob("tests/*.py"), *ROOT.glob("tools/*.py")]
    )
    done = []
    for path in targets:
        if map_python(path):
            done.append(path)
    for path in sorted(ROOT.glob("jarvis/web/static/*.js")):
        if map_javascript(path):
            done.append(path)
    for path in sorted(ROOT.glob("docs/*.md")):
        if map_markdown(path):
            done.append(path)
    for path in done:
        print("mapped", path.relative_to(ROOT))
    if "--check" in sys.argv:
        print(f"{len(done)} files have maps")


if __name__ == "__main__":
    main()
