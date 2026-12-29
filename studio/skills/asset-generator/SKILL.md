---
name: asset-generator
description: Stage 4 of the studio pipeline. Generate the approved images, then the clips, with the channel's picture tool (Leonardo, any other tool, or by hand) in safe batches, log every credit and collect the files. Use for the images and clips steps, or to redo a single image or clip.
---

# Asset generator

This is for the channel's own picture tool. If the owner chose free pictures, use `free-photo-assets` instead.

Two steps with an approval between them, because a clip costs many times more than an image: `images`, then `clips`. In `stills` mode there is no `clips` step.

## The loop, for both

1. `next-batch <episode> image` (or `clip`). It prints up to `batch_size` ready requests, each with a `save_as` path, and the batch cost.
2. Make each item with the provider in `image.provider` / `clip.provider`:
   - **leonardo:** for the first batch of each kind, check one request with `get_generation_cost`; if the price differs, stop and tell the owner. Send each `request` to Leonardo `generate` unchanged. Never more than about 8 waiting at once.
   - **other** (any tool your app can call): translate the neutral `request` (prompt, size, seconds, start image, camera) into that tool's call, keeping every value.
   - **manual:** give the owner the prompts in a numbered list with the `save_as` name for each. They make the pictures on any website and save them in the episode folder under those names.
3. Record each as soon as it is sent, before sending the next:
   `record <episode> image 1A --status submitted --generation-id <id> --cost <credits charged>`
4. Wait for it (poll the tool; never resubmit because a result is slow).
5. Record the result: `record <episode> image 1A --status complete --asset-id <id> --url "<file link>" --cost <credits>`. Leonardo clips need that asset ID as their first frame. Then `fetch <episode>`.
   For a file the owner saved by hand: `record <episode> image 1A --status complete --generation-id manual --cost <credits or 0>`.
6. Next batch, until `left_after_this_batch` is 0.

## Images

- Look at every image after each batch. Send faults through `doubt-clearer`: it allows one automatic remake for a clear fault. Do not stop between batches to report them.
- When all are done, run the quality review (see `studio-orchestrator`) before you submit. This is the last cheap point before clips.
- The owner checks every image at the end. After that, redo only the ones they name.

## Clips

- Start only when `images` is approved. If an image was replaced, record its new asset ID first.
- Send the duration exactly as printed. It is matched to the audio. `submit` measures every clip and refuses one shorter than its narration.
- `manual` clips: the owner saves them as `clips/Clip_<ID>.mp4` and adds a line to `CREDITS.txt` saying where each came from.
- When all are done, run the quality review on the clips before you submit. Clips may arrive with sound; assembly mutes them.

## When something fails

Record it as `failed` with `--note "<reason>"`. For an image, use `doubt-clearer`. For a clip, tell the owner; after their yes, `next-batch <episode> clip --retry 3B` prints a fresh request. If the prompt was the reason, change it in the shot list first.
