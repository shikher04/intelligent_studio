# Voice and picture tools (providers)

Each tool is chosen in `studio.json`: `voice.provider`, `image.provider`, `clip.provider`, `editor.provider`, `thumbnail.provider`.

| Setting | Values |
|---|---|
| `voice.provider` | `elevenlabs`, `manual`, `other` |
| `image.provider`, `clip.provider` | `leonardo`, `manual`, `other` |
| `editor.provider` | `ffmpeg`, `instagram-edits`, `manual` |
| `thumbnail.provider` | `canva`, `manual`, `other` |

## What each value means

- **A named service** (`elevenlabs`, `leonardo`, `canva`): `next-batch` prints the request in that service's exact format, ready to send through its connector or API.
- **`other`**: any service your agent can call. `next-batch` prints a neutral request (prompt, size, seconds, start image, camera, model). The agent maps those fields onto its tool. Put the tool's name in `tool` and its prices in the cost fields.
- **`manual`**: a person makes the file on any website. `next-batch` prints the prompt and a `save_as` file name. Save the file there and record it: `record <ep> image 1A --status complete --generation-id manual`.

## The free route

Chosen per episode with `choose`, not in `studio.json`. It works next to any provider above.

| Setting | Meaning |
|---|---|
| `free_voice.voices` | Kokoro voice name and language code for each voiceover language. |
| `free_voice.speed`, `slow_speed`, `pause`, `lufs` | Pace, the pace after `[BUILD SLOWLY]`, seconds of silence for `[PAUSE]`, and loudness. |
| `free_voice.home` | Where the voice engine and model are kept (outside the studio folder). |
| `photos.sites` | Allowed photo sites, the start of a photo page's address, and the licences accepted from each. |
| `photos.look` | The ffmpeg filter that gives every photo one colour tone. Empty for none. |
| `photos.min_width` | Smallest accepted width in pixels after cropping. |

Kokoro and its Python packages are separate projects with their own licences, downloaded by `free-setup`; they are not part of this repository.

## Prices

| Setting | Meaning |
|---|---|
| `image.cost_quoted` | What the tool quotes per image. Used for the budget cap. |
| `image.cost_expected` | What it usually really charges. Used for estimates. |
| `clip.cost_per_second` | Clip price per second. |
| `voice.monthly_characters` | Voice allowance per month, if your plan has one. |

## Adding a new named provider to the engine

1. Add the name to `PROVIDERS` in `studio/pipeline.py`.
2. Add a branch to `voice_request`, `image_request` or `clip_request` that returns `(tool_name, request)` in that service's format.
3. Add its download host to `download_hosts` in your `studio.json` (or the presets).
4. Mention it in the matching skill (`episode-voiceover` or `asset-generator`).
5. Add a test in `tests/test_pipeline.py`.
