---
name: episode-image-prompts
description: Stage 3 of the studio pipeline. Cut each scene into shots that match its audio, price the options, and write one image prompt (and one motion prompt in clips mode) per shot. Use for the shots step, or when asked for image prompts, video prompts, a shot list or a cost estimate.
---

# Episode image prompts

Read `studio.json` first: `visual_mode`, `brand.art_style`, `image`, `clip` and `visual_rules`.

## If the owner chose free pictures

`status` shows it. Every shot is then a real photo (`source` is `photo`) with a slow camera move, and nothing is paid.

- `compare` shows how many photos each shot length needs. Suggest 8 to 10 seconds, so there are fewer to find.
- `prompt`: in plain words, what the photo must show, the place and the year, and 2 or 3 search phrases. Think of what was really photographed.
- `clip_prompt`: leave empty. `camera`: only Dolly In, Dolly Out, Dolly Left, Dolly Right or Tilt Up. Vary it.
- In `03-image-prompts.md` list the shots and mark those where a true photo is unlikely. No character sheet and no cost.

The rest of this page is for the channel's own picture tool.

## 1. Choose the shot plan with the owner

**Every second of narration and silence has a picture under it.** In `clips` mode each shot is a moving clip as long as its audio; the studio refuses a shot list that breaks this. In `stills` mode each shot is one picture with a slow zoom.

Run `compare <episode>` and show the owner the table. With a per-second clip price, shot length hardly changes the cost; shorter shots only mean more cuts and more images. Ask for their balance on the picture tool if it does not show one, and check that it covers the total. Wait for their choice, then:
`plan-shots <episode> --seconds 8`

If the balance is too low, say by how much and stop. Offer to make the pictures in two parts, to wait for the credits to renew, or to switch to `stills` (`config set visual_mode stills`, then `plan-shots --fresh`) if the owner agrees.

This writes `03-shot-list.json` with every shot's ID, start, length and clip seconds filled in. Do not change those.

## 2. Fill in every shot

- `prompt`: setting, period, characters and action, camera framing, light and mood. The art style (`image.prompt_prefix`) and the "no text" ending (`image.prompt_suffix`) are added automatically.
- `clip_prompt` (clips mode): one camera move and small motions that can last the whole clip. For clips over 6 seconds, describe a beginning and an end so the movement does not run out. Never ask for sound.
- `camera` (clips mode): a name from `clip.camera_styles`. Vary it between neighbouring shots.
- `on_screen_text`: in `channel.text_language`, only where the script has it, on the shot being spoken at that moment.
- `source`: `ai`, or `manual` for a picture or clip the owner makes elsewhere at the same length (stock footage, screen recording, their own photo).

## Rules that hold for every channel

- No words, numbers or logos in a picture. They are added in editing.
- Real people appear only as silhouettes or from behind, unless `content_rules` says otherwise and the owner has the rights.
- Write a character sheet first and repeat each description word for word in every shot. Do the same for any object the AI draws badly.
- Check each scene against its time and place: clothes, vehicles, screens, buildings, plants, people.
- Signs, coins, gauges, ledgers and maps come back with gibberish. Use plain shapes or another object.
- Never circle a person seen from behind: the AI will invent a face.
- No two neighbouring shots with the same framing. Alternate wide, medium and close.
- Then apply every line of `visual_rules` in `studio.json`.

## 3. Write `03-image-prompts.md` and submit

Put the character sheet, the object descriptions and the period/place checklist first, then the prompts by scene, then the cost: shots, clip seconds against audio seconds, expected and quoted credits. Run the quality review on the prompts, fix what it finds, then submit. The owner approves the shots and the total together. That total becomes the episode's credit cap.
