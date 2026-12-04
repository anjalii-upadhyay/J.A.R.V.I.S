<!-- FILE MAP (python tools/file_map.py refreshes it)
L22 What Gemini Tasks does
L41 Can Jarvis use Gemini Tasks itself? No
L49 What we can use: the Gemini API computer-use tool
L71 The design for Jarvis
  L75 1. Task mode
  L83 2. The permission rule (the most important part)
  L90 3. Skills
  L96 4. Triggers and schedules
  L103 5. Hand-off ("take control")
  L107 6. Where it runs
L115 Build order
L132 Open questions
L151 Sources
END FILE MAP -->
# Task mode for Jarvis: what we take from Gemini Tasks

Written 2026-12-01. Gemini Tasks has no developer access that we could find, so we copy its design and build our own
on Gemini's computer-use API. This note started as the design only; steps a, b, c and e were built on 2026-12-01 (D115) and d on 2026-12-02 (D121). It becomes roadmap item 3.10 in
`journey.md`, and the choice is recorded as D82 in `decisions.md`.

## What Gemini Tasks does

Sources are at the end. "Reported" means it comes from the earlier research (the video and Google's pages) and was
not re-checked on 2026-12-01.

- **Chat or Task toggle (reported).** A multi-step job starts from the same box as a chat. Gemini uses connected apps,
  skills, signed-in websites and the location to do it.
- **Skills and Schedules (reported).** Skills are reusable workflows (you can upload `.md` files). Schedules are
  time-based or conditional triggers. Up to 15 tasks run at once.
- **Connectors (reported).** 50+ third-party apps, plus Gmail, Calendar, Drive and the other Google apps.
- **Where it runs (reported).** The user's own Chrome, a cloud browser, or a remote computer for running code.
- **Permissions (reported).** It always asks before sending messages, deleting data, buying, submitting forms or
  signing in, and "Always allow" cannot skip this. "Take control" lets the user type a password themselves. The user
  can add instructions mid-task.
- **From the video only.** It can phone businesses and says it is an AI (some businesses opt out). It stops at
  CAPTCHAs. Email triggers need a paid plan. Shopping has a budget cap.
- **India.** The core Task mode is free there. Calls, texting, email forwarding and Google Pay checkout start in the
  U.S., and it needs a personal Google account, not Workspace (reported).

## Can Jarvis use Gemini Tasks itself? No

- We found no API, SDK or MCP access for Tasks. That means we did not find one, not that none exists.
- The Connected Apps Platform goes the other way: your service exposes tools to Gemini (cloud MCP server, OAuth 2.1,
  preview, U.S. developers). It does not let our code drive Tasks.
- Driving the Gemini app by controlling the laptop would be brittle, and Google's confirmation prompts need a human
  by design.

## What we can use: the Gemini API computer-use tool

Read on 2026-12-01 at `aistudio.google.com/docs/computer-use` (the old `ai.google.dev` address redirects there).
Points marked (summary) came through a page summary, not the verbatim text.

- **What it is.** The model looks at a screenshot and proposes the next UI action. Our code performs the action,
  takes a new screenshot and sends it back, and this repeats until the task is done. Environments: `browser`,
  `mobile`, `desktop`.
- **Actions.** `click`, `double_click`, `triple_click`, `middle_click`, `right_click`, `move`, `long_press`, `type`
  (optional press-enter), `navigate`, `go_back`, `go_forward`, `wait`, `open_app`; also `drag_and_drop`, `scroll`,
  `take_screenshot` (summary). Coordinates are whole numbers on a 0 to 1000 grid that we scale to the screen.
- **Safety built in.** A step can arrive with `safety_decision`: `require_confirmation` (ask the user, then send
  `safety_acknowledgement`), or blocked (stop). Our code must handle these even if policies are relaxed (summary).
  Opt-in prompt-injection scanning of screenshots (`enable_prompt_injection_detection`, off by default; newer models
  only, summary). The page says to run the agent in a sandboxed VM, container or dedicated browser profile, and that
  computer use "may contain errors and security vulnerabilities".
- **Not stated on the page.** Price, rate limits, free tier and regions. Check these before building (free quotas
  already hurt us on Groq, T30).
- **Model names.** The page's examples use `gemini-4-hydrogen`; a search result called Gemini 3.5 Flash the
  recommended one; an older `gemini-2.5-computer-use-preview` also appears. Pick from the model-versions page when we
  build.

## The design for Jarvis

Each idea from Gemini Tasks maps onto something Jarvis already has.

### 1. Task mode
- Jarvis stays conversational. A long job ("plan my AWS course week", "find three hotels") becomes a **task**: a
  background runner with a plan, a step list and live progress in the web console (over the existing WebSocket).
- Jarvis keeps talking while the task runs, and says short updates. "Stop", "cancel" and "also check X" work at any
  time, because they arrive as ordinary speech and go to the running task.
- Up to 3 tasks at once at first (Google allows 15; our free model quotas allow far fewer).
- The planner and the action engine stay the single way anything happens, so every step is logged in the activity log.

### 2. The permission rule (the most important part)
- Jarvis's own trust levels (D65, D66) decide first. Google's `safety_decision` is a second gate, never the only one.
- Sending, buying, deleting, submitting a form and signing in are already level 2 ("always ask, every time"). A task
  stops at such a step, shows what it is about to do and asks. There is no "always allow" for level 2.
- Level 1 steps (opening a site, searching) follow the usual "trusted after 3" rule.
- Tasks never pay. They stop at the payment page and say so (matches 3.9).

### 3. Skills
- A skill is a markdown file in `~/.jarvis/skills/`: a name, a one-line description, the steps in plain words, and
  which trust level each step needs. Jarvis can also write one from "save that as a skill".
- The first skill is the coding action plan (roadmap 3.5): goal, resources, questions, plan, prompt for Claude Code.
- A skill is only text for the model plus a permission list. It cannot raise its own trust level.

### 4. Triggers and schedules
- Time triggers reuse the reminders scheduler (`jarvis/reminders/scheduler.py`): "every weekday at 9, do the morning
  briefing".
- Event triggers ("when the build fails", "when mail from X arrives") need proactivity (3.4) and Gmail (2.4) first.
  They come last.
- Quiet hours apply, and a triggered task that needs approval waits on screen and on the phone instead of acting.

### 5. Hand-off ("take control")
- At a sign-in, a CAPTCHA or any password, the task pauses and says "your turn". The owner types it in the same
  window, then says "go on". Jarvis never reads or stores the password.

### 6. Where it runs
- Start with **Jarvis's own browser profile** (`~/.jarvis/browser-profile`), not the owner's signed-in Chrome. This is
  the sandbox Google recommends. The owner's Chrome stays behind the extension (D80, which deliberately cannot click or
  type).
