# Contributing

- Keep the engine dependency-free (Python 3.8+ standard library) and working on macOS, Windows and Linux.
- Every change to `studio/pipeline.py` comes with a test in `tests/`. Run `python3 -m unittest discover tests` before a pull request.
- Skills are written in short, plain sentences and must not assume one channel, niche, language or tool. Channel-specific rules belong in `studio.json` (`content_rules`, `visual_rules`) or a preset in `examples/`.
- Never weaken a gate: approvals come only from the owner's words, and nothing spends before its gate is open.
