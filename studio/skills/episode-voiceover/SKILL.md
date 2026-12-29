---
name: episode-voiceover
description: Stage 2 of the studio pipeline. Make one voice file per scene with the channel's voice tool, sample first, then measure every file so the shots can be cut to the audio. Use for the voice_sample and voice steps, or for redoing a scene's narration, pronunciation or timing.
---

# Episode voiceover

This runs before any picture is made. The tool, voice, model and number of takes come from `voice` in `studio.json`; keep them the same between episodes so the channel sounds the same.

## If the owner chose the free voice

`status` shows it. There is no balance, `next-batch`, `record` or `fetch`.

1. Step `voice_sample`: `voice-plan <episode>`, then `free-voice <episode>`. It makes Scene 1 only. Submit. The owner listens.
2. Step `voice`: `free-voice <episode>` makes every scene. Then `timings`, `music-cues.md` and submit, as in steps 2 to 4 below.
3. Fixing a line: change the spelling in the script, then `voice-plan`, `free-voice <episode> --only 4`, `timings`. It costs nothing.
4. Not installed? Tell the owner it is about 350 MB, then run `free-setup` once.
5. Other voices: `free_voice.voices` in `studio.json` (Kokoro voice name and language).

The rest of this page is for the channel's own voice tool.

## Step `voice_sample`

1. Read the balance where the tool shows one (ElevenLabs: `account_get_usage`; remaining is `character_limit` minus `character_count`). Otherwise ask the owner.
2. `voice-plan <episode> --remaining <n>`. If it is short, stop and tell the owner the shortfall and the reset date.
3. `next-batch <episode> voice`. It returns Scene 1 only. Tell the owner the character cost.
   - **elevenlabs:** call the tool it names (`creative_generate_speech` by default) with exactly the `request` it printed. One take.
   - **manual / other:** give the owner the text and the voice settings. They make the file on any site (or record their own voice) and save it at `save_as`.
4. Record it. With a tool, record at once with its job ID: `record <episode> voice 01 --status submitted --generation-id <id> --cost <characters>`. When it finishes, record the file link: `record <episode> voice 01 --status complete --url "<link>"`, then `fetch <episode>` straight away (links expire). For a file the owner saved: `record <episode> voice 01 --status complete --generation-id manual --cost <characters>`.
5. Submit. The owner listens for voice, pace, and names.

## Step `voice`

1. `next-batch <episode> voice` gives the remaining scenes in batches. Same routine for each. Check the balance again before each batch.
2. `timings <episode>` measures every file and writes `audio/voice-timings.json`.
3. Write `audio/music-cues.md`: a track for the opening, one for the tension, the scene where they cross, where music drops under the voice, a riser at each turning point, and total silence in each `[SILENCE]`. Give moods and search terms for the music sources in `sound.sites`. The `sound` step finds them. (If `sound` is turned off, still write a short version: the owner may add music by hand.)
4. Submit. The owner listens to every scene.

## Fixing one scene

Mispronounced name: change its spelling in the script's voiceover text, run `voice-plan`, tell the owner the cost, and after their yes use `next-batch <episode> voice --retry 04`. Then `fetch` and `timings`. The old take goes to `old_takes/`. Never redo the whole set for one line.

If a link will not download, the owner can save the file from the tool's website as `audio/Voice_04.mp3`.
