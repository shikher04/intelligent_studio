---
name: studio-setup
description: Set up a new Episode Studio for a channel by asking the owner a few plain questions and writing studio.json. Use when studio.json does not exist, when someone says "set up my studio", "change my channel settings", "use a different voice/picture tool", or "turn off a step".
---

# Studio setup

Goal: a working `studio.json` without the owner touching a file or a terminal. You run the commands; they only answer questions.

## 1. Check

Run `python3 studio/pipeline.py doctor`. If Python is missing, tell them how to get it (python.org, "Add to PATH" on Windows) and stop. If ffmpeg is missing, give the one install line `doctor` prints; the studio still works without it until assembly.

## 2. Pick a starting point

Show the presets in `examples/` in one line each (read their `channel.niche`), plus "blank". Then:
`setup --preset <name> --yes`   (or skip for blank and use `config set` below).

## 3. Ask, in one message, only what the preset does not answer

1. Channel name, and your first name (you approve every step).
2. What the channel is about, who watches, and the tone.
3. Voiceover language and on-screen text language.
4. Voice tool: ElevenLabs, or "I'll make the audio myself".
5. Picture tool: Leonardo, or "I'll make pictures myself". Moving clips (costlier) or still pictures with a slow zoom (cheaper)?
6. Art style in a few words, and brand colour/font for thumbnails.
7. Which optional steps to skip: music and effects, thumbnail, YouTube text, short vertical clips.

## 4. Write the answers

One `config set` per answer, for example:

    python3 studio/pipeline.py config set channel.name "Money Made Simple"
    python3 studio/pipeline.py config set channel.owner "Asha"
    python3 studio/pipeline.py config set voice.provider elevenlabs
    python3 studio/pipeline.py config set visual_mode stills
    python3 studio/pipeline.py config set stages.disabled '["reels"]'
    python3 studio/pipeline.py config set brand.art_style "Clean flat vector illustration"
    python3 studio/pipeline.py config set image.prompt_prefix "Clean flat vector illustration."

Channel-specific rules go in `content_rules` and `visual_rules` as JSON lists. With ElevenLabs, find the voice ID with its connector and set `voice.voice_id`. With paid tools, set the prices (`image.cost_quoted`, `image.cost_expected`, `clip.cost_per_second`) from the tool, and add its download hosts to `download_hosts`.

## 5. Finish

Run `doctor`, then `install-skills --agent claude` or `--agent codex` if the owner uses those apps. Tell them in 3 lines: it is ready, how to start ("Start a new episode about ..."), and what each episode will roughly cost with their tools.
