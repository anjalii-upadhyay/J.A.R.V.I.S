# Coding plan
description: A bigger coding job in a project: a few questions, a step-by-step plan, then Claude Code runs it step by step and reports.
runner: coding-plan
asks for: the project name and the goal

## Steps
1. Questions [level 0]: Ask the owner up to three short questions when the goal is unclear (plan_coding_task does this).
2. Plan [level 0]: Write the plan as self-contained prompts for Claude Code, shown in full on screen.
3. Run [level 2]: Claude Code runs the steps one by one after the owner approves run_coding_plan.
4. Report [level 0]: Say what was done and which files changed.
