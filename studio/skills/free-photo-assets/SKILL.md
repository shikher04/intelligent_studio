---
name: free-photo-assets
description: Stage 4 of the studio pipeline when the owner chose free pictures. Find a real, free photo for every shot on Wikimedia Commons or Unsplash, log its licence, then turn the photos into moving clips with no credits. Use for the images and clips steps of a free-pictures episode, or to swap one photo.
---

# Free photo assets

Costs nothing. Two steps with an approval between them, as in the paid route: `images`, then `clips` (no `clips` step in `stills` mode). Never use a paid picture tool in a free-pictures episode.

## Where to look

| The shot shows | Site | Licence to pass |
|---|---|---|
| Real people, old places, documents, machines | commons.wikimedia.org | `Public domain`, `CC0` or `CC BY 4.0`, as the page says |
| Mood: streets, lamps, rain, books, landscapes, everyday objects | unsplash.com, filter "Free" | `Unsplash License` |
| A photo the owner gives you | none needed | `Supplied by owner` |

- Search by hand, a shot at a time, in the owner's browser if your app can use it. Otherwise give the owner the search words and let them save the photos.
- Do not script or scrape Unsplash, and do not use its API: its guidelines ask for non-automated use and hotlinked pictures, which a video cannot do.
- Skip Unsplash+ and iStock results. They are paid. Skip CC BY-SA, NC and ND; the studio refuses them. Allowed sites and licences are in `photos.sites` in `studio.json`.

## Step `images`

1. For each shot, pick one photo. It must show the right place and period, or be plain mood with nothing that dates it. Look for modern cars, wires, signs and clothes; crop them out or pick another.
2. A real person's photo is allowed only when the page says it is that person. Never let a stranger's photo pass as a real person.
3. Do not fake a match. If nothing honest fits, use a mood shot, or a place or object from the same period, and list the shot for the owner. If more than a third of the shots have no true match, stop and say the free route is weak for this story.
4. **Before downloading, show the owner the list once** (shot, photo, photographer, licence, site) and get their yes. One yes covers the list.
5. File each one:
   `photo <episode> 1A --file "<download>" --page "<the photo's own page>" --by "<photographer>" --licence "Unsplash License" --focus 0.5,0.6 --zoom 1.2 --brighten 1.2`
   `--focus` is what to keep in frame, across then down. `--zoom` crops tighter. `--brighten` lifts a dark photo. All photos get one shared colour tone (`photos.look`).
6. Run the quality review, then submit.

## Step `clips`

1. `photo-clips <episode>` makes a slow camera move from every photo, as long as its shot. The move is the shot's `camera`.
2. Run the quality review on the clips, then submit. Remaking is free: change the camera or the photo and run it again.

`photos/CREDITS.txt` is written for you. The `seo` step puts it in the video description.
