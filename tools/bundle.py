"""Pack the smoke-tested framework and verify the files inside the installed tool.

Bundling uses the effective locked dependency set. A managed lock (schema 1)
stages the full distribution layout that existing consumers retain. A selected
lock (schema 2) stages only the selected repositories and their capability
assets, and Lingua data and adapters appear only when Lingua is selected. Every
bundle records a bundle-manifest.json with its provenance. The `--verify` mode
re-checks a built distribution against its SHA256SUMS digest and the recorded
manifest, so a missing selected asset, a digest mismatch, or an unrelated
release fails instead of installing.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

# Isolated Python omits the script directory. Load modules from this tool only.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from framework import ROOT, manifest, require, revision  # noqa: E402
from smoke import run, verify_checkout  # noqa: E402

COMMON = ["LICENSE", "THIRD_PARTY_NOTICES.md", "README.md", "AGENTS.md"]
STAGE_PATHS = {
    "governance": ["docs", "templates", "tools/TOOLS.md"],
    "agentic": ["runtime", ".agents", "templates", "tools/portable_records.py", "samples/delivery/README.md"],
    "ifx": ["LICENSE-HEADER.txt"],
    "lingua": ["grammar", "language", "lexicons", "ontology", "MANIFEST.txt", "VERSION.md",
               "tools/export_spec.py", "tools/lingua_grammar.py", "tools/validate_message.py"],
}
MANAGED_REPOSITORIES = ["agentic", "governance", "ifx"]
REQUIRED_PACKAGE_PATHS = [
    "tools/framework.py", "tools/capabilities.py", "tools/bundle.py",
    "framework-lock.json", "compatibility-lock.json",
    "templates/framework.yml", "schemas/framework.json",
    "bundle-manifest.json", "revision.txt",
]
AGENTIC_RUNTIME_PATHS = [
    "agentic/runtime/host.py", "agentic/runtime/qualify.py", "agentic/runtime/service.py",
    "agentic/runtime/inspection.py", "agentic/runtime/service.md",
]
IDENTITY_PATTERN = re.compile(r"^id:\s*(\S+)\s*$", re.MULTILINE)


def lock_manifest(lock_path):
    """Load and validate a dependency lock; return the lock and its digest."""
    data = Path(lock_path).read_bytes()
    return manifest(data), sha256(data).hexdigest()


def components_for(lock):
    """Return the compiled components the distribution must carry."""
    if lock.get("schemaVersion") == 1:
        return {"validator": True, "delivery": True}
    repositories = set(lock["repositories"])
    return {
        "validator": "governance" in repositories,
        "delivery": {"agentic", "ifx", "governance"} <= repositories,
    }


def verify_module_assets(bundle, lock):
    """Fail before packing when a selected module guide or the catalog is absent."""
    if lock.get("schemaVersion") != 2 or "agentic" not in lock["repositories"]:
        return
    modules = bundle / "agentic" / ".agents" / "modules"
    require((modules / "catalog.json").is_file(), "Missing selected asset: Agentic module catalog")
    for module in lock.get("settings", {}).get("modules", []):
        require((modules / module / "MODULE.md").is_file(),
                f"Missing selected asset: Agentic module {module}")


def lingua_claims(lock, bundle):
    """Resolve the grammar, profile mappings, and domain closure Lingua selection needs."""
    settings = lock.get("settings", {})
    claims = {"grammar": "language/versions/v1.yaml"}
    claims["profiles"] = {profile: f"lexicons/{profile}/v1.yaml" for profile in settings.get("profiles", [])}
    ontologies = {}
    for ontology in settings.get("ontologies", []):
        pattern = re.compile(r"^id:\s*" + re.escape(ontology) + r"\s*$", re.MULTILINE)
        for path in sorted((bundle / "lingua" / "ontology").rglob("versions/*.yaml")):
            if pattern.search(path.read_text(encoding="utf-8")):
                ontologies[ontology] = path.relative_to(bundle / "lingua").as_posix()
                break
        require(ontology in ontologies, f"Missing selected asset: Lingua ontology {ontology}")
    claims["ontologies"] = ontologies
    return claims


def build_manifest(lock, lock_digest, staged, components, claims):
    provenance = {
        "schemaVersion": 1,
        "lock": {
            "schemaVersion": lock["schemaVersion"],
            "sha256": lock_digest,
        },
        "frameworkRevision": revision(),
        "repositories": {name: lock["repositories"][name] for name in staged},
        "packages": lock.get("packages", {}),
        "components": components,
    }
    if lock.get("schemaVersion") == 2:
        provenance["lock"]["capabilities"] = lock["capabilities"]
        provenance["lock"]["settings"] = lock["settings"]
    if claims is not None:
        provenance["lingua"] = claims
    return provenance


def claim_paths(provenance):
    """Return the package paths the manifest claims the distribution must contain."""
    paths = list(REQUIRED_PACKAGE_PATHS)
    repositories = set(provenance["repositories"])
    if "agentic" in repositories:
        paths.extend(AGENTIC_RUNTIME_PATHS)
    components = provenance["components"]
    if components["validator"]:
        paths.append("governance/validator/GovernanceValidator.dll")
    if components["delivery"]:
        paths.extend(["agentic/delivery/Ifx.dll", "agentic/delivery/Delivery.dll"])
    if "lingua" in repositories:
        lingua = provenance.get("lingua", {})
        paths.append("lingua/" + lingua.get("grammar", "language/versions/v1.yaml"))
        paths.extend("lingua/" + path for path in lingua.get("profiles", {}).values())
        paths.extend("lingua/" + path for path in lingua.get("ontologies", {}).values())
    return paths


def verify_package(archive, prefix, provenance):
    for path in claim_paths(provenance):
        try:
            archive.getinfo(prefix + path)
        except KeyError:
            raise ValueError(f"Missing selected asset: {path}") from None
    recorded = archive.read(prefix + "revision.txt").decode("utf-8").strip()
    require(recorded == provenance["frameworkRevision"],
            "revision.txt differs from the bundle manifest")


def stage(checkouts, bundle, lock, lock_digest):
    pins = lock["repositories"]
    staged = sorted(pins) if lock.get("schemaVersion") == 2 else list(MANAGED_REPOSITORIES)
    for name in staged:
        paths = STAGE_PATHS[name]
        source = checkouts / name
        verify_checkout(source, pins[name]["revision"])
        files = subprocess.check_output(
            ["git", "ls-files", "-z", "--", *paths, *COMMON], cwd=source
        )
        for path in filter(None, files.decode().split("\0")):
            target = bundle / name / path
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / path, target)
    verify_module_assets(bundle, lock)
    (bundle / "revision.txt").write_bytes((revision() + "\n").encode("utf-8"))
    components = components_for(lock)
    if components["validator"]:
        validator = checkouts / "governance" / "tools" / "governance-validator" / "bin" / "Release" / "net8.0"
        require((validator / "GovernanceValidator.dll").is_file(),
                "Missing Governance validator build; build the validator before bundling")
        shutil.copytree(validator, bundle / "governance" / "validator",
                        ignore=shutil.ignore_patterns("*.pdb", "*.xml", "GovernanceValidator", "*.exe"))
    if components["delivery"]:
        delivery = checkouts / "agentic" / "samples" / "delivery" / "bin" / "Release" / "net10.0"
        require((delivery / "Ifx.dll").is_file() and (delivery / "Delivery.dll").is_file(),
                "Missing delivery build; build the delivery sample before bundling")
        shutil.copytree(delivery, bundle / "agentic" / "delivery",
                        ignore=shutil.ignore_patterns("*.pdb", "*.xml", "Delivery", "GovernanceValidator", "*.exe"))
    claims = lingua_claims(lock, bundle) if "lingua" in staged else None
    provenance = build_manifest(lock, lock_digest, staged, components, claims)
    (bundle / "bundle-manifest.json").write_text(
        json.dumps(provenance, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def verify(output, expected_lock=None):
    output = Path(output).resolve()
    package, = output.glob("*.nupkg")
    sums = (output / "SHA256SUMS").read_text(encoding="ascii").split()
    require(len(sums) == 2, "SHA256SUMS must record exactly one package")
    actual = sha256(package.read_bytes()).hexdigest()
    require(actual == sums[0], f"Digest mismatch: {package.name}")
    with ZipFile(package) as archive:
        prefix = "tools/net10.0/any/"
        provenance = json.loads(archive.read(prefix + "bundle-manifest.json"))
        verify_package(archive, prefix, provenance)
        if expected_lock is not None:
            want, want_digest = lock_manifest(expected_lock)
            recorded = provenance["lock"]
            require(recorded["sha256"] == want_digest,
                    "Unrelated release: the package was built from a different dependency lock")
            staged = provenance["repositories"]
            require(staged == {name: want["repositories"][name] for name in staged}
                    or staged == want["repositories"],
                    "Unrelated release: package repositories differ from the expected lock")
            if want.get("schemaVersion") == 2:
                require(recorded.get("capabilities") == want["capabilities"]
                        and recorded.get("settings") == want["settings"],
                        "Unrelated release: package selection differs from the expected lock")
    return {"verify": "passed", "package": package.name, "sha256": actual,
            "frameworkRevision": provenance["frameworkRevision"],
            "repositories": sorted(provenance["repositories"])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkouts", type=Path,
                        help="directory holding the locked repository checkouts")
    parser.add_argument("--output", type=Path,
                        help="directory for the package; --verify reads the package and SHA256SUMS from it")
    parser.add_argument("--lock", type=Path,
                        help="dependency lock to bundle from; default is the repository baseline lock")
    parser.add_argument("--version", help="package version identifying this distribution")
    parser.add_argument("--verify", action="store_true",
                        help="verify a built distribution instead of building one")
    args = parser.parse_args()
    lock_path = (args.lock or ROOT / "framework-lock.json").resolve()
    if args.verify:
        require(args.output is not None, "--verify requires --output")
        print(json.dumps(verify(args.output, lock_path if args.lock else None),
                         indent=2, sort_keys=True))
        return
    require(args.checkouts is not None, "building requires --checkouts")
    require(args.output is not None, "building requires --output")
    lock, lock_digest = lock_manifest(lock_path)
    with TemporaryDirectory() as work:
        bundle, output = Path(work) / "bundle", Path(work) / "output"
        bundle.mkdir()
        output.mkdir()
        stage(args.checkouts.resolve(), bundle, lock, lock_digest)
        pack = ["dotnet", "pack", "src/Vc", "-c", "Release", "-p:Bundle=" + str(bundle), "-o", str(output)]
        if args.version:
            pack.append("-p:Version=" + args.version)
        run(ROOT, *pack)
        package, = output.glob("*.nupkg")
        with ZipFile(package) as archive:
            prefix = "tools/net10.0/any/"
            provenance = json.loads(archive.read(prefix + "bundle-manifest.json"))
            verify_package(archive, prefix, provenance)
            for path in bundle.rglob("*"):
                if path.is_file():
                    relative = path.relative_to(bundle).as_posix()
                    require(archive.read(prefix + relative) == path.read_bytes(),
                            f"Bundle mismatch: {relative}")
        destination = args.output.resolve()
        destination.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(package, destination / package.name)
        (destination / "SHA256SUMS").write_text(
            f"{sha256(package.read_bytes()).hexdigest()}  {package.name}\n",
            encoding="ascii", newline="\n")
        shutil.copyfile(bundle / "bundle-manifest.json", destination / "bundle-manifest.json")
        print(json.dumps({"packed": (destination / package.name).as_posix(),
                          "sha256": sha256(package.read_bytes()).hexdigest(),
                          "frameworkRevision": provenance["frameworkRevision"],
                          "repositories": sorted(provenance["repositories"])},
                         indent=2, sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        print(json.dumps({"error": str(error)}))
        raise SystemExit(1) from error