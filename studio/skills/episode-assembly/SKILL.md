---
name: episode-assembly
description: Stage 5 of the studio pipeline. Build the rough cut from the edit plan (automatically with ffmpeg, in Instagram Edits, or by hand in any editor), then guide the finish and export. Use for the rough_cut and final steps, or any question about editing, assembling or timing an episode.
---

# Episode assembly

The route comes from `editor.provider` in `studio.json`.

## Step `rough_cut`

1. Read the episode's open issues from `status` and apply the edit notes there (crops, trims, slowed clips).
2. Build it:
   - **ffmpeg** (default, any computer): `assemble <episode>` writes `final/edit_plan.json` and `final/rough_cut.mp4`: pictures cut to the audio (clips muted and trimmed, or stills with a slow zoom), voice in place, silences kept.
   - **instagram-edits** (Claude Code on a Mac with the Edits app open; the `edits` tools must be listed): `edit-plan <episode>`, then make a **new** Edits project named as `project_name` says and follow `rules` exactly. Never change another project. Read the timeline back and compare with the plan: number of shots, total length within half a second, clips muted, voice starts correct, no gap anywhere. If the tools are missing or keep failing, use ffmpeg and say so.
   - **manual** (CapCut, DaVinci Resolve, Premiere, iMovie ...): `edit-plan <episode>`, then give the owner a simple table from it: shot, file, start, length, on-screen text; voice files with start times; silences. Or run `assemble` anyway and let them finish from `rough_cut.mp4`.
3. Tell the owner plainly what the tools could not do.
4. Submit. The owner watches it once from start to end and lists changes.

## Step `final`

After the rough cut is approved:
1. Add each shot's `on_screen_text` in the style of `brand.on_screen_text`, clear of the captions.
2. Add the music and effects from the approved `audio/sound-plan.json` (see `episode-sound-design`, "After approval"), if that step is on. Music sits well under the voice, and everything is silent in each silence.
3. Turn on captions if the owner wants them, and check the names.
4. The owner exports at 1080p to `final/Episode.mp4`.
5. Run `check-export <episode>`. It compares every shot with its clip and finds colours that broke in the export. The studio also refuses the submit if it finds any. Replace those clips in the editor and export again. Then submit.

The owner must watch the whole export before anything is uploaded. Look for wrong names, wrong dates, period mistakes and leftover clip sound.
