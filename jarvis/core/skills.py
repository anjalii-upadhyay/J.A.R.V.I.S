# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L49-52 class SkillStep
# L56-63 class Skill
# L66-67 def builtin_dir
# L70-73 def user_dir
# L76-77 def slug
# L80-90 def _step
# L93-118 def parse: A skill from its markdown, or None when it has no name or no steps.
# L121-131 def to_markdown
# L134-149 def load_all: Every skill by its lower-case name: the built-in ones, then the owner's…
# L152-153 def _words
# L156-175 def find: A skill by its name as said: exact, then the one sharing most words wit…
# L178-184 def save
# ==== END FILE MAP ====
"""Skills for task mode (Roadmap 3.10 step a, D115): reusable jobs written as small markdown files.

A skill is only text for the language model plus a permission note per step. It can never make Jarvis ask less: a
step's level is the least approval anything it changes needs, and the real level of each action (D65, D66) still
applies on top (the higher one wins). Reading is always allowed.

Built-in skills live in jarvis/skills/*.md; the owner's own (and "save that as a skill") in ~/.jarvis/skills/*.md. An
own skill with the same name replaces the built-in one. The format:

    # Morning catch-up
    description: Today's agenda, important mail, Moodle work due and notes, in one short summary.

    ## Steps
    1. Agenda [level 0]: Read today's agenda with the agenda tool.
    2. Tests [level 2]: Start the project's tests with run_tests.

Optional lines under the title: `runner: coding-plan` hands the skill to the coding planner (D113) instead of the task
runner; `asks for: a project name` says what the owner has to name when starting it. Other lines are ignored, so a
skill cannot switch anything else on.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

MAX_STEPS = 10
MAX_TEXT = 1500
_STEP = re.compile(r"^\s*(?:\d+[.)]|[-*])\s+(.+)$")
_LEVEL = re.compile(r"\[\s*level\s*([0-9])\s*\]", re.I)


@dataclass
class SkillStep:
    title: str
    text: str
    level: int = 0


@dataclass
class Skill:
    name: str
    description: str = ""
    steps: list[SkillStep] = field(default_factory=list)
    runner: str = ""  # "" (the task runner) or "coding-plan"
    asks_for: str = ""  # what the owner names when starting it ("a project name")
    file: str = ""
    builtin: bool = False


def builtin_dir() -> Path:
    return Path(__file__).resolve().parents[1] / "skills"


def user_dir() -> Path:
    from jarvis.core import store

    return store.home() / "skills"


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "skill"


def _step(line: str) -> SkillStep:
    level_match = _LEVEL.search(line)
    level = min(2, int(level_match.group(1))) if level_match else 0
    line = _LEVEL.sub("", line).strip()
    title, colon, rest = line.partition(":")
    if colon and rest.strip() and len(title.strip()) <= 60:
        title, text = title.strip(), rest.strip()
    else:
        text = line
        title = " ".join(line.split()[:6])
    return SkillStep(title=title.strip(" *")[:80], text=text[:MAX_TEXT], level=level)


def parse(text: str, file: str = "", builtin: bool = False) -> Skill | None:
    """A skill from its markdown, or None when it has no name or no steps."""
    name, meta, steps, in_steps = "", {}, [], False
    for raw in text.splitlines():
        line = raw.rstrip()
        if not name and line.startswith("# "):
            name = line[2:].strip()
            continue
        if line.startswith("## "):
            in_steps = line[3:].strip().lower().startswith("step")
            continue
        if in_steps:
            match = _STEP.match(line)
            if match:
                steps.append(_step(match.group(1)))
            elif line.strip() and steps and raw[:1] in {" ", "\t"}:  # an indented line continues the step
                steps[-1].text = (steps[-1].text + " " + line.strip())[:MAX_TEXT]
            continue
        key, colon, value = line.partition(":")
        if name and colon and key.strip().lower() in {"description", "runner", "asks for"}:
            meta[key.strip().lower()] = value.strip()
    if not name or (not steps and meta.get("runner") != "coding-plan"):
        return None
    return Skill(name=name[:80], description=meta.get("description", "")[:300], steps=steps[:MAX_STEPS],
                 runner=meta.get("runner", "").lower(), asks_for=meta.get("asks for", "")[:100], file=file,
                 builtin=builtin)


def to_markdown(skill: Skill) -> str:
    lines = [f"# {skill.name}", f"description: {skill.description}"]
    if skill.runner:
        lines.append(f"runner: {skill.runner}")
    if skill.asks_for:
        lines.append(f"asks for: {skill.asks_for}")
    lines += ["", "## Steps"]
    for number, step in enumerate(skill.steps, 1):
        text = " ".join(step.text.split())
        lines.append(f"{number}. {step.title} [level {step.level}]: {text}")
    return "\n".join(lines) + "\n"


def load_all() -> dict[str, Skill]:
    """Every skill by its lower-case name: the built-in ones, then the owner's (which win on the same name)."""
    skills: dict[str, Skill] = {}
    for folder, builtin in ((builtin_dir(), True), (user_dir(), False)):
        try:
            files = sorted(folder.glob("*.md"))
        except OSError:
            continue
        for path in files:
            try:
                skill = parse(path.read_text(encoding="utf-8", errors="replace"), str(path), builtin)
            except OSError:
                continue
            if skill is not None:
                skills[skill.name.lower()] = skill
    return skills


def _words(text: str) -> set[str]:
    return {word for word in re.findall(r"[a-z0-9]+", text.lower()) if word not in {"the", "a", "my", "skill", "task", "run", "do"}}


def find(name: str) -> Skill | None:
    """A skill by its name as said: exact, then the one sharing most words with it (at least half of its name)."""
    wanted = str(name or "").strip().lower()
    if not wanted:
        return None
    skills = load_all()
    if wanted in skills:
        return skills[wanted]
    compact = re.sub(r"[^a-z0-9]", "", wanted)
    for skill in skills.values():  # "morning catchup", "run the morning catch-up skill"
        if re.sub(r"[^a-z0-9]", "", skill.name.lower()) in compact:
            return skill
    said = _words(wanted)
    best, best_score = None, 0.0
    for skill in skills.values():
        own = _words(skill.name)
        score = len(said & own) / max(1, len(own))
        if score > best_score:
            best, best_score = skill, score
    return best if best_score >= 0.5 else None


def save(skill: Skill) -> Path:
    folder = user_dir()
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{slug(skill.name)}.md"
    path.write_text(to_markdown(skill), encoding="utf-8")
    skill.file = str(path)
    return path
