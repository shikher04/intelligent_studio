---
name: thumbnail-caption-design
description: Design thumbnails and on-screen text for the channel's videos, short clips and carousels, in the brand from studio.json, with Canva or by hand. Use whenever the owner asks for a "thumbnail", "cover image", "on-screen text" or captions, or when a video is finished and has no thumbnail yet.
---

# Thumbnail and caption design

Stage 6, step `thumbnail`. It can run any time after the images are approved. Write the result to `final/thumbnail.png`, then submit. The look comes from `brand` in `studio.json` (background, accent colour, font, icon, title length); apply it to every thumbnail so the channel is recognisable.

## Composition

- One dramatic moment, not a summary of the whole video.
- Bold title text within `brand.thumbnail.title_words` words (3 to 5 if not set), high contrast. Test at about 120 px wide: that is how it is seen on a phone.
- A single focal face or object the eye lands on first. If the picture is busy, simplify it rather than adding text.

## On-screen text in the video

- Key facts, names and dates only, not sentences (viewers also hear the voice).
- Short enough to read while the shot is on screen (about 3 words per second).
- Same font and place across the whole channel.

## Sizes

- YouTube thumbnail: `thumbnail.width` x `thumbnail.height` (1280x720 by default).
- Carousel cover: 1080x1350. Vertical cover: 1080x1920.

## Making it

1. **Background:** reuse the strongest picture of the episode; it is already paid for. In a free-pictures episode, use one from `images/Photo_*.jpg`. A new generated picture costs credits, so ask first.
2. By `thumbnail.provider`:
   - **canva:** upload the background, create a design at the right size, add the title and brand elements as editable text and shapes. Make 2 versions with different titles. Keep one design as the series template and copy it for each episode.
   - **manual / other:** write the concept below and give the owner the background file and exact text, colour and font. They build it in any editor.
3. Show both versions. Save the one the owner picks as `final/thumbnail.png`.

The owner checks it at phone size, and checks the spelling of every name.

## Output

```
THUMBNAIL CONCEPT: [scene]
TITLE TEXT: "[words]"
STYLE NOTES: [brand specifics for this one]
FORMAT: [size]
```
