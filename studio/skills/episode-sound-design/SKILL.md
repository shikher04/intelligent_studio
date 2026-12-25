---
name: episode-sound-design
description: Stage 5 of the studio pipeline. Find free-licence background music and sound effects for every cue in music-cues.md, have the sound-reviewer check the plan, get the owner's yes, download, and place them. Use for the sound step or for changing an episode's music or effects.
---

# Episode sound design

Runs any time after `voice` is approved; `audio/music-cues.md` and `audio/voice-timings.json` are its brief. It costs no credits. Downloads always wait for the owner's yes. Allowed licences and sites are in `sound` in `studio.json`.

## Step `sound`

1. **Read** `audio/music-cues.md`, `audio/voice-timings.json`, the script and `decisions.md`. List every cue: each music track, crossfade, effect and silence.
2. **Find word times.** For a cue tied to a word, run `pauses <episode> <scene>`; a word ends where a pause starts.
3. **Search** the sites in `sound.sites` (Pixabay by default: `pixabay.com/sound-effects/search/<words>/`, `pixabay.com/music/search/<words>/`) with a browser if your app has one; otherwise give the owner the search links. Open each candidate's own page and check:
   - its licence is one of `sound.licences`;
   - nothing on the page mentions Content ID or a claim (skip it if it does);
   - no brand name, real voice or copyrighted song in it;
   - its length covers the cue.
   The owner's own files count too: licence `Supplied by <owner>`; page empty.
4. **Write** `audio/sound-plan.json`:

       {"voice_lufs": -20.6, "cues": [
         {"id": "S3", "kind": "sfx", "cue": "Riser on the word 'failed' (scene 6)", "title": "Riser Hit sfx 001",
          "creator": "AudioPapkin", "page": "https://pixabay.com/sound-effects/...-289802/", "licence": "Pixabay Content License",
          "file": "audio/music/sfx/riser-hit-289802.mp3", "length": 4.49,
          "start": 140.3, "end": 144.75, "source_in": 0, "source_out": 4.45, "target_lufs": -30, "fade_in": 0, "fade_out": 0}]}

   `kind` is `music` or `sfx`. Music sits 20 to 24 LUFS under the voice (climax up to 18), effects 6 to 12 under. Measure `voice_lufs` from one voice file with ffmpeg's `ebur128`. Nothing may play inside a `[SILENCE]`.
5. **Review.** Have the `sound-reviewer` (`studio/agents/sound-reviewer.md`) check the plan with fresh eyes; it writes `reviews/sound.json`. Fix every `fix`, then have only those cues reviewed again. If your app has no sub-agents, do a separate pass yourself and say so.
6. **Submit.** It checks licences, sites, silences, levels and the review. Show the owner one small table: cue, title, creator, length. Their approval is their yes to download exactly these files.

## After approval: download and place

1. Download each file from its page into `audio/music/` (music) and `audio/music/sfx/` (effects). If a site asks to log in, the owner signs in themselves.
2. Place them as `editor.provider` says:
   - **ffmpeg / manual:** give the owner the cue table with start times, levels and fades for their editor, or mix with ffmpeg if they ask.
   - **instagram-edits** (Claude Code on a Mac, Edits app open, files copied to `~/Movies/<episode>/`): `importToMediaBin`, then `addMediaPanelItemsToTimeline` with `startTime`, `sourceIn`, `sourceOut`. Music on its own tracks, effects on one shared track, never on the voice track. Measure with `loudness`; `gain <measured> <target_lufs>` gives the `setVolume` value.
3. Check: nothing in a silence, music under the voice everywhere, every cue at its time.

This is applied in the `final` step, which `submit` refuses until every planned file is downloaded.
