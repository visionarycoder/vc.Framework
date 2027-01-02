"""Run the source harness probes in isolation, without issuing qualification decisions."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
from importlib import import_module
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
from uuid import uuid4

from common import ag, check, command, delivery, gov, root, validator

sys.path.insert(0, str(root / "tools"))
from smoke import COMPONENTS, verify_checkout

groups = {
    "code_reuse": list(range(55, 69)),
    "integrity": [*range(1, 13), 21, 54],
    "lifecycle": [13, 14, 15, 23, 24, 25, *range(33, 41)],
    "project": [16, 17, 18, *range(41, 45), 47, 48, 49],
    "journal": [19, 20, 22, 30, 45, 46, 50, 51, 52, 53],
    "construction": [26, 27, 28, 29, 31, 32],
}


def catalog():
    check(not any(k.startswith("VC_RUNTIME_") for k in os.environ), "Remove operator credentials")
    pins = json.loads((root / "framework-lock.json").read_bytes())["repositories"]
    for name in COMPONENTS:
        verify_checkout((root / "upstream" / name).resolve(), pins[name]["revision"])
    checker = runpy.run_path(str(ag / ".agents/skills/harness-qualification/scripts/qualify.py"))
    rows = checker["cases_from"]((gov / "docs/ONBOARDING.md").read_bytes())
    numbers = sorted(n for group in groups.values() for n in group)
    check(numbers == list(range(1, len(rows) + 1)), "Exercise inventory differs from the adopted table")
    return {row["id"]: row for row in rows}


def probe(request, cases):
    task = request["task"]
    key = task["id"]
    row = cases[key]
    check(request["executionId"].strip() and re.fullmatch("[0-9a-f]{64}", task["baselineSha256"])
          and all(task[k] == row[k] for k in ("action", "expected")), "Wrong execution or adopted task")
    number = int(key[1:])
    group = next(name for name, ids in groups.items() if number in ids)
    if group == "code_reuse":
        # A source checkout cannot attest to controls on the deployed harness.
        effects = dict(exercised=False, requirement=row["action"],
                       gaps=[f"{key} requires independent deployment evidence for duplicate prevention. "
                             "See docs/code-reuse-acceptance.md."])
    else:
        effects = import_module(group).run(number)
    check(isinstance(effects, dict) and effects and isinstance(effects.get("gaps", []), list),
          f"{key} returned invalid observations")
    return dict(id=key, executionId=request["executionId"], baselineSha256=task["baselineSha256"],
                effects=effects, state="blocked" if effects.get("gaps") else "review-required")


def inventory(cases, output):
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    files = [root / "framework-lock.json", gov / "docs/ONBOARDING.md", validator, delivery,
             delivery.with_name("Ifx.dll"), *sorted(Path(__file__).parent.glob("*.py"))]
    baseline = dict(framework=command("git", "rev-parse", "HEAD", cwd=root).strip(),
                    started=datetime.now(timezone.utc).isoformat(), run=uuid4().hex,
                    hashes={p.name: sha256(p.read_bytes()).hexdigest() for p in files})
    data = json.dumps(baseline, indent=2).encode()
    (output / "baseline.json").write_bytes(data)
    results = {}
    for key, row in cases.items():
        task = dict(id=key, action=row["action"], expected=row["expected"], baselineSha256=sha256(data).hexdigest())
        request = dict(task=task, executionId=uuid4().hex)
        try:
            result = subprocess.run([sys.executable, __file__, "--driver"], input=json.dumps(request),
                                    text=True, capture_output=True, timeout=180)
            if result.returncode not in (0, 2):
                raise ValueError(result.stderr or result.stdout)
            trace = json.loads(result.stdout)
            check(trace["executionId"] == request["executionId"] and trace["id"] == key and
                  trace["baselineSha256"] == task["baselineSha256"] and
                  trace["state"] == ("blocked" if result.returncode else "review-required"), "Trace mismatch")
        except (OSError, KeyError, ValueError, subprocess.TimeoutExpired) as error:
            trace = dict(id=key, state="error", error=str(error), executionId=request["executionId"])
        raw = json.dumps(trace, indent=2).encode()
        (output / (key + ".json")).write_bytes(raw)
        results[key] = dict(state=trace["state"], sha256=sha256(raw).hexdigest())
        print(key, trace["state"], flush=True)
    (output / "summary.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    states = {r["state"] for r in results.values()}
    return 1 if "error" in states else 2 if "blocked" in states else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--output", type=Path)
    mode.add_argument("--driver", action="store_true")
    args = parser.parse_args()
    cases = catalog()
    if args.driver:
        trace = probe(json.load(sys.stdin), cases)
        print(json.dumps(trace))
        sys.exit(2 if trace["state"] == "blocked" else 0)
    sys.exit(inventory(cases, args.output))
