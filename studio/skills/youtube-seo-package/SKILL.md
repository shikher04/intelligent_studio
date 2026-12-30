---
name: youtube-seo-package
description: Write the YouTube upload package for a finished episode: title options with an honest curiosity gap, chaptered description, 10-15 tags, cards (30-character limit), end screen and short-clip cross-promotion. Use when a video is ready to upload, or the owner asks for a "title", "description", "tags", "SEO", "chapters" or "end screen".
---

# YouTube SEO package

Stage 7, step `seo`. Read `01-facts.md`, the approved script, `final/thumbnail.png` (if the thumbnail step is on) and `audio/voice-timings.json`. Write `07-seo.md`, then submit. Take chapter times from `voice-timings.json`, and check them against the export if the edit moved anything.

## Title

- An honest curiosity gap or power word. A title that promises more than the video delivers hurts watch time.
- 3 options. Note which matches what the audience in `channel.audience` would actually type, and keep the main search words early.
- If the voiceover language differs from the title language, say so in the title or description so the right viewers click.

## Description

- 2-3 sentence summary first (it shows in search), then a line in the voiceover language if different.
- Chapters, one per major beat, first at 0:00, at least 3, each at least 10 seconds. Each timestamp on its own line.
- Natural keywords (names, places, terms of the niche), no stuffing. Links to the previous and next episode and the playlist.
- If the episode has `photos/CREDITS.txt`, end with "Photos:" and one line per photo: photographer, licence, link. CC BY photos require it.
- Nothing that oversells or contradicts `01-facts.md`.

## Subtitles

Run `subtitles <episode>`. It writes `final/subtitles_<lang>.srt` and `final/subtitles_en.srt` from the approved script, timed to the voice. The studio refuses the submit without them. If it warns that the length changed, check a few lines against the export. The owner adds the files in YouTube Studio under Subtitles.

## Tags

10-15, mixing broad category, specific topic, audience-intent terms, and terms in the voiceover language.

## Cards and end screen

- Cards: 30 characters at most, e.g. "New here? Start with Part 1".
- End screen: the next or a related video, plus subscribe. Mention the short clips if that step is on.

## Before submitting

The owner checks the title and thumbnail together: a mismatched pair reads as clickbait even when neither is untrue.

## Output

```
TITLE OPTIONS: [1] [2] [3], recommended: [x]
DESCRIPTION: [full text with timestamps]
TAGS: tag1, tag2, ...
CHAPTERS: 0:00 [name] ...
CARDS: "[text, 30 chars max]" at [time]
END SCREEN: [video] + [cross-promo line]
UPLOAD SETTINGS: video language, made-with-AI disclosure if pictures could pass for real footage
```
