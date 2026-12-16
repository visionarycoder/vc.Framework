"""Check selected component contracts on exact, clean checkouts."""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

from framework import ROOT, digest, manifest, require, verify_hydrated_checkout

LOCK = ROOT / "compatibility-lock.json"
CHECKS = {
    "ifx-instructions": ("ifx", "agentic"),
    "governance-references": ("agentic", "governance"),
    "language-conformance": ("agentic", "lingua"),
    "language-mapping": ("governance", "lingua"),
}
MAPPING = "docs/software-delivery-governance/messaging/lingua-state-mapping.md"
TRANSITION = re.compile(r"^\| ([^|\r\n]+?) \| \x60(state\.[a-z]+)\x60 \|$", re.M)


def run(root, *command):
    print(f"{root.name}: {subprocess.list2cmdline(map(str, command))}", flush=True)
    subprocess.run(command, cwd=root, check=True)


def rejects(root, expected, *command):
    result = subprocess.run(command, cwd=root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            text=True, check=False)
    require(result.returncode != 0 and expected.lower() in result.stdout.lower(),
            f"Expected rejection {expected!r}, got exit {result.returncode}: {result.stdout}")
    print(f"Rejected incompatible input: {expected}", flush=True)


def verify_mapping(document, spec):
    import yaml

    transitions = TRANSITION.findall(document)
    require(transitions and len(transitions) == len({name for name, _ in transitions}),
            "Missing or duplicate Governance transition mappings")
    states = yaml.safe_load((spec / "ontology/software/concepts/states.yaml").read_text(encoding="utf-8"))
    workflow = yaml.safe_load((spec / "ontology/software/workflow/v1.yaml").read_text(encoding="utf-8"))
    task_states = {state["id"] for state in states["concepts"] if state["name"] in workflow["taskLifecycle"]}
    for profile in ("wire", "human"):
        lexicon = yaml.safe_load((spec / f"lexicons/{profile}/v1.yaml").read_text(encoding="utf-8"))
        tokens = {entry["concept"]: entry["token"] for entry in lexicon["mappings"]}
        for transition, state in transitions:
            require(state in task_states and tokens.get(state), f"{transition}: unavailable {profile} Task state {state}")
    print(f"Verified {len(transitions)} committed Governance transitions in both profiles.", flush=True)


def verify(check, paths, pins, fixtures):
    if check == "ifx-instructions":
        run(paths["ifx"], "node", "scripts/tests/instructions.test.js", paths["agentic"])
        return
    if check == "governance-references":
        agentic, governance = paths["agentic"], paths["governance"]
        run(agentic, sys.executable, "tests/governance_links.py", governance)
        command = (sys.executable, "tools/check_role_skills.py", "--catalog")
        run(governance, *command, agentic / ".agents/skills")
        rejects(governance, "has no SKILL.md", *command, fixtures)
        return

    lingua = paths["lingua"]
    revision = pins["lingua"]["revision"]
    spec = fixtures / "spec"
    run(lingua, sys.executable, "tools/export_spec.py", spec, "--revision", revision,
        "--ontology", "Ont.Software.v1", "--profile", "wire", "--profile", "human")
    sha = digest((spec / "export-manifest.json").read_bytes())
    print(f"Selected Lingua export manifest SHA-256: {sha}", flush=True)
    if check == "language-conformance":
        command = (sys.executable, "tools/lingua_validate", "--lingua-checkout", lingua, "--lingua-revision",
                   revision, "--spec", spec, "--manifest-sha256")
        corpus = lingua / "tests/message_corpus.json"
        run(paths["agentic"], *command, sha, "--corpus", corpus)
        incompatible = "0" * 64 if sha != "0" * 64 else "1" * 64
        rejects(paths["agentic"], "digest", *command, incompatible, "--corpus", corpus)
    else:
        document = (paths["governance"] / MAPPING).read_text(encoding="utf-8")
        verify_mapping(document, spec)
        state = TRANSITION.search(document)[2]
        try:
            verify_mapping(document.replace(state, "state.incompatible", 1), spec)
        except ValueError as error:
            require("unavailable wire Task state state.incompatible" in str(error), str(error))
            print(f"Rejected incompatible input: {error}", flush=True)
        else:
            raise ValueError("Accepted an unavailable Task state")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lock", type=Path, default=LOCK)
    paths = parser.add_mutually_exclusive_group(required=True)
    paths.add_argument("--plan", action="store_true")
    paths.add_argument("--check", choices=CHECKS)
    parser.add_argument("--checkouts", type=Path)
    args = parser.parse_args()
    pins = manifest(args.lock.read_bytes())["repositories"]
    if args.plan:
        matrix = [{"check": check, "first": {"key": first, **pins[first]}, "second": {"key": second, **pins[second]}}
                  for check, (first, second) in CHECKS.items()]
        print("matrix=" + json.dumps({"include": matrix}, separators=(",", ":")))
        for key, pin in pins.items():
            print(f"{key}_ref={pin['revision']}")
        return
    require(args.checkouts is not None, "--check requires --checkouts")
    paths = {key: (args.checkouts / key).resolve() for key in CHECKS[args.check]}
    print(json.dumps({"check": args.check, "inputs": {key: pins[key] for key in paths}}, sort_keys=True), flush=True)
    for key, root in paths.items():
        verify_hydrated_checkout(root, pins[key]["revision"])
    with TemporaryDirectory(prefix="framework-compatibility-") as scratch:
        verify(args.check, paths, pins, Path(scratch))


if __name__ == "__main__":
    try:
        main()
    except (KeyError, OSError, ValueError, subprocess.CalledProcessError) as error:
        raise SystemExit(str(error)) from error
