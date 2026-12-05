"""Pinned source locations and fail-closed probe assertions."""
from pathlib import Path
import subprocess

root = Path(__file__).resolve().parents[2]
gov = (root / "upstream/governance").resolve()
ag = (root / "upstream/agentic").resolve()
validator = gov / "tools/governance-validator/bin/Release/net8.0/GovernanceValidator.dll"
delivery = ag / "samples/delivery/bin/Release/net10.0/Delivery.dll"


def check(condition, message):
    if not condition:
        raise ValueError(message)


def command(*args, cwd=None, ok=True):
    result = subprocess.run(args, cwd=cwd, text=True, capture_output=True, timeout=60)
    check((result.returncode == 0) == ok and result.returncode >= 0,
          f"Unexpected exit {result.returncode}: {result.stdout} {result.stderr}")
    return result.stdout
