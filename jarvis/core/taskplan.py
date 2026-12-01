# ==== FILE MAP (python tools/file_map.py refreshes it) ====
# L31-37 class Step
# L41-96 class TaskPlan
#   L58-59 stopped
#   L61-66 cancel: Stop after the current step (the caller also stops the step itself if i…
#   L68-69 done_count
#   L71-89 to_markdown
#   L91-96 save
# L99-129 def run_steps: Run the steps in order. `do_step` fills in the step's result and return…
# ==== END FILE MAP ====
"""A plan of steps that runs in the background, one step at a time, and can be stopped (D113).

The coding planner (Roadmap 3.5) is the first user: its steps are prompts for Claude Code. Task mode (3.10,
gemini-tasks-design.md) is meant to reuse the same object for its skills: a goal, the questions asked, the steps with
their status and results, a cancel switch, and a markdown copy on disk. Nothing here knows about coding.
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

# Plan status: asking (questions still open) -> ready (waiting for approval) -> running -> done | failed | cancelled.
# Step status: waiting -> running -> done | failed | skipped (after a failure) | cancelled (after a stop).


@dataclass
class Step:
    title: str
    prompt: str
    status: str = "waiting"
    result: str = ""
    changed: list[str] = field(default_factory=list)
    seconds: float = 0.0


@dataclass
class TaskPlan:
    id: str
    kind: str  # "coding" for now; task mode adds its own kinds
    goal: str
    target: str  # what it works on, as said aloud (a project name)
    location: str = ""  # where, for the runner (a project folder)
    summary: str = ""
    steps: list[Step] = field(default_factory=list)
    questions: list[list[str]] = field(default_factory=list)  # [question, answer]; the answer is "" until given
    status: str = "asking"
    created: float = field(default_factory=time.time)
    finished: float | None = None
    file: str = ""
    report: str = ""  # the closing summary once it has run
    _stop: threading.Event = field(default_factory=threading.Event, repr=False)

    @property
    def stopped(self) -> bool:
        return self._stop.is_set()

    def cancel(self) -> None:
        """Stop after the current step (the caller also stops the step itself if it can)."""
        self._stop.set()
        if self.status in {"asking", "ready"}:
            self.status = "cancelled"
            self.finished = time.time()

    def done_count(self) -> int:
        return sum(step.status == "done" for step in self.steps)

    def to_markdown(self) -> str:
        lines = [f"# Plan: {self.goal}", "", f"- Project: {self.target}", f"- Plan id: {self.id}",
                 f"- Status: {self.status}", f"- Created: {time.strftime('%Y-%m-%d %H:%M', time.localtime(self.created))}", ""]
        if self.summary:
            lines += [self.summary, ""]
        answered = [pair for pair in self.questions if pair[1]]
        if answered:
            lines += ["## Questions", ""] + [f"- {q} — {a}" for q, a in answered] + [""]
        lines += ["## Steps", ""]
        for number, step in enumerate(self.steps, 1):
            mark = "" if step.status == "waiting" else f" ({step.status})"
            lines += [f"### {number}. {step.title}{mark}", "", step.prompt, ""]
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
    after every step."""
    plan.status = "running"
    for step in plan.steps:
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
