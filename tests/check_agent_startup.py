"""Exercise the startup guidance emitters on each supported CI platform."""

import json
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
CHECKOUTS = ROOT / "upstream"
ENTRY_POINTS = {
    ROOT: "tools/agent_entry.py",
    CHECKOUTS / "agentic": "tools/agent_entry.py",
    CHECKOUTS / "governance": "scripts/agent_entry.py",
    CHECKOUTS / "ifx": "scripts/agent_entry.py",
    CHECKOUTS / "lingua": "tools/agent_entry.py",
}


def invoke(root, script, *mode):
    return subprocess.run(
        [sys.executable, "-X", "utf8", script, *mode],
        cwd=root,
        check=True,
        capture_output=True,
        encoding="utf-8",
        timeout=10,
    ).stdout.strip()


def check_entry_point(root, script):
    startup = invoke(root, script)
    gemini = json.loads(invoke(root, script, "--gemini"))
    guidance = gemini["hookSpecificOutput"]["additionalContext"]
    copilot = json.loads(invoke(root, script, "--copilot"))
    if "AGENTS.md" not in guidance or guidance != copilot["additionalContext"]:
        raise ValueError(f"{root.name}: inconsistent startup guidance")
    if startup != guidance:
        context = json.loads(startup)["hookSpecificOutput"]
        if context != {"hookEventName": "SessionStart", "additionalContext": guidance}:
            raise ValueError(f"{root.name}: invalid Codex or Claude Code startup guidance")
    print(f"Verified startup guidance for {root.name}")


if __name__ == "__main__":
    for checkout, entry_point in ENTRY_POINTS.items():
        check_entry_point(checkout, entry_point)
