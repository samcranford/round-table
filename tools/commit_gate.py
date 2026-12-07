#!/usr/bin/env python3
"""Block git commit until the round table has reviewed exactly what is staged.

Modes
-----
(no argument)
    PreToolUse hook. Reads the tool call from stdin and exits 2 to block a git commit
    unless the herald and every knight it summoned ran on the staged diff, and
    /round-table approved it.
record
    SubagentStop hook. Notes that the herald or a knight finished, against the staged
    diff, and which knights the herald summoned.
approve
    Run by /round-table once no blocker is open. Refuses while a summoned knight has not run.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path

HERALD = "herald"
KNIGHT_PREFIX = "knight-"
NONE_SUMMONED = "No knights summoned"
# A summons line from the herald: "- networking: http, timeouts (inventory/prices.py)".
SUMMON_RE = re.compile(r"^\s*[-*]\s*([a-z0-9-]+)\s*:", re.M)
# git commit, also behind global options such as git -C dir commit.
COMMIT_RE = re.compile(r"\bgit(?:\s+-[cC]\s+\S+|\s+--?[\w-]+(?:=\S+)?)*\s+commit\b")
# -a/--all, alone or in a cluster like -am: it would commit unstaged, unreviewed changes.
ALL_RE = re.compile(r"\s(?:--all|-[A-Za-z]*a[A-Za-z]*)(?=\s|$)")


def git(*args: str) -> bytes:
    """Run a git command and return its raw output.

    Parameters
    ----------
    *args : str
        Git arguments.

    Returns
    -------
    bytes
        Standard output.
    """
    return subprocess.run(["git", *args], capture_output=True, check=True).stdout


def staged_hash() -> str | None:
    """Hash the staged diff, so a review covers exactly what will be committed.

    Returns
    -------
    str | None
        Hex sha256 of the staged diff, or None when nothing is staged.
    """
    diff = git("diff", "--cached", "--binary", "--no-color", "--no-ext-diff")
    return hashlib.sha256(diff).hexdigest() if diff else None


def root() -> Path:
    """Locate the repository root.

    Returns
    -------
    Path
        The git top-level directory.
    """
    return Path(git("rev-parse", "--show-toplevel").decode().strip())


def state_dir() -> Path:
    """Locate the review state directory.

    Returns
    -------
    Path
        The .round-table directory at the repository root.
    """
    return root() / ".round-table"


def seated_agents() -> dict:
    """Map seated knight names to their agent names.

    Returns
    -------
    dict
        Knight name to agent name, for seated knights only.
    """
    config = json.loads((root() / ".claude" / "round-table.json").read_text())
    return {k["name"]: k["agent"] for k in config["knights"] if k.get("seated")}


def record(payload: dict) -> None:
    """Note that the herald or a knight finished, against the current staged diff.

    Parameters
    ----------
    payload : dict
        SubagentStop hook input.
    """
    agent = payload.get("agent_type") or ""
    if agent == HERALD or agent.startswith(KNIGHT_PREFIX):
        write_record(agent, payload)


def write_record(agent: str, payload: dict) -> None:
    """Write the run record for the herald or a knight.

    Parameters
    ----------
    agent : str
        Subagent type, the herald or a knight.
    payload : dict
        SubagentStop hook input.
    """
    entry = {"diff": staged_hash()}
    if agent == HERALD:
        message = payload.get("last_assistant_message") or ""
        seated = seated_agents()
        summoned = [n for n in SUMMON_RE.findall(message) if n in seated]
        # An unreadable herald answer summons everyone: a missed review is the worse failure.
        if not summoned and NONE_SUMMONED not in message:
            summoned = list(seated)
        entry["summoned"] = summoned
    path = state_dir() / "ran" / f"{agent}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(entry) + "\n")


def ran_on(agent: str, digest: str) -> dict | None:
    """Check whether a subagent finished on the given staged diff.

    Parameters
    ----------
    agent : str
        Agent name.
    digest : str
        Staged-diff hash.

    Returns
    -------
    dict | None
        Its record when it ran on this diff, else None.
    """
    path = state_dir() / "ran" / f"{agent}.json"
    if not path.exists():
        return None
    entry = json.loads(path.read_text())
    return entry if entry.get("diff") == digest else None


def review_gap(digest: str) -> str | None:
    """Find what the review of the staged diff is still missing.

    Parameters
    ----------
    digest : str
        Staged-diff hash.

    Returns
    -------
    str | None
        What is missing, or None when the herald and every summoned knight ran.
    """
    herald = ran_on(HERALD, digest)
    if herald is None:
        return "The herald has not run on the staged changes. Run /round-table."
    seated = seated_agents()
    missing = [n for n in herald["summoned"] if n in seated and not ran_on(seated[n], digest)]
    if missing:
        return ("The herald summoned knights that have not reviewed the staged changes: "
                + ", ".join(missing) + ". Run them before approving.")
    return None


def check(command: str) -> str | None:
    """Decide whether a Bash command may run.

    Parameters
    ----------
    command : str
        The Bash command Claude is about to run.

    Returns
    -------
    str | None
        The reason to block, or None to allow.
    """
    match = COMMIT_RE.search(command)
    if not match:
        return None
    if ALL_RE.search(re.split(r"&&|\|\||;|\n", command[match.end():])[0]):
        return "Do not commit with -a/--all: stage the changes, run /round-table, then commit."
    digest = staged_hash()
    if digest is None:
        return None
    gap = review_gap(digest)
    if gap:
        return gap
    path = state_dir() / "approved"
    if not path.exists() or path.read_text().strip() != digest:
        return "The round table has not approved the staged changes. Run /round-table first."
    return None


def approve() -> str | None:
    """Record the staged diff as approved, once its review is complete.

    Returns
    -------
    str | None
        Why approval was refused, or None when it was recorded.
    """
    digest = staged_hash()
    if digest is None:
        return "Nothing is staged."
    gap = review_gap(digest)
    if gap:
        return gap
    path = state_dir() / "approved"
    path.parent.mkdir(exist_ok=True)
    path.write_text(digest + "\n")
    return None


def main() -> int:
    """Dispatch on the mode argument.

    Returns
    -------
    int
        Exit code; 2 tells Claude Code to block the tool call.
    """
    mode = sys.argv[1] if len(sys.argv) > 1 else "check"
    if mode == "approve":
        reason = approve()
        if reason:
            print(reason, file=sys.stderr)
            return 1
        return 0
    payload = json.load(sys.stdin)
    if mode == "record":
        record(payload)
        return 0
    reason = check((payload.get("tool_input") or {}).get("command", ""))
    if reason:
        print(reason, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
