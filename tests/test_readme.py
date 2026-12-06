"""P16.5: README describes the current Claude Code flow and verify/E2E commands."""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = (ROOT / "README.md").read_text(encoding="utf-8")


def test_old_antigravity_section_is_gone() -> None:
    assert "Antigravity" not in README


def test_claude_code_flow_names_the_commands_and_hooks() -> None:
    assert "## Claude Code ile otonom çalışma" in README
    for command in ("/autopilot", "/phase-gate", "/unblock"):
        assert command in README
        assert (ROOT / ".claude" / "commands" / f"{command[1:]}.md").is_file()
    assert "CLAUDE.md" in README
    assert ".claude/settings.json" in README
    assert "APPROVED:" in README


def test_verify_command_matches_scripts_verify() -> None:
    assert "pytest -q -n auto --dist loadfile" in README


def test_e2e_section_mentions_ci_and_linux_baselines() -> None:
    assert "npm run test:e2e" in README
    assert "-linux.png" in README
    assert "mcr.microsoft.com/playwright" in README
