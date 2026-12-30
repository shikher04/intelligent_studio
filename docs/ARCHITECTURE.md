# How Episode Studio fits together

Diagram: `architecture.drawio` (open at app.diagrams.net or in draw.io desktop). A PNG preview is `architecture.png`.

## Four layers

1. **Owner (a person).** Talks to the agent in plain words and is the only one who can approve a step.
2. **Agent (any AI app).** Reads `AGENTS.md`, then the `studio-orchestrator` skill. It is the producer: picks the next step, loads that step's skill, does the creative work, and stops at each gate. It never keeps state in its head; it asks the engine.
3. **Engine (`studio/pipeline.py`).** Plain Python, no dependencies. Holds each episode's state in `episodes/<ep>/manifest.json`, enforces the gates (`start`, `submit`, `approve --said`), checks every step's output before it can be submitted, does all timing and cost arithmetic, and prints ready-made requests for the voice and picture tools. It never spends money itself.
4. **Tools (providers).** ElevenLabs, Leonardo, Canva, ffmpeg, Instagram Edits, or the owner by hand. Chosen per channel in `studio.json`.

## Several agents

The main agent is the **producer**. When its app can start sub-agents, it runs `ready`, which lists every step that can run now across all episodes, and hands each step that spends nothing to a **step-worker** with a role (researcher, scriptwriter, visual-director, sound, editor, packager). Steps that spend money stay with the producer. **Reviewers** (fact-checker, quality-reviewer, sound-reviewer) check work they did not make.

The engine keeps this safe: `start --agent` claims a step for one agent, every command that changes an episode holds that episode's lock, and `next-batch` checks the budget under the generations lock. Approvals still come only from the owner, so the producer gathers everything waiting and asks once.

| After this is approved | These can run side by side |
|---|---|
| (nothing) | `angle` for every new episode |
| `voice` | `shots` and `sound` |
| `images` | `clips` (producer) and `thumbnail` |
| `final` | `seo` and `reels` |

## Files

| Path | What it is |
|---|---|
| `studio.json` | This channel's settings. Written by `setup`, changed with `config set`. |
| `studio/stages.json` | Every step: skill, prerequisites, files it must write, what the owner approves, whether it is optional. |
| `studio/skills/*/SKILL.md` | Instructions for each step, in the open Agent Skills format. |
| `studio/agents/*.md` | Step-worker, fact-checker and fresh-eyes reviewers (pictures, sound). |
| `episodes/<ep>/manifest.json` | Step states, which agent holds each step, approvals with the owner's words, credit cap. |
| `episodes/<ep>/generations.json` | Every paid generation: ID, cost, result link. |
| `episodes/<ep>/photos.json` | Free pictures only: every photo's source page, photographer, licence and crop. |
| `studio/extras.py`, `reel_title.py` | Script reviews, subtitles, export check, topics, retention and Reels. |
| `channel/` | The topic list and the lessons learned. Git-ignored. |
| `studio/free_voice.py` | Runs the free voice inside its own Python environment, so the engine stays dependency-free. |
| `episodes/<ep>/decisions.md` | Small choices the agent made without asking. |

## A step's life

`not started` → (`start`) `in progress` → (`submit`, which runs the checks) `waiting approval` → (`approve --said "..."`) `approved`.
`reject` sends it back as `changes requested`. `reopen` changes an approved step and marks every later step that depends on it `stale`. A step turned off in `studio.json` shows as `turned off` and counts as done for the steps after it.

## Why voice comes before pictures

Each scene's audio length decides how many shots it needs and how long each clip must be. `timings` measures the voice; `plan-shots` cuts the shots to it so the pictures always cover every second.

## Safety rails in the engine

- Gates: a step cannot start until the steps it needs are approved.
- Approvals need the owner's own words (`--said`).
- Budget: approving the shot plan fixes a credit cap; `next-batch` refuses to go over it.
- One remake per image for a clear fault, a limit per episode, and never an unasked paid clip or voice remake.
- Free or paid: `voice_sample` and `shots` stay locked until the owner chooses, and `next-batch` refuses to print paid requests in a free part.
- Photos only from the sites and licences listed in `photos.sites`.
- Downloads only over https from hosts listed in `download_hosts`.
