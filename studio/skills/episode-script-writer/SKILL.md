---
name: episode-script-writer
description: Stage 1 of the studio pipeline. Interview the owner, research the topic with sources, offer 2 or 3 angles, then write and fact-check the full script in English and the voiceover language. Use for the angle and script steps, or when asked to write or rewrite an episode script.
---

# Episode script writer

Two steps with an approval after each: `angle`, then `script`. Read `studio.json` first (`config show`): `channel` (niche, audience, tone, languages) and `content_rules` shape everything below.

## Step `angle`

**1. Intake. Ask before any research**, in one message, and only what the owner has not already said:
- Topic, and the playlist or series
- Target length (most explainers and stories run 5 to 10 minutes)
- Voiceover language, if different from `channel.voice_language`
- Free or paid, for the voice and for the pictures, if `status` shows NOT CHOSEN (the table is in `studio-orchestrator`). Record it with `choose`
- Which beats to cover. Offer a checklist that fits the niche, for example:
  - a company or product: the idea, the plan, building it, marketing, sales, what went wrong, the money, what it means today
  - history: the setting, the people, the conflict, the turning point, the aftermath
  - science or how-it-works: the question, the everyday example, how it works, the surprise, why it matters
  - a story for children: the character, the wish, the problem, the helper, the happy ending, the lesson

Write the answers to `01-intake.md`, with the beats as a checklist.

**2. Research.** Search the web if you can. Prefer primary sources (official records, filings, papers, archives, contemporary news). Check every claim that carries the story against two independent sources. Write `01-facts.md`:

| # | Fact | Date | Source link | Second source | Status |
|---|---|---|---|---|---|

Status is one of: Established, Single source, Disputed, Legend. Add a short list of nuances that must not be simplified away, and competing views where they exist. If you cannot search, say so plainly and ask the owner for sources; never invent a source. For fiction, write the story bible (characters, setting, rules of the world) instead.

**3. Angles.** Write 2 or 3 to `01-angles.md`. Each has the hook in one sentence, why the audience in `channel.audience` would lean in, 5 strong visual moments, and what it leaves out. Recommend one.

Submit. The owner picks the angle.

## Step `script`

Read `channel/learnings.md` first, if it exists. The order matters: openings, English, voiceover language, polish, fact check, length. The owner approves once, at the end.

**0. Openings.** Write 3 to 5 different openings (the first 15 seconds, in English) to `02-hooks.md`, labelled A, B, C. Different ideas, not one idea reworded. The `hook-judge` agent scores them and picks one. Scene 1 must open with the pick, word for word. (Skip if `script_reviews` in `studio.json` leaves out `hooks`.)

**1. English first**, in `02-script-en.md` (the working copy, also used for thumbnails and SEO). Structure: Hook (first 30 seconds), Story Build, Climax or Reveal, Takeaway, Call to action. Cover every ticked beat. Use the tone in `channel.tone`.

**2. Then the voiceover language**, in `02-script-<lang>.md`. Write it to be spoken, not translated line by line. If the voiceover is English, this is the same file as step 1.

Use exactly this layout. The studio reads it:

```
[SCENE 1] The scooter in the rain
[VOICEOVER]
Spoken words only. [PAUSE] More spoken words. [BUILD SLOWLY] The next line.
[ON-SCREEN TEXT] Mumbai, 2003
```

- Scenes number 1, 2, 3 without gaps. Aim for 13 to 40 seconds of speech each.
- `[PAUSE]` and `[BUILD SLOWLY]` go inline. `[ON-SCREEN TEXT]` is in `channel.text_language` and short.
- If `voice.spell_out_numbers` is true, write numbers and years as words. Digits are misread.
- Optional signature: end the scene before the climax with `[SILENCE 2]`. It must be the last thing in that scene.

**3. Polish.** For any voiceover language other than English, the `language-polisher` agent writes `reviews/language.json`. Make each change and set `"done": true`, or keep your line with a reason in `kept` and set it done. (Skip if `script_reviews` leaves out `language`.)

**4. Fact check, by someone else.** Do this last: any later change to a script needs another check. While writing, word any claim resting on one source as "reportedly" (or the equivalent in the voiceover language), and drop any figure you cannot support. Then hand the script to the `fact-checker` (`studio/agents/fact-checker.md`), a separate agent that did not write it. It writes `reviews/facts.json` and `02-factcheck.md`. Fix every `soften`, `fix` and `drop`, set `"done": true` on each, and have the changed lines checked again. `submit` refuses the script until this is done. If your app has no sub-agents, run the check as a separate pass that reads only the files the fact-checker lists, and tell the owner it was not independent.

**5. Length.** If the voice tool has a monthly allowance, read what is left, then run `voice-plan <episode> --remaining <n>`. Fix what it flags. If the script does not fit, give the shortfall and the choices: shorten it, wait for the reset, or split across two months. Do not cut beats silently.

Submit. Tell the owner the picked opening and the runner-up in one line each, and anything the fact-checker changed. The owner approves the script. Ask them to read the hook and the climax aloud once.
