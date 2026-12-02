# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L36-46 class Step
# L50-132 class TaskPlan
#   L73-74 stopped
#   L76-82 cancel: Stop after the current step (the caller also stops the step itself if i…
#   L84-86 pause
#   L88-89 resume
#   L91-97 wait_for_resume: Block a paused plan until `resume` or a stop; False when the time ran o…
#   L99-100 done_count
#   L102-125 to_markdown
#   L127-132 save
# L135-165 def run_steps: Run the steps in order. `do_step` fills in the step's result and return…
# ==== END FILE MAP ====
"""A plan of steps that runs in the background, one step at a time, and can be stopped (D113, D115).

The coding planner (Roadmap 3.5) is the first user: its steps are prompts for Claude Code. Task mode (3.10,
jarvis/tools/tasks.py) reuses the same object for its skills: a goal, the questions asked, the steps with their status
and results, a cancel switch, a pause ("waiting" for the owner's OK or for "your turn"), instructions added while it
runs, and a markdown copy on disk. Nothing here knows about coding or tools.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

# Plan status: asking (questions still open) -> ready (waiting for approval) -> running <-> waiting (paused for the
# owner) -> done | failed | cancelled.
# Step status: waiting -> running -> done | failed | skipped (after a failure) | cancelled (after a stop).


@dataclass
class Step:
    title: str
    prompt: str
    status: str = "waiting"
    result: str = ""
    changed: list[str] = field(default_factory=list)
    seconds: float = 0.0
    level: int = 0  # task mode: the least approval anything this step changes needs (it can only make asking stricter)
    calls: list[str] = field(default_factory=list)  # task mode: the tools and actions the step used, for the record
    needed: int = 0  # task mode: the highest trust level the step's calls actually needed
    said: str = ""  # task mode: the step's one short spoken sentence, when it gave one


@dataclass
class TaskPlan:
    id: str
    kind: str  # "coding" (the coding planner) or "task" (task mode)
    goal: str
    target: str  # what it works on, as said aloud (a project name, a skill name)
    location: str = ""  # where, for the runner (a project folder)
    summary: str = ""
    steps: list[Step] = field(default_factory=list)
    questions: list[list[str]] = field(default_factory=list)  # [question, answer]; the answer is "" until given
    status: str = "asking"
    created: float = field(default_factory=time.time)
    finished: float | None = None
    file: str = ""
    report: str = ""  # the closing summary once it has run
    notes: list[str] = field(default_factory=list)  # instructions the owner added while it ran ("also check X")
    waiting: str = ""  # why it is paused, while status is "waiting"
    waiting_for: str = ""  # "approval" (an action needs the owner's OK) or "you" (your turn: the owner acts, then "go on")
    source: str = "voice"  # who started it: "voice" or "schedule"
    skill: str = ""  # the skill it was started from, if any
    _stop: threading.Event = field(default_factory=threading.Event, repr=False)
    _resume: threading.Event = field(default_factory=threading.Event, repr=False)

    @property
    def stopped(self) -> bool:
        return self._stop.is_set()

    def cancel(self) -> None:
        """Stop after the current step (the caller also stops the step itself if it can). A paused plan wakes up."""
        self._stop.set()
        self._resume.set()
        if self.status in {"asking", "ready"}:
            self.status = "cancelled"
            self.finished = time.time()

    def pause(self, reason: str, waiting_for: str) -> None:
        self._resume.clear()
        self.waiting, self.waiting_for, self.status = reason, waiting_for, "waiting"

    def resume(self) -> None:
        self._resume.set()

    def wait_for_resume(self, seconds: float) -> bool:
        """Block a paused plan until `resume` or a stop; False when the time ran out or it was stopped."""
        resumed = self._resume.wait(seconds) and not self.stopped
        self.waiting, self.waiting_for = "", ""
        if self.status == "waiting":
            self.status = "running"
        return resumed

    def done_count(self) -> int:
        return sum(step.status == "done" for step in self.steps)

    def to_markdown(self) -> str:
        label = "Project" if self.kind == "coding" else "For"
        lines = [f"# Plan: {self.goal}", "", f"- {label}: {self.target}", f"- Plan id: {self.id}",
                 f"- Status: {self.status}", f"- Created: {time.strftime('%Y-%m-%d %H:%M', time.localtime(self.created))}", ""]
        if self.summary:
            lines += [self.summary, ""]
        answered = [pair for pair in self.questions if pair[1]]
        if answered:
            lines += ["## Questions", ""] + [f"- {q} — {a}" for q, a in answered] + [""]
        if self.notes:
            lines += ["## Added while running", ""] + [f"- {note}" for note in self.notes] + [""]
        lines += ["## Steps", ""]
        for number, step in enumerate(self.steps, 1):
            mark = "" if step.status == "waiting" else f" ({step.status})"
            lines += [f"### {number}. {step.title}{mark}", "", step.prompt, ""]
            if step.calls:
                lines += ["Used: " + ", ".join(step.calls), ""]
            if step.result:
                lines += ["Result: " + step.result.replace("\n", " ")[:1500], ""]
            if step.changed:
                lines += ["Files changed: " + ", ".join(step.changed), ""]
        if self.report:
            lines += ["## Report", "", self.report, ""]
        return "\n".join(lines)

    def save(self, folder: Path) -> Path:
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"{self.id}.md"
        path.write_text(self.to_markdown(), encoding="utf-8")
        self.file = str(path)
        return path


def run_steps(plan: TaskPlan, do_step: Callable[[Step], bool], on_progress: Callable[[TaskPlan, Step], None]) -> None:
    """Run the steps in order. `do_step` fills in the step's result and returns True when it worked. A failed step
    stops the plan (the rest are skipped); a stop request ends it after the current step. `on_progress` is told
    after every step. Steps added to `plan.steps` while it runs ("also check X") run too."""
    plan.status = "running"
    for step in plan.steps:  # a list iterates by position, so steps appended meanwhile are reached
        if plan.stopped:
            step.status = "cancelled"
            continue
        step.status = "running"
        started = time.monotonic()
        try:
            ok = do_step(step)
        except Exception as error:  # a step must never take the runner down with it
            step.result, ok = f"The step broke: {error}", False
        step.seconds = step.seconds or time.monotonic() - started
        if plan.stopped:
            step.status = "cancelled"
            continue
        step.status = "done" if ok else "failed"
        if not ok:
            for later in plan.steps:
                if later.status == "waiting":
                    later.status = "skipped"
            plan.status = "failed"
            plan.finished = time.time()
            on_progress(plan, step)
            return
        on_progress(plan, step)
    plan.status = "cancelled" if plan.stopped else "done"
    plan.finished = time.time()
