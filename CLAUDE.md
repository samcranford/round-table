# Round table

Every commit in this repo is reviewed first by the round table: a herald agent triages the staged diff, and specialist knight agents review it.

## Rules
- Before any `git commit`, stage the changes and run `/round-table`. A PreToolUse hook blocks the commit until `/round-table` has approved exactly what is staged.
- Never commit with `-a`/`--all`; the reviewed diff must be the committed diff.
- Never overrule a blocker without the user's explicit approval through AskUserQuestion. An overrule's `Round-Table-Overruled:` trailer must be in the commit message.
- Run `python3 tools/commit_gate.py approve` only from `/round-table`, after the review has run and no blocker is open. Never write `.round-table/` any other way.
- To add a knight, use `/add-knight`. The user seats and benches knights by editing `seated` in `.claude/round-table.json`; never change seating on your own.

## How it fits together
- `.claude/round-table.json` is the table. Each knight has `seated`, `model`, and `keywords`. The herald matches the staged diff against the keywords and summons only the knights it touches; no knight skips the herald.
- `.claude/agents/` holds the herald and one `knight-<name>.md` per knight. Knights end their final message with one line per finding: id, severity, file:line, summary and fix.
- `tools/commit_gate.py` is the only code, stdlib-only. As a SubagentStop hook (`record`) it notes each herald and knight run against the staged diff's sha256, and which knights the herald summoned. `approve` and the PreToolUse commit check both refuse until the herald and every knight it summoned ran on the current staged diff.
