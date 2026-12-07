"""Tests for tools/commit_gate.py against a throwaway git repository."""

from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools"))

import commit_gate  # noqa: E402


def git(*args: str) -> None:
    """Run git in the current test repository.

    Parameters
    ----------
    *args : str
        Git arguments.
    """
    subprocess.run(["git", *args], check=True, capture_output=True)


@pytest.fixture(autouse=True)
def repo(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Create a git repository with the shipped table and one staged file.

    Parameters
    ----------
    tmp_path : Path
        Pytest temporary directory.
    monkeypatch : pytest.MonkeyPatch
        Used to change directory for the test.

    Returns
    -------
    Path
        Repository root.
    """
    monkeypatch.chdir(tmp_path)
    git("init", "-q")
    (tmp_path / ".claude").mkdir()
    shutil.copy(REPO / ".claude" / "round-table.json", tmp_path / ".claude")
    (tmp_path / "app.py").write_text("print('hi')\n")
    git("add", "app.py")
    return tmp_path


def finish(agent: str, message: str = "No findings.") -> None:
    """Simulate the SubagentStop hook for a subagent that just finished.

    Parameters
    ----------
    agent : str
        Subagent type.
    message : str
        Its final message.
    """
    commit_gate.record({"agent_type": agent, "last_assistant_message": message})


def full_review(summoned: tuple[str, ...] = ("security", "correctness")) -> None:
    """Run the herald and every knight it summons, then approve.

    Parameters
    ----------
    summoned : tuple[str, ...]
        Knights the herald summons.
    """
    lines = "\n".join(f"- {k}: logic (app.py)" for k in summoned) or "No knights summoned."
    finish("herald", lines)
    for name in summoned:
        finish("knight-" + name)
    assert commit_gate.approve() is None


def test_commit_allowed_after_full_review() -> None:
    """A commit passes once the herald and its summoned knights ran and it was approved."""
    assert commit_gate.check("git commit -m 'msg'") is not None
    full_review()
    assert commit_gate.check("git commit -m 'msg'") is None


def test_approve_refuses_before_herald() -> None:
    """Approval needs the herald to have run on the staged diff."""
    assert "herald" in commit_gate.approve()


def test_summoned_knight_must_run() -> None:
    """A knight the herald summoned but nobody ran blocks approval and the commit."""
    finish("herald", "- security: secrets (app.py)\n- networking: http (app.py)")
    finish("knight-security")
    assert "networking" in commit_gate.approve()
    assert "networking" in commit_gate.check("git commit -m 'msg'")
    finish("knight-networking")
    assert commit_gate.approve() is None


def test_herald_summoning_nobody_allows_approval() -> None:
    """When the herald summons no knights, approval needs nothing more."""
    full_review(summoned=())
    assert commit_gate.check("git commit -m 'msg'") is None


def test_unreadable_herald_summons_every_seated_knight() -> None:
    """A herald answer with no summons lines requires every seated knight."""
    finish("herald", "I looked at the diff.")
    gap = commit_gate.approve()
    for name in ("security", "correctness", "maintainability", "ui-ux", "networking"):
        assert name in gap
    assert "performance" not in gap


def test_herald_cannot_summon_benched_knight() -> None:
    """Benched or unknown names in the herald's answer are ignored."""
    finish("herald", "- data: sql (app.py)\n- dragon: fire (app.py)\n- security: secrets (app.py)")
    finish("knight-security")
    assert commit_gate.approve() is None


def test_changing_staged_diff_needs_new_review(repo: Path) -> None:
    """Changing what is staged after review blocks the commit again.

    Parameters
    ----------
    repo : Path
        Test repository.
    """
    full_review()
    (repo / "app.py").write_text("print('changed')\n")
    git("add", "app.py")
    assert commit_gate.check("git commit -m 'msg'") is not None


@pytest.mark.parametrize("command", [
    "git commit -a -m x", "git commit -am x", "git commit --all -m x",
    "cd sub && git commit -am x",
])
def test_blocks_commit_all(command: str) -> None:
    """Committing with -a or --all is blocked even when approved.

    Parameters
    ----------
    command : str
        The Bash command.
    """
    full_review()
    assert "-a" in commit_gate.check(command)


@pytest.mark.parametrize("command", [
    "git commit -m 'add a feature'", "git -C . commit -m x", "git commit --amend --no-edit",
])
def test_allows_approved_commit_forms(command: str) -> None:
    """Ordinary commit forms pass once approved.

    Parameters
    ----------
    command : str
        The Bash command.
    """
    full_review()
    assert commit_gate.check(command) is None


@pytest.mark.parametrize("command", ["ls", "git status", "git log --grep commit"])
def test_ignores_other_commands(command: str) -> None:
    """Commands other than git commit pass straight through.

    Parameters
    ----------
    command : str
        The Bash command.
    """
    assert commit_gate.check(command) is None
