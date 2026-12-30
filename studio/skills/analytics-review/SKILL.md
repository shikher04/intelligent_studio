---
name: analytics-review
description: Stage 10 of the studio pipeline. Read an episode's YouTube numbers, find where viewers leave, and turn it into one or two changes for the next episode. Use for the review step, or when the owner shares analytics or asks why a video did well or badly.
---

# Analytics review

Best 7 days or more after publishing. Earlier numbers mislead; say so and offer to wait.

## 1. Get the numbers
Ask for these from YouTube Studio, Analytics (a screenshot is fine), or open Studio in their browser if they ask you to:
- Views, impressions, click-through rate, average view duration, new subscribers
- The audience retention curve: the exported file, or 6 to 10 points read from it
- Where viewers came from

Never guess a missing number. Leave it out.

## 2. Match the curve to the scenes
`retention <episode> --csv <file>` or `retention <episode> --points "0:00=100,0:30=62,1:00=50,2:30=38,5:00=22"`
It shows what each scene lost. Then open the script and look at the two weakest scenes: what is on screen, what is said, is it slow, repeated or confusing? If scenes were moved in the editor, say the match is rough.

## 3. Write `10-analytics.md`
- The numbers, in one small table, next to the earlier episodes if they have a review
- **Title and thumbnail:** impressions and click-through rate
- **Opening:** how many are left at 0:30
- **Weakest scenes:** what probably went wrong. Say "probably": one video proves little
- **Do next time:** at most two changes, each something the next script or thumbnail can really do

With few views (under about 500), say the numbers are too small to conclude much.

## 4. Submit
The owner approves the changes. Then add one line for each to `channel/learnings.md` (date, episode, lesson, how sure). Keep at most 15 lines; drop a lesson when newer numbers disagree. The hook-judge, the script writer and the topic planner read this file.
