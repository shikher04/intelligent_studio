# Episode Studio

Make faceless YouTube videos, step by step, with an AI assistant doing the work and you approving every step.

You give it a topic. It researches and fact-checks, writes the script, makes the voiceover, plans and makes the pictures, edits the video, and writes the thumbnail text, title, description, tags and short clips. After each step it stops and shows you what to check. Nothing that costs money happens before you say yes.

It works for any kind of channel (history, finance, science, kids' stories, travel ...), in any language, with the AI app and tools you already use.

---

## Start here (no coding needed)

**1. Get the folder.** On this GitHub page, press the green **Code** button, then **Download ZIP**. Unzip it somewhere easy, like Documents. You can rename the folder to your channel's name.

**2. Get Python** (free) if you don't have it: [python.org/downloads](https://www.python.org/downloads/). On Windows, tick **"Add python.exe to PATH"** during install.

**3. Set up your channel.** Double-click:
- Mac: **Start setup (Mac).command** (the first time, right-click it and choose **Open**)
- Windows: **Start setup (Windows).bat**

It asks a few plain questions: channel name, your name, what the channel is about, language, which voice and picture tools you use, which steps you want. Press Enter to accept a suggestion.

**4. Open the folder in your AI app** and type what you want in plain words:

> Start a new episode about how tea came to India

> What's next?

> Approved

> Change scene 4, it is too long

The assistant works on one step, stops, and tells you what to check. That's it.

**Prefer not to use the setup window?** Skip step 3, open the folder in your AI app, and say **"Set up my studio"**. It asks the same questions in the chat.

---

## Which AI apps work?

Any app that can read the folder's files and run commands:

| App | How to open the folder | One-time extra |
|---|---|---|
| Claude (desktop app or Claude Code) | Add the folder to the chat, or run `claude` inside it | Say "install the skills" |
| ChatGPT desktop / Codex | Open the folder as a project, or run `codex` inside it | Say "install the skills for codex" |
| Cursor, Windsurf, VS Code with Copilot | File → Open Folder | none |
| Gemini CLI | run `gemini` inside the folder | none |

The assistant reads `AGENTS.md` (or `CLAUDE.md` / `GEMINI.md`) and knows what to do.

**Using a plain chat app that can't open folders?** You can still use the step instructions in `studio/skills/` by pasting them in, but you will need to run the commands yourself. A folder-aware app is much easier.

---

## Which voice and picture tools?

You choose during setup, and can change later.

- **Voice:** ElevenLabs (automatic if your AI app has the ElevenLabs connector), or **manual**: the assistant gives you the text and you make the audio on any site, or record your own voice.
- **Pictures:** Leonardo (automatic with its connector), or **manual**: the assistant gives you the prompts and file names and you make them on any image site.
- **Moving clips or still pictures?** Clips look better and cost more. Stills with a slow zoom are cheap and work well for explainers.
- **Editing:** automatic with ffmpeg (free; setup tells you how to install it), Instagram Edits on a Mac, or by hand in any editor (CapCut, DaVinci Resolve, iMovie ...).
- **Thumbnails:** Canva connector, or by hand.

Manual mode works everywhere: it's slower, but you never need an API key.

### Free or paid, for each episode

If you use a paid voice or picture tool, the assistant asks at the start of every episode whether to use it or the free route. You choose separately for voice and pictures:

| | Free | Paid |
|---|---|---|
| Voice | Kokoro, made on your own computer | your voice tool, e.g. ElevenLabs |
| Pictures | real photos from Wikimedia Commons and Unsplash, with slow camera moves | your picture tool, e.g. Leonardo |

Free photos suit subjects that were really photographed. You approve the list of photos before anything is downloaded, and the credits go into the video description. The free voice needs a one-time download (about 350 MB); say "install the free voice".

---

## The steps

| Step | You approve |
|---|---|
| 1 Script | the angle and the key facts, then the full script |
| 2 Voiceover | a sample of Scene 1, then every scene |
| 3 Shots and prompts | the shot plan, the picture prompts and the total cost |
| 4 Pictures | every image, then every clip |
| 5 Edit | music and effects list, the rough cut, then the final video |
| 6 Thumbnail | the thumbnail at phone size |
| 7 YouTube text | title with thumbnail, description, tags |
| 8 Short clips | the parts and captions for Reels / Shorts |
| 9 Publish | you upload by hand |
| 10 Review | a week later: one or two changes for next time |

Steps 5 (music), 6, 7, 8, 9 and 10 can be turned off for your channel.

**Also try saying:**

> What should I make next?

> Make the subtitles

> Cut the Reels

> Check the export

**Two checks are never skipped:** an independent fact check of the script, and a full watch-through before you publish.

**A team of agents.** In apps that can run helper agents (Claude Code, Codex), the main assistant acts as producer and hands work to helpers: research and scripts for several episodes at once, the shot plan alongside the music, the thumbnail alongside the clips. A separate fact-checker checks every script. Paid steps are never handed out, and you still approve everything, gathered into one message.

---

## Changing settings later

Ask your assistant, for example: *"Switch pictures to stills"*, *"Turn off the Reels step"*, *"My channel name is now Chai & Chronicles"*. It updates `studio.json` for you.

Or in a terminal: `python3 studio/pipeline.py config set channel.name "Chai & Chronicles"`.

Starting points live in `examples/`: Hindi history storytelling, English explainer, kids' stories. Copy one and adjust.

---

## Costs

The studio itself is free, and so is the free route above. You pay only for the tools you choose (for example an ElevenLabs or Leonardo plan). Before any paid step the assistant shows the cost, and after you approve the shot plan it will not go over that budget without asking you again.

---

## For developers

- Engine: `studio/pipeline.py`, Python 3.8+, standard library only. `python3 studio/pipeline.py -h` lists every command.
- Steps: `studio/stages.json`. Step instructions: `studio/skills/*/SKILL.md` (the open Agent Skills format). Reviewers: `studio/agents/`.
- Tests: `python3 -m unittest discover tests`.
- How it fits together: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) and the diagram `docs/architecture.drawio`.
- Adding a voice or picture tool: [docs/PROVIDERS.md](docs/PROVIDERS.md). Adding a step: [docs/ADD_A_STEP.md](docs/ADD_A_STEP.md).
- Your `studio.json` and `episodes/` are git-ignored so the shared template stays clean. In your own private copy, remove those lines from `.gitignore` to keep them in version control.

MIT licence. Contributions welcome: see [CONTRIBUTING.md](CONTRIBUTING.md).
