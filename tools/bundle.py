"""Pack the smoke-tested framework and verify the files inside the installed tool."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from smoke import ROOT, run, verify_checkout


def stage(checkouts, bundle):
    pins = json.loads((ROOT / "framework-lock.json").read_bytes())["repositories"]
    for name, paths in {
        "governance": ["docs", "templates", "tools/TOOLS.md"],
        "agentic": ["runtime", ".agents", "templates", "tools/portable_records.py", "samples/delivery/README.md"],
        "ifx": ["LICENSE-HEADER.txt"],
    }.items():
        source = checkouts / name
        verify_checkout(source, pins[name]["revision"])
        files = subprocess.check_output(["git", "ls-files", "-z", "--", *paths, "LICENSE",
                                         "THIRD_PARTY_NOTICES.md", "README.md", "AGENTS.md"], cwd=source)
        for path in files.decode().strip("\0").split("\0"):
            target = bundle / name / path
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / path, target)
    (bundle / "revision.txt").write_bytes(subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT))
    for project, target in [
        ("governance/tools/governance-validator/bin/Release/net8.0", "governance/validator"),
        ("agentic/samples/delivery/bin/Release/net10.0", "agentic/delivery"),
    ]:
        shutil.copytree(checkouts / project, bundle / target,
                        ignore=shutil.ignore_patterns("*.pdb", "*.xml", "Delivery", "GovernanceValidator", "*.exe"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkouts", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    with TemporaryDirectory() as work:
        bundle, output = Path(work) / "bundle", Path(work) / "output"
        stage(args.checkouts.resolve(), bundle)
        run(ROOT, "dotnet", "pack", "src/Vc", "-c", "Release", "-p:Bundle=" + str(bundle), "-o", str(output))
        package, = output.glob("*.nupkg")
        with ZipFile(package) as archive:
            prefix = "tools/net10.0/any/"
            for path in ("tools/framework.py", "tools/capabilities.py", "framework-lock.json",
                         "compatibility-lock.json", "templates/framework.yml",
                         "schemas/framework.json", "agentic/runtime/host.py", "agentic/runtime/qualify.py",
                         "agentic/runtime/service.py", "agentic/runtime/service.md", "agentic/runtime/inspection.py",
                         "agentic/delivery/Ifx.dll", "agentic/delivery/Delivery.dll",
                         "governance/validator/GovernanceValidator.dll"):
                archive.getinfo(prefix + path)
            for path in bundle.rglob("*"):
                if path.is_file() and archive.read(prefix + path.relative_to(bundle).as_posix()) != path.read_bytes():
                    raise SystemExit(f"Bundle mismatch: {path}")
        args.output.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(package, args.output / package.name)
        (args.output / "SHA256SUMS").write_text(f"{sha256(package.read_bytes()).hexdigest()}  {package.name}\n",
                                                encoding="ascii", newline="\n")


if __name__ == "__main__":
    main()
