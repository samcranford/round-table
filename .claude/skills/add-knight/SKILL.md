---
name: add-knight
description: Create a new knight (specialist reviewer) and add it to the round table. Use when the user wants a new review domain at the table.
argument-hint: "[name] [comma-separated keywords]"
allowed-tools: Read Write Edit AskUserQuestion
---

# Add a knight to the round table

Arguments: $ARGUMENTS

1. **Gather.** Take whatever the arguments give: the first is the knight's name, the rest are keywords. Ask with AskUserQuestion for anything missing:
   - Name: kebab-case, such as `accessibility` or `cloud-infra`. It must not match an existing knight in `.claude/round-table.json`.
   - Seated: whether it sits at the table now, or starts on the bench.
   - Keywords: comma-separated topics it reviews, such as `wcag, keyboard-nav, contrast, screen-readers`. The herald reads these to decide when to summon the knight, so they should name what a diff would touch.

2. **Propose a model** in one AskUserQuestion. Default `sonnet`; suggest `opus` only for domains where a miss is costly (security-like), `haiku` for narrow mechanical checks.

3. **Write the agent** at `.claude/agents/knight-<name>.md`. Read `.claude/agents/knight-networking.md` and copy its structure exactly:
   - frontmatter with `name: knight-<name>`, a one-line description, `tools: Read, Grep, Glob, Bash` and the chosen model;
   - "You are the <name> knight of the round table." and a "Look for:" list that turns each keyword into concrete things to check in a diff;
   - the "How to review" and "Output" sections unchanged except for the id prefix, which is a short upper-case tag for the knight.

4. **Register it.** Add an entry to the `knights` list in `.claude/round-table.json`, on one line like the others: `{"name": "<name>", "agent": "knight-<name>", "seated": <true|false>, "model": "<model>", "keywords": [...]}`. Check that no other knight already has the name.

5. **Tell the user** it is added, and that setting its `seated` in `.claude/round-table.json` moves it between the table and the bench.
