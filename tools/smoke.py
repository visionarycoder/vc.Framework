"""Verify the pinned framework combination using the Agentic delivery fixture."""

import argparse
import json
from pathlib import Path
import subprocess
import sys

from framework import manifest


ROOT = Path(__file__).resolve().parents[1]
COMPONENTS = ("governance", "ifx", "agentic")


def run(directory, *command):
    subprocess.run(command, cwd=directory, check=True)


def verify_checkout(path, revision):
    actual = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=path, text=True
    ).strip()
    if actual != revision:
        raise SystemExit(f"{path.name}: expected {revision}, found {actual}")
    tracked_changes = subprocess.check_output(
        ["git", "status", "--porcelain", "--untracked-files=normal"], cwd=path, text=True
    )
    if tracked_changes:
        raise SystemExit(f"{path.name}: checkout has local changes")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkouts", type=Path, required=True)
    parser.add_argument("--lock", type=Path, default=ROOT / "framework-lock.json")
    args = parser.parse_args()
    baseline = manifest(args.lock.read_bytes())
    if baseline["schemaVersion"] != 1:
        raise SystemExit("The managed smoke requires a managed lock.")
    paths = {key: (args.checkouts / key).resolve() for key in COMPONENTS}
    print(json.dumps({"check": "managed-smoke", "inputs": {key: baseline["repositories"][key]
                                                        for key in COMPONENTS}}, sort_keys=True), flush=True)
    for key, path in paths.items():
        verify_checkout(path, baseline["repositories"][key]["revision"])

    governance, ifx, agentic = (paths[key] for key in COMPONENTS)
    validator = governance / "tools/governance-validator"
    run(governance, "dotnet", "build", str(validator / "GovernanceValidator.csproj"),
        "-c", "Release", "-m:1", "-warnaserror")
    (ifx / ".nupkgs").mkdir(exist_ok=True)
    run(ifx, "pwsh", "-NoProfile", "-File", "scripts/Invoke-FrameworkTests.ps1",
        "-BuildOnly", "-Project", "src/Ifx/Ifx.csproj", "-Configuration", "Release", "-WarningsAsErrors")
    run(agentic, "dotnet", "build", "samples/delivery/Delivery.csproj", "-c", "Release", "-m:1",
        f"-p:IfxAssembly={ifx / 'src/Ifx/bin/Release/net10.0/Ifx.dll'}",
        f"-p:GovernanceAssembly={validator / 'bin/Release/net8.0/GovernanceValidator.dll'}")
    run(agentic, sys.executable, "tests/delivery_smoke.py", str(governance))
    run(agentic, sys.executable, "tests/runtime_smoke.py", str(governance),
        str(validator / "bin/Release/net8.0/GovernanceValidator.dll"),
        str(agentic / "samples/delivery/bin/Release/net10.0/Delivery.dll"))


if __name__ == "__main__":
    main()
