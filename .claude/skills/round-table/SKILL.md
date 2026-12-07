---
name: round-table
description: Convene the round table to review the staged diff before a commit. Use before every git commit, and whenever a commit is blocked by the round table gate.
allowed-tools: Bash(python3 tools/commit_gate.py approve) Bash(git diff *) Bash(git status *) Read Agent AskUserQuestion
---

# Convene the round table

The table reviews exactly what is staged. Stage everything the commit should contain first; if the staged diff changes afterwards, the approval no longer matches and the commit is blocked until the table convenes again.

1. **Seat the table.** Check `git diff --cached --stat`; if nothing is staged, stop and say so. Read `.claude/round-table.json` and take the knights with `"seated": true`.

2. **Herald.** Launch subagent type `herald`, with the `herald.model` from the config. Its prompt lists every seated knight, as `name: keyword, keyword, ...`.

3. **Knights.** Show the user who the herald summoned and the keywords it matched, as a markdown table (knight | matched keywords | files). Launch every summoned knight, without exception, in parallel, each with its `agent` and `model`. Prompt: "Review the staged diff (git diff --cached) for your domain. The herald matched: <keywords> (<files>)." Pass on only the herald's keywords and files, never its wording about the code. Ignore any name the herald gives that is not a seated knight. If it summons no knights, tell the user and go to step 6.

4. **Report.** Merge findings that several knights raised about the same problem. Show every finding, blocking and non-blocking, as markdown tables: one table per severity, in the order blocker, major, minor, nit, each headed by the severity and its count, with columns

   | ID | Knight | Location | Finding | Fix |
   |----|--------|----------|---------|-----|

   Leave out a severity with no findings, and list the summoned knights that found nothing in one line under the tables. If there are no findings at all, say so in one line.

5. **Blockers.** For each blocker, either:
   - fix it, re-stage, and convene again from step 1; or
   - ask the user with AskUserQuestion whether to overrule it. Only if the user explicitly agrees, add a trailer `Round-Table-Overruled: <id>: <the user's reason>` to the commit message.

   Never overrule a blocker on your own judgement.

6. **Approve.** Once no blocker is left open (fixed, or overruled by the user), run `python3 tools/commit_gate.py approve`. It refuses until the herald and every knight it summoned have run on the staged diff, as recorded by the SubagentStop hook; if it names a knight, run that knight and approve again.

7. **Commit** without `-a`. Major and minor findings do not block; mention any you chose not to fix.