- The `desktop` environment (any app, roadmap 3.8) comes last, with the same rules plus a visible "Jarvis is
  controlling the screen" border and a one-key stop.
- Prompt-injection scanning on from the first run. Text read from a web page is data, never instructions.

## Build order

Each step is useful on its own and can be stopped after any of them. Scores follow `journey.md` (S, M or L effort).

| Step | What | Effort | Risk | Needs |
|---|---|---|---|---|
| a | Skills as markdown files, run with the tools Jarvis already has | S | L | nothing new |
| b | Task runner and the plan/progress panel; cancel and mid-task instructions | M | L | a |
| c | The permission gate for task steps, with the "your turn" hand-off | M | M | b |
| d | Browser computer-use loop in Jarvis's own profile (built 2026-12-02, D121; off until billing, T44) | L | H | c, a Gemini key and its quota |
| e | Time schedules for tasks | S | L | b, reminders (done) |
| f | Event triggers | M | M | proactivity 3.4, Gmail 2.4 |
| g | Desktop environment | L | H | d |

Steps a to c need no computer use at all, and they also deliver roadmap 2.7 (hand tasks to AI agents) and the
coding planner (3.5). Voice and interruptions do not depend on any of this.

## Open questions
- Price and free quota of the computer-use model. **Checked 2026-12-01** (aistudio.google.com/docs/pricing and
  /computer-use; the free-tier cell came through a page summary): the Computer Use tool is listed as "Not available"
  on the free tier and charged as normal tokens on paid. Models with it include gemini-3.5-flash-lite ($0.30 in /
  $2.50 out per 1M tokens), gemini-3.8-flash ($0.75 / $3.75) and gemini-4-hydrogen ($1.50 / $7.50). A 20-step
  browser task with screenshots is roughly 200k input tokens: about 6 to 10 US cents on Flash-Lite. Step d needs
  billing on the Gemini key (the owner decides) or a free model driving a different browser tool.
- **Live check 2026-12-02 (D121, T44).** The request format that works: `POST v1beta/interactions` (v1 refuses
  images), `tools: [{"type": "computer_use", "environment": "browser", "enable_prompt_injection_detection": true}]`,
  input text plus a PNG screenshot; function calls come back as `steps` of type `function_call` (`navigate`, `click`
  with x/y on a 0-999 grid, `type`, `scroll`, ...). On the owner's key the first turn works, but every next turn with a
  `function_result` is refused: HTTP 400 "Request blocked due to safety violations (harmful content)". So step d is
  built and tested with fakes, and stays off (`JARVIS_BROWSE=on` enables it) until billing is on the key.
- Whether to pick the model by speed or accuracy: a click loop makes many calls, so Groq's free limits would not
  work for it and Gemini would be needed.
- India: phone calls to businesses and Google Pay are not available there, and Jarvis would need its own way to
  make calls. Not planned.
- Should a skill be shareable with a friend through guest mode (D73)? Not planned; guests never get laptop tools.

## Sources
- Video: "Google Gemini's FREE Personal Agent is HERE!" by AI with Surya (read through its transcript).
- Google, "Tasks in Gemini" overview and the Gemini Tasks help page (read in the earlier research; not re-read).
- Google, Connected Apps Platform (earlier research).
- Google, Gemini API "Computer use": https://aistudio.google.com/docs/computer-use (read 2026-12-01).
