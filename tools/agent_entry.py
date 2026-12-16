"""Emit the canonical vc.Framework startup guidance for agent harnesses."""

import argparse
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
START_HEADING = "## Start here"
FALLBACK = "vc.Framework: read AGENTS.md and framework-lock.json at the repository root."


def entry_text(root=ROOT):
    """Read the startup section without loading the rest of the guide."""
    try:
        lines = (root / "AGENTS.md").read_text(encoding="utf-8").splitlines()
        start = lines.index(START_HEADING) + 1
    except (OSError, ValueError):
        return FALLBACK

    section = []
    for line in lines[start:]:
        if line.startswith("## "):
            break
        section.append(line)
    guidance = "\n".join(section).strip()
    if not guidance:
        return FALLBACK
    return f"vc.Framework startup guidance. Read AGENTS.md for the complete instructions.\n\n{guidance}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--gemini", action="store_true", help="emit Gemini CLI hook JSON")
    modes.add_argument("--copilot", action="store_true", help="emit GitHub Copilot hook JSON")
    modes.add_argument("--text", action="store_true", help="print guidance for inspection")
    args = parser.parse_args()

    text = entry_text()
    if args.text:
        print(text)
    elif args.copilot:
        print(json.dumps({"additionalContext": text}))
    else:
        output = {"additionalContext": text}
        if not args.gemini:
            output["hookEventName"] = "SessionStart"
        print(json.dumps({"hookSpecificOutput": output}))


if __name__ == "__main__":
    main()
