# Adding a step

Ask your agent: "Add a step for <what you want>". It follows the steps below; you can also do them yourself.

1. Agree five things: the step's id and title, its skill, the files it reads, the files it writes, and what the owner approves.
2. Add one entry to `studio/stages.json`:

       {"id": "community_post", "stage": 8, "title": "Community post", "skill": "community-post",
        "needs": ["final"], "reads": ["02-script-en.md"], "writes": ["08-community.md"],
        "approve": "The post text and picture", "optional": true}

   `needs` are steps that must be approved first. `writes` are files that must exist and be non-empty before the step can be submitted (`*` and `{lang}` are allowed). `optional: true` lets a channel turn it off.
3. Write `studio/skills/community-post/SKILL.md` with a `name` and `description` at the top, like the other skills.
4. Run `python3 studio/pipeline.py doctor`, then `install-skills --agent claude` (or `codex`) if your app reads skills from its own folder.

Steps that publish or spend money always keep a gate.

For checks beyond "the file exists", add a function to `CHECKS` in `studio/pipeline.py` and a test.
