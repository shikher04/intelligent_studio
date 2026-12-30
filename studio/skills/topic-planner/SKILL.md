---
name: topic-planner
description: Keep the channel's list of video ideas, score them, and plan the posting calendar. Use when the owner asks what to make next, gives a new idea, or asks for a content plan, calendar or schedule.
---

# Topic planner

For the whole channel, not one episode. The list is `channel/topics.json`. Change it only with the commands.

    python3 studio/pipeline.py topics
    python3 studio/pipeline.py topics add "How tea came to India" --hook 4 --demand 5 --sources 5 --visuals 4 --playlist "Everyday things" --why "one line"
    python3 studio/pipeline.py topics plan --count 4
    python3 studio/pipeline.py topics set 3 --status making --date 2027-01-14

## Marks, 1 to 5
- `hook`: is there one surprising moment that needs no background?
- `demand`: do people look for it? Search the web and YouTube: recent videos with many views on small channels are a good sign. Say what you looked at. Without a look, give at most 3.
- `sources`: two independent sources for the main story?
- `visuals`: real photos for the free route, or scenes that draw well for the paid one?

The studio works out the score. Never write a score yourself.

## When the owner asks "what next?"
1. Read `channel/learnings.md` if it exists. Lower or raise marks only for a reason found there.
2. Fewer than 6 ideas left: research 5 to 8 new ones, a mix of the channel's playlists, and add them.
3. Show the top 3: title, score, the hook in one line, and free or paid pictures. Say which you would make.
4. When they pick, `topics set <id> --status making`, then start the episode with the orchestrator. After publishing, `--status done`.

`plan` gives dates on the posting days in `studio.json` (`posting.days`, 0 is Monday; `posting.every_days`). Show the calendar; the owner may move any date. These are plans only: nothing is uploaded.
