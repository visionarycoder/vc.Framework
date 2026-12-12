"""Reject project-instance references so the framework stays stand-alone.

The framework is the root of a stand-alone governance framework (see the
principle in README.md): it names no consuming project and embeds no
machine-specific paths. The deny patterns below are structural only; the
quality of examples and domain wording stay under human review. Documented
exceptions live in tools/purity-allowlist.json (one entry per path with a
reason); the checker skips that configuration file when scanning.

Usage: python tools/check_purity.py
Exit 0 when clean; 1 on violations; 2 on repository errors.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ALLOWLIST = ROOT / "tools" / "purity-allowlist.json"

# Assembled at runtime so this file does not match its own deny patterns.
_INSTANCE = "G" + "amer"

DENY = [
    (re.compile(r"vc\.App\b"), "project-instance repository or name reference"),
    (re.compile(rf"\b{_INSTANCE}\b"), "project-instance name reference"),
    (re.compile(r"[A-Za-z]:[\\/](?:Users|dev)(?:[\\/]|$)"), "machine-specific absolute path"),
]

SKIP_TOP_LEVEL = {"upstream"}  # pinned third-party checkouts are vendored inputs, not framework content


def tracked_files():
    try:
        result = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True,
                                timeout=60, check=True)
    except subprocess.CalledProcessError as error:
        print(f"git ls-files failed: {error}", file=sys.stderr)
        return None
    return [line for line in result.stdout.splitlines() if line]


def load_allowlist():
    if not ALLOWLIST.exists():
        return []
    data = json.loads(ALLOWLIST.read_text(encoding="utf-8"))
    return [{"path": entry["path"], "reason": entry.get("reason", ""),
             "patterns": [re.compile(pattern) for pattern in entry.get("patterns", [])]}
            for entry in data.get("entries", [])]


def main():
    files = tracked_files()
    if files is None:
        return 2
    allowlist = load_allowlist()
    violations = []
    for rel in files:
        if rel == "tools/purity-allowlist.json" or Path(rel).parts[0] in SKIP_TOP_LEVEL:
            continue
        try:
            text = (ROOT / rel).read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue  # binary or unreadable content is not framework prose
        for number, line in enumerate(text.splitlines(), start=1):
            for pattern, reason in DENY:
                for match in pattern.finditer(line):
                    excused = any(entry["path"] == rel
                                  and any(allowed.search(match.group(0)) for allowed in entry["patterns"])
                                  for entry in allowlist)
                    if not excused:
                        violations.append(f"{rel}:{number}: {reason}: {match.group(0)}")
    if violations:
        print("\n".join(violations))
        print(f"{len(violations)} purity violation(s). The framework names no consuming project "
              "and embeds no machine-specific paths; see README.md and tools/purity-allowlist.json.")
        return 1
    print("Purity check passed: no project-instance references and no machine-specific paths.")
    return 0


if __name__ == "__main__":
    sys.exit(main())