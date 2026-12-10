# Ideas from videos

Ideas I collected from YouTube and what I decided to do with each. Kept separate from `journey.md` so the roadmap stays short; anything I decide to build moves there with a number and a D entry in `decisions.md`.

## 2026-12-09: eleven videos from "AI with Surya"

I gave 11 videos (two links were repeated) from one channel, a Google-product demo channel. I read their transcripts and checked the three biggest claims on the web. The checks came from press and aggregator pages, not Google's own documentation, so the numbers below are secondhand until I confirm them in the official docs. The videos are one creator's demos, so I treat their results as examples, not proof.

| Video | Decision | Where it fits |
|---|---|---|
| [Google EmbeddingGemma 2](https://www.youtube.com/watch?v=7hM-VTNYSWc) | **Use now** | The knowledge base (3.19, D155). Open weights, Apache 2.0; the text-only part is about 270M parameters and about 191 MB of memory; vectors can shrink from 768 to 128 numbers, which Google says to test on real data first. The creator's own demo found the right clip 5 times out of 7. |
| [Gemini Decision 1](https://www.youtube.com/watch?v=N0v0sY43o7I), [10 uses](https://www.youtube.com/watch?v=GbxFKE1ECWY), [Jev AI](https://www.youtube.com/watch?v=7FTD-daRZuE) | **Try later, as an experiment** | A model that only answers yes/no, a pick from a list or a score, each with a confidence number. About $0.10 per million input tokens, free tier in AI Studio, also on OpenRouter. Uses for me: a safety check before auto-approved actions, and ranking incoming messages and mail (3.4). Groq already answers in about 0.4 s, so what it adds is the confidence number, not speed. |
| [Gemini 4 Live](https://www.youtube.com/watch?v=J9ATZajHujo) | **Partly** | Launched 2026-12-02: about 0.39 s to first audio, 2,000+ voices including Indian accents, better echo handling, "proactive video" (it speaks first when the camera or screen changes) in preview. A candidate for the Hindi voice still missing in 2.10. Not a replacement for the voice pipeline: that would lose my voice print, Groq's speed and the emotion control, and watching the screen all the time is a privacy and battery cost. |
| [Gemini Tasks](https://www.youtube.com/watch?v=IFHOF2MHm-E), [again](https://www.youtube.com/watch?v=ewxQLr7IxzY) | Confirms what I built | Task mode (3.10, D82) was copied from it. Its email-triggered tasks are my planned event triggers. Gemini's own version is free in India for tasks, but calls, payments and email are US-only. |
| [WikiSkill](https://www.youtube.com/watch?v=ewxQLr7IxzY) | **Later** | An agent writes lessons into its own instruction file and keeps one only if it scores better on cases it has not seen. It would suit the skill forge (3.16) and the guards I keep adding by hand to the prompt (D145, D151). |
| [ToolGrad](https://www.youtube.com/watch?v=mON705FmG_M) | Later, low priority | Writes test questions for an agent by running its tools first. It is a research repo, not a Google product, and I could only run it on read-only tools. |
| [Nano Banana 3 vs 2.1](https://www.youtube.com/watch?v=FQEPC61ejco) | A tool, not a feature | Edits change far less of the picture (about 4% against 10%), which would help redo the "thinking" face frame. |
| [10 GitHub repos](https://www.youtube.com/watch?v=8aL_Dk93oVE) | One idea | "last30days" (research a topic across Reddit, YouTube and Hacker News for the last 30 days) would make a good tech-digest skill. The rest are coding tools. Community skill packs need checking before I install any. |
| [Antigravity + Gemini 4 Neon launch](https://www.youtube.com/watch?v=ER9PnsVuUwg) | Skip | A dev-tool showcase. |

Checked sources: [Google's EmbeddingGemma 2 post](https://blog.google/innovation-and-ai/technology/developers-tools/embeddinggemma-2?hl=ar), [Google's Gemini 4 Live post](https://blog.google/innovation-and-ai/models-and-research/gemini-models/gemini-4-live-gemini-4-live-translate/), [Gemini Decision 1 on OpenRouter](https://openrouter.ai/models/google/gemini-decision-1).
