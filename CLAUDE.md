@AGENTS.md

# Claude Code notes

- Run one test file while iterating, for example `.venv/bin/python -m pytest tests/test_routes.py -q`.
  Always run the full suite and mypy before reporting a change done.
- Do not edit the `version` field in `pyproject.toml`, `__version__` in `src/gyvar/__init__.py`, or the
  release manifest. Those are maintainer decisions made through release-please.
- If a test under `tests/test_signing.py` fails, report it to the user before changing anything.
