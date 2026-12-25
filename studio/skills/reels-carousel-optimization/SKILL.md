---
name: reels-carousel-optimization
description: Turn a finished episode into short vertical videos (Instagram Reels, YouTube Shorts, TikTok) or a 5-8 slide carousel, with 9:16 framing, punchy captions, audio style ideas and hashtags. Use when the owner wants a short or Instagram version, mentions "Reel", "Shorts", "carousel", "vertical" or "9:16", or wants to cross-promote a video.
---

# Short clips and carousels

Stage 8, step `reels`. Runs after the final video is approved. It reuses the finished episode; no new research. Read `final/edit_plan.json`, the script and `channel.platforms`. Write `08-reels.md`, then submit.

## Reel/Short or carousel

- **Short video** (45-90 s): when the story has motion or the voiceover can be re-cut.
- **Carousel** (5-8 slides): when the budget is tight (no new voice or video cost), and for "swipe for the reveal" stories.

## Default: cut the episode into parts

About 6 parts of 45 to 90 seconds, each ending on a scene boundary, one short per part. Take scene starts from the finished timeline, because edits move them.

1. Each part: a 9:16 version that fills the frame, one title at the top, music faded at the ends.
2. Keep the title out of the top 10% and captions out of the bottom 25%.
3. How to make them, by `editor.provider`:
   - **ffmpeg:** `ffmpeg -ss <start> -to <end> -i final/Episode.mp4 -vf "scale=-2:1920,crop=1080:1920" -c:a copy part1.mp4`, or ask the owner whether they prefer blurred side bars.
   - **instagram-edits:** in Edits, File, "New 9:16 version for clips", then keep only that part with the `edits` tools. Check the 16:9 original is unchanged after the first part.
   - **manual:** give the owner the start and end of each part and the caption.

## Writing

- Hook in the first 2 seconds, 3-4 fast beats, a punchy last line.
- 5-7 words per caption frame or slide, bold and high contrast.
- Audio: suggest a style (epic, ambient, single hit); the owner picks a current trending sound in the app.
- Hashtags: broad niche, specific topic, community, discovery, in the platform's languages.

## Output

```
FORMAT: [Short / Carousel], reason
PARTS: [n] start-end, title, caption
VERTICAL PROMPTS: [only if new pictures are needed]
AUDIO STYLE: [suggestion]
HASHTAGS: [set]
```
