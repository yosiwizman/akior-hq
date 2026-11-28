# AKIOR HQ

Portable organizational knowledge for existing Max Connection, ChatGPT, Claude and Codex. The runtime is a text-only skill, not an application, plugin server or new agent engine.

**Foundation, not an accepted release.** Start with [STATE.md](STATE.md), [standards/BASELINE.md](standards/BASELINE.md), [standards/roster.json](standards/roster.json) and [CLAUDE.md](CLAUDE.md).

Build checks (Python 3.12+, standard library only):
- `python tests/validate.py --partial` validates existing source and roster.
- `python tests/validate.py --lane legal` requires a complete assigned lane.
- `python tests/test_validate.py` exercises positive and negative fixtures.
- `python tests/validate.py --complete --build .build` requires all roles and produces a deterministic candidate folder and ZIP.

Only the advisor-approved release candidate belongs in distribution/akior-hq. No private records, credentials or raw machine evidence in this public repository. Public visibility is not a software license; no license choice has been made.
