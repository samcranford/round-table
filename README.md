# Knights of the Round Table

A baseline repository in which every commit can be reviewed by a round table of configurable specialist agents.

- **Knights** are subagents that each review one domain. The knights can be seated or unseated based on a configuration file.
- **The herald** is the starting agent. It reads the staged diff and summons the knights whose keywords the change touches. Every knight reviews a commit only when the herald summons it.
- **The gate** is a Claude Code hook. `git commit` is refused until the herald and every knight it summoned have run on exactly what is staged and `/round-table` has approved it. Knights add blockers which can be overruled only with the user's approval.

The table is configured in `.claude/round-table.json`. Use `/add-knight` to create a knight; to change who sits at the table, set a knight's `seated` to `true` or `false`.

## Setup

Requires Claude Code, git and Python 3.9+. The tool has no runtime dependencies.

- New project: use this repository as a template.
- Existing project: copy the templates files into the project.

Then stage a change and run `/round-table` in Claude Code.

Development checks:

```
pip install -e ".[dev]"
pytest
flake8 tools tests
```

## Release

1. Set the new version in `pyproject.toml`.
2. Commit, then tag and push: `git tag vX.Y.Z && git push origin vX.Y.Z`.

## License

MIT. See [LICENSE](LICENSE).
