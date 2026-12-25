# Claude Code / Claude desktop

Read and follow `AGENTS.md`. It holds every rule for this studio.

Claude specifics:
- Install the skills once: `python3 studio/pipeline.py install-skills --agent claude` (copies `studio/skills` to `.claude/skills` and the agents (step-worker, fact-checker, reviewers) to `.claude/agents`, so they can run as sub-agents). Run it again after any skill changes; `doctor` tells you when.
- Use the `studio-orchestrator` skill first for anything about an episode.
- Connectors that help: ElevenLabs (voice), Leonardo (pictures), Canva (thumbnails), Claude in Chrome (finding music). Check them with `/mcp`.
- The Instagram Edits route (`editor.provider: instagram-edits`) works only in Claude Code on a Mac with the Edits app open.
