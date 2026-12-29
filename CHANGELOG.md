# Changelog

## 1.2.0
- Free or paid, chosen by the owner for each episode, separately for voice and pictures (`choose`). The studio asks only when the channel has its own (non-manual) tool. Existing episodes are unchanged.
- Free voice: Kokoro on this computer (`free-setup` once, then `free-voice`), in English, Hindi, Spanish, French, Italian and Portuguese.
- Free pictures: real photos from Wikimedia Commons and Unsplash with the licence checked and logged (`photo`), turned into moving clips (`photo-clips`). New `free-photo-assets` skill.
- Free and paid files have different names, so changing the choice never overwrites a paid file.

## 1.1.0
- Several agents: `ready` lists every step that can run now across all episodes; `start --agent`, `claim` and `release` give each step to one agent; new `step-worker` agent.
- Independent `fact-checker` agent; the script step needs `reviews/facts.json` with every claim checked and every fix done.
- Safe parallel work: every command that changes an episode holds a lock (macOS, Linux, Windows); `next-batch` checks the budget under the generations lock.
- Each step in `stages.json` has a `role`.

## 1.0.0
- First generic release, built from the SamayScrolls studio.
- Channel settings in `studio.json` with `setup` and `config` commands, and presets in `examples/`.
- Works with any agent through `AGENTS.md`; skills install for Claude (`.claude/skills`) and Codex (`.agents/skills`).
- Providers: ElevenLabs, Leonardo, Canva, ffmpeg, Instagram Edits, any other tool, or by hand.
- Still-picture mode with a slow zoom, optional steps, owner name in every message.
- Cross-platform: Windows file locking, Python downloads instead of curl, install hints per system.
