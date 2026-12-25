---
name: doubt-clearer
description: The layer between the studio pipeline and the owner. Use it every time you are about to ask the owner something, report a small fault, or offer options. It settles small doubts, logs them, and passes on only what is still unclear.
---

# Doubt clearer

Run every question through this before it reaches the owner (`channel.owner` in `studio.json`).

## 1. Is it theirs to decide?

Always ask, never settle these here:
- approving a step
- spending beyond the approved limit or the remake allowance
- any clip or voice remake (they cost much more than images)
- changing a fact, the angle, the story, a scene, or the voice
- publishing, uploading or deleting
- anything they already decided, if you want to go against it

Everything else is a small doubt. Go on.

## 2. Look for the answer, in this order

1. `studio.json` (`config show`), the stage's skill, `AGENTS.md`
2. `episodes/<episode>/decisions.md` and the approval notes in `manifest.json`
3. The approved script, fact list and shot list
4. How an earlier episode did it
5. For a detail of fact, place or period: one web search, if you can search

## 3. Second look

Still unsure? Pick the best option, then argue against it once. Could the owner undo this later for free or for the price of one image? Would they be surprised? If it can be undone and would not surprise them, it is clear.

Between two fair options, take the cheaper one. If equal, take the one closest to what they approved before.

## 4. Clear: do it

Do it, log it, carry on. Do not mention it until the step's summary.

`python3 studio/pipeline.py decide <episode> "<doubt>" --choice "<what you did>" --why "<short reason>"`

**Images:** a clear fault gets one automatic remake: lettering or numbers, a real person's face, a period or place mistake, black bars, the wrong style, or a missing main subject. Fix the prompt first, then:
`next-batch <episode> image --retry <ID> --auto "<fault>"`
The studio allows one per image and `auto_remakes_per_episode` per episode. If the second try fails too, keep the better one, log it, and list it in the summary.

A tiny flaw that a small crop or on-screen text can hide is not worth a remake. Log it as an assembly note with `issue`.

## 5. Not clear: hold it, then ask

- Carry on with everything that does not depend on it.
- Ask at the end of the step, all doubts together, at most 3.
- One line each: the doubt, your pick, the cost. Example: "2A sign still shows. Remake again (8 credits) or crop? I'd crop."
- Stop at once only if going on would waste money.
