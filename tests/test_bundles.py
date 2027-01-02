"""Installed-artifact checks for the selective Framework distributions.

Set VC_TEST_BUNDLES to the directory holding the built distributions. Each
distribution lives in its own subdirectory (managed, agentic, governance,
lingua) with one .nupkg, SHA256SUMS, and the lock.json the bundle recorded.
Set VC_TEST_IFX to an Ifx checkout for the selected-package consumption check.
Tests that need a distribution skip when VC_TEST_BUNDLES is absent; the
missing-selected-asset build check runs without any environment.
"""
import hashlib
import importlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
BUNDLES = Path(os.environ["VC_TEST_BUNDLES"]) if os.environ.get("VC_TEST_BUNDLES") else None
IFX = Path(os.environ["VC_TEST_IFX"]) if os.environ.get("VC_TEST_IFX") else None
PACKAGE_PREFIX = "tools/net10.0/any/"


def require_bundles():
    bundles = BUNDLES
    if bundles is None or not bundles.is_dir():
        raise unittest.SkipTest("set VC_TEST_BUNDLES to the built distributions")
    return bundles


def dist_dir(name):
    path = require_bundles() / name
    if not path.is_dir() or not list(path.glob("*.nupkg")):
        raise unittest.SkipTest(f"distribution {name} is missing under VC_TEST_BUNDLES")
    return path


def extract(name, destination):
    """Verify the recorded digest and extract one distribution; return the tool root."""
    source = dist_dir(name)
    package, = source.glob("*.nupkg")
    sums = (source / "SHA256SUMS").read_text(encoding="ascii").split()
    actual = hashlib.sha256(package.read_bytes()).hexdigest()
    if actual != sums[0]:
        raise AssertionError(f"{name}: digest mismatch")
    destination.mkdir(parents=True)
    with ZipFile(package) as archive:
        archive.extractall(destination)
    return destination / PACKAGE_PREFIX


def run_cli(tool, arguments, cwd, extra_env=None):
    environment = {key: value for key, value in os.environ.items()
                   if not key.startswith("VC_RUNTIME_")}
    environment.pop("VC_TEST_TOOL", None)
    if extra_env:
        environment.update(extra_env)
    return subprocess.run([sys.executable, "-I", str(tool), *arguments],
                          cwd=str(cwd), capture_output=True, text=True, env=environment)


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def fixture_lock(revision, capabilities, settings):
    resolved = sorted(set(capabilities))
    return {
        "schemaVersion": 2,
        "capabilities": resolved,
        "settings": settings,
        "resolved": resolved,
        "repositories": {
            "agentic": {"repository": "visionarycoder/vc.Agentic", "revision": revision},
        },
        "packages": {},
    }


def run_git(directory, *arguments):
    subprocess.run(["git", *arguments], cwd=str(directory), check=True,
                   capture_output=True, text=True)


class MissingSelectedAssetTests(unittest.TestCase):
    def test_build_fails_when_selected_module_guide_is_absent(self):
        with tempfile.TemporaryDirectory() as work:
            workdir = Path(work)
            checkout = workdir / "checkouts" / "agentic"
            (checkout / ".agents" / "modules" / "developer").mkdir(parents=True)
            (checkout / "runtime").mkdir()
            (checkout / ".agents" / "modules" / "catalog.json").write_text("{}\n", encoding="utf-8")
            (checkout / ".agents" / "modules" / "developer" / "README.md").write_text(
                "# developer\n", encoding="utf-8")
            (checkout / "runtime" / "host.py").write_text("# host\n", encoding="utf-8")
            (checkout / "LICENSE").write_text("MIT\n", encoding="utf-8")
            run_git(checkout, "init", "-q")
            run_git(checkout, "config", "user.email", "test@example.invalid")
            run_git(checkout, "config", "user.name", "test")
            run_git(checkout, "add", "-A")
            run_git(checkout, "commit", "-q", "-m", "fixture")
            revision = subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(checkout),
                                      capture_output=True, text=True, check=True).stdout.strip()
            lock = workdir / "agentic.lock.json"
            lock.write_text(json.dumps(fixture_lock(
                revision, ["agentic.module"], {"modules": ["developer"]}), indent=2), encoding="utf-8")
            result = subprocess.run(
                [sys.executable, "-I", str(ROOT / "tools" / "bundle.py"),
                 "--checkouts", str(workdir / "checkouts"), "--output", str(workdir / "out"),
                 "--lock", str(lock)],
                capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Missing selected asset", result.stdout + result.stderr)
            self.assertFalse((workdir / "out").exists() and list((workdir / "out").glob("*.nupkg")))


class AgenticDistributionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        require_bundles()
        cls._work = tempfile.TemporaryDirectory()
        cls.tool = extract("agentic", Path(cls._work.name) / "extracted")

    @classmethod
    def tearDownClass(cls):
        cls._work.cleanup()

    def test_distribution_contains_only_the_selected_repository(self):
        root = self.tool
        self.assertTrue((root / "agentic" / "runtime" / "host.py").is_file())
        self.assertTrue((root / "agentic" / ".agents" / "modules" / "catalog.json").is_file())
        self.assertFalse((root / "governance").exists())
        self.assertFalse((root / "ifx").exists())
        self.assertFalse((root / "lingua").exists())
        # The CLI's own assemblies ship in every distribution; staged repository
        # code must carry no binaries.
        self.assertFalse(list((root / "agentic").rglob("*.dll")))
        self.assertFalse((root / "agentic" / "delivery").exists())
        provenance = load(root / "bundle-manifest.json")
        self.assertEqual(provenance["lock"]["capabilities"], ["agentic.module"])
        self.assertEqual(sorted(provenance["repositories"]), ["agentic"])
        self.assertEqual(provenance["components"], {"validator": False, "delivery": False})

    def test_installed_tool_adopts_hydrates_and_verifies_without_siblings(self):
        with tempfile.TemporaryDirectory() as work:
            workdir = Path(work)
            suite = workdir / "suite"
            suite.mkdir()
            checkouts = workdir / "upstream"
            checkouts.mkdir()
            result = run_cli(self.tool / "tools" / "framework.py",
                             ["init", "--select", "agentic.module", "--module", "developer",
                              "--suite", str(suite), "--json"], cwd=workdir)
            self.assertEqual(result.returncode, 0, result.stderr)
            lock = load(suite / "framework-lock.json")
            self.assertEqual(lock["schemaVersion"], 2)
            self.assertEqual(sorted(lock["repositories"]), ["agentic"])
            result = run_cli(self.tool / "tools" / "framework.py",
                             ["hydrate", "--suite", str(suite), "--checkouts", str(checkouts), "--json"],
                             cwd=workdir)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(sorted(entry.name for entry in checkouts.iterdir()), ["agentic"])
            result = run_cli(self.tool / "tools" / "framework.py",
                             ["validate", "--suite", str(suite), "--checkouts", str(checkouts), "--json"],
                             cwd=workdir)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertTrue(load_json_value(result.stdout, "verifiedSources"))

    def test_bundle_module_guides_match_the_adopted_revision(self):
        # The staged module guides are the assets the PR workflow uses for guided
        # assignment; they must match the adopted revision byte for byte.
        checkout = self.tool / "agentic"
        with tempfile.TemporaryDirectory() as work:
            workdir = Path(work)
            suite = workdir / "suite"
            suite.mkdir()
            checkouts = workdir / "upstream"
            checkouts.mkdir()
            run_cli(self.tool / "tools" / "framework.py",
                    ["init", "--select", "agentic.module", "--module", "developer",
                     "--suite", str(suite), "--json"], cwd=workdir)
            result = run_cli(self.tool / "tools" / "framework.py",
                             ["hydrate", "--suite", str(suite), "--checkouts", str(checkouts), "--json"],
                             cwd=workdir)
            self.assertEqual(result.returncode, 0, result.stderr)
            hydrated = checkouts / "agentic"
            for relative in (".agents/modules/catalog.json", ".agents/modules/developer/MODULE.md"):
                self.assertEqual((checkout / relative).read_bytes(), (hydrated / relative).read_bytes(),
                                 f"staged module asset differs from the adopted revision: {relative}")

    def test_unqualified_protected_runtime_is_refused(self):
        with tempfile.TemporaryDirectory() as work:
            workdir = Path(work)
            suite = workdir / "suite"
            suite.mkdir()
            run_cli(self.tool / "tools" / "framework.py",
                    ["init", "--select", "agentic.module", "--module", "developer",
                     "--suite", str(suite), "--json"], cwd=workdir)
            result = run_cli(self.tool / "tools" / "framework.py",
                             ["start", "--suite", str(suite), "--json"], cwd=workdir)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("managed", result.stderr + result.stdout)


def load_json_value(text, key):
    """Return the truth of a JSON field, tolerating trailing log lines."""
    for line in text.splitlines():
        try:
            value = json.loads(line)
        except ValueError:
            continue
        if isinstance(value, dict) and key in value:
            return value[key]
    return False


class GovernanceDistributionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        require_bundles()
        cls._work = tempfile.TemporaryDirectory()
        cls.tool = extract("governance", Path(cls._work.name) / "extracted")

    @classmethod
    def tearDownClass(cls):
        cls._work.cleanup()

    def test_distribution_contains_the_validator_and_only_governance(self):
        root = self.tool
        self.assertTrue((root / "governance" / "validator" / "GovernanceValidator.dll").is_file())
        self.assertTrue((root / "governance" / "docs").is_dir())
        self.assertFalse((root / "agentic").exists())
        self.assertFalse((root / "ifx").exists())
        self.assertFalse((root / "lingua").exists())
        provenance = load(root / "bundle-manifest.json")
        self.assertEqual(provenance["lock"]["capabilities"], ["governance.checks"])
        self.assertEqual(sorted(provenance["repositories"]), ["governance"])
        self.assertEqual(provenance["components"], {"validator": True, "delivery": False})

    def test_governance_check_runs_with_its_own_inputs(self):
        with tempfile.TemporaryDirectory() as work:
            workdir = Path(work)
            suite = workdir / "suite"
            suite.mkdir()
            checkouts = workdir / "upstream"
            checkouts.mkdir()
            result = run_cli(self.tool / "tools" / "framework.py",
                             ["init", "--select", "governance.checks", "--suite", str(suite), "--json"],
                             cwd=workdir)
            self.assertEqual(result.returncode, 0, result.stderr)
            result = run_cli(self.tool / "tools" / "framework.py",
                             ["hydrate", "--suite", str(suite), "--checkouts", str(checkouts), "--json"],
                             cwd=workdir)
            self.assertEqual(result.returncode, 0, result.stderr)
            governance = checkouts / "governance"
            validator = subprocess.run(
                ["dotnet", str(self.tool / "governance" / "validator" / "GovernanceValidator.dll"),
                 str(governance)],
                capture_output=True, text=True)
            self.assertEqual(validator.returncode, 0, validator.stdout + validator.stderr)
            instructions = subprocess.run(
                [sys.executable, str(governance / "tools" / "check_instructions.py")],
                cwd=str(governance), capture_output=True, text=True)
            self.assertEqual(instructions.returncode, 0, instructions.stdout + instructions.stderr)


class ManagedDistributionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        require_bundles()
        cls._work = tempfile.TemporaryDirectory()
        cls.tool = extract("managed", Path(cls._work.name) / "extracted")

    @classmethod
    def tearDownClass(cls):
        cls._work.cleanup()

    def test_managed_layout_is_retained_for_existing_consumers(self):
        root = self.tool
        for path in ("agentic/runtime/host.py", "agentic/.agents/modules/catalog.json",
                     "governance/docs", "governance/validator/GovernanceValidator.dll",
                     "agentic/delivery/Ifx.dll", "agentic/delivery/Delivery.dll",
                     "ifx/LICENSE-HEADER.txt"):
            self.assertTrue((root / path).exists(), f"managed layout lost {path}")
        self.assertFalse((root / "lingua").exists())
        provenance = load(root / "bundle-manifest.json")
        self.assertEqual(provenance["lock"]["schemaVersion"], 1)
        self.assertEqual(sorted(provenance["repositories"]), ["agentic", "governance", "ifx"])
        self.assertEqual(provenance["components"], {"validator": True, "delivery": True})

    def test_protected_runtime_starts_only_from_the_managed_distribution(self):
        with tempfile.TemporaryDirectory() as work:
            workdir = Path(work)
            suite = workdir / "suite"
            suite.mkdir()
            result = run_cli(self.tool / "tools" / "framework.py",
                             ["init", "--suite", str(suite), "--json"], cwd=workdir)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            suite_id = load_json_value(result.stdout, "suiteId")
            runtime_home = workdir / "runtime"
            # The protected runtime requires an owner-only host directory on POSIX.
            runtime_home.mkdir(mode=0o700)
            grant = {"suiteId": suite_id, "root": str(suite.resolve()), "launch": "fixture@1",
                     "operators": {"agent/ceo": hashlib.sha256(b"fixture").hexdigest()}}
            (runtime_home / "grant.json").write_text(json.dumps(grant), encoding="utf-8")
            environment = {"VC_RUNTIME_HOME": str(runtime_home), "VC_RUNTIME_TOKEN": "fixture"}
            result = run_cli(self.tool / "tools" / "framework.py",
                             ["host", "init", "--suite", str(suite), "--json"],
                             cwd=workdir, extra_env=environment)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(load_json_value(result.stdout, "state"), "stopped")
            # CEO lifecycle access is independent of development readiness.
            result = run_cli(self.tool / "tools" / "framework.py",
                             ["start", "--suite", str(suite), "--json"],
                             cwd=workdir, extra_env=environment)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(load_json_value(result.stdout, "state"), "running")
            result = run_cli(self.tool / "tools" / "framework.py",
                             ["host", "readiness", "--suite", str(suite), "--json"],
                             cwd=workdir, extra_env=environment)
            self.assertNotEqual(result.returncode, 0)
            result = run_cli(self.tool / "tools" / "framework.py",
                             ["status", "--suite", str(suite), "--json"],
                             cwd=workdir, extra_env=environment)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(load_json_value(result.stdout, "state"), "running")
            environment["VC_RUNTIME_TOKEN"] = "wrong"
            result = run_cli(self.tool / "tools" / "framework.py",
                             ["status", "--suite", str(suite), "--json"],
                             cwd=workdir, extra_env=environment)
            self.assertNotEqual(result.returncode, 0)


class LinguaDistributionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        require_bundles()
        cls._work = tempfile.TemporaryDirectory()
        cls.tool = extract("lingua", Path(cls._work.name) / "extracted")

    @classmethod
    def tearDownClass(cls):
        cls._work.cleanup()

    def test_distribution_contains_lingua_data_and_adapters_only(self):
        root = self.tool
        for path in ("lingua/grammar", "lingua/language/versions/v1.yaml",
                     "lingua/lexicons/human/v1.yaml", "lingua/lexicons/wire/v1.yaml",
                     "lingua/ontology", "lingua/tools/export_spec.py",
                     "lingua/tools/validate_message.py"):
            self.assertTrue((root / path).exists(), f"lingua distribution lost {path}")
        self.assertFalse((root / "governance").exists())
        self.assertFalse((root / "agentic").exists())
        self.assertFalse((root / "ifx").exists())
        provenance = load(root / "bundle-manifest.json")
        self.assertEqual(provenance["lock"]["capabilities"], ["lingua.export"])
        self.assertEqual(sorted(provenance["repositories"]), ["lingua"])
        self.assertEqual(sorted(provenance["lingua"]["profiles"]), ["human", "wire"])
        self.assertIn("Ont.Software.v1", provenance["lingua"]["ontologies"])

    def test_selected_lingua_exports_and_conforms(self):
        try:
            import yaml  # noqa: F401
        except ImportError:
            raise unittest.SkipTest("pyyaml is required for the Lingua export check")
        with tempfile.TemporaryDirectory() as work:
            workdir = Path(work)
            suite = workdir / "suite"
            suite.mkdir()
            checkouts = workdir / "upstream"
            checkouts.mkdir()
            result = run_cli(self.tool / "tools" / "framework.py",
                             ["init", "--select", "lingua.export", "--ontology", "Ont.Software.v1",
                              "--profile", "human", "--profile", "wire", "--suite", str(suite), "--json"],
                             cwd=workdir)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            result = run_cli(self.tool / "tools" / "framework.py",
                             ["hydrate", "--suite", str(suite), "--checkouts", str(checkouts), "--json"],
                             cwd=workdir)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(sorted(entry.name for entry in checkouts.iterdir()), ["lingua"])
            lingua = checkouts / "lingua"
            # The bundle carries the Lingua data and adapters. The export runs from
            # the hydrated checkout because export_spec resolves revisions through git.
            # Byte equivalence proves the bundle matches the pinned checkout.
            provenance = load(self.tool / "bundle-manifest.json")
            section = provenance["lingua"]
            claimed = [section["grammar"], *section["ontologies"].values(), *section["profiles"].values()]
            self.assertTrue(claimed)
            for relative in claimed:
                bundled = self.tool / "lingua" / relative
                hydrated = lingua / relative
                self.assertTrue(bundled.is_file() and hydrated.is_file(), relative)
                self.assertEqual(
                    hashlib.sha256(bundled.read_bytes()).hexdigest(),
                    hashlib.sha256(hydrated.read_bytes()).hexdigest(), relative)
            exported = workdir / "spec"
            result = subprocess.run(
                [sys.executable, str(lingua / "tools" / "export_spec.py"), str(exported),
                 "--ontology", "Ont.Software.v1", "--profile", "human", "--profile", "wire"],
                capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertTrue(exported.is_dir() and any(exported.iterdir()))
            # The installed validator conforms the shared corpus: positive cases are
            # accepted, negative cases are rejected with the recorded error code.
            corpus = load(lingua / "tests" / "message_corpus.json")
            sys.path.insert(0, str(self.tool / "lingua" / "tools"))
            try:
                module = importlib.import_module("validate_message")
                spec = module.Specification(exported)
                for case in corpus["positive"]:
                    report = module.validate_message(case["text"], case["profile"], spec)
                    self.assertTrue(report["ok"], (case["id"], report))
                for case in corpus["negative"]:
                    report = module.validate_message(case["text"], case["profile"], spec)
                    self.assertFalse(report["ok"], (case["id"], report))
                    if "expectCode" in case:
                        self.assertEqual(report["errors"][0]["code"], case["expectCode"], case["id"])
            finally:
                sys.path.pop(0)


@unittest.skipUnless(IFX is not None and IFX.is_dir(), "set VC_TEST_IFX to an Ifx checkout")
class IfxCapabilityConsumptionTests(unittest.TestCase):
    def test_selected_packages_restore_without_the_main_package_providers(self):
        ifx = IFX
        assert ifx is not None  # the class skip guard guarantees a checkout
        with tempfile.TemporaryDirectory() as work:
            workdir = Path(work)
            feed = workdir / "feed"
            feed.mkdir()
            for project in ("Ifx.Archiving", "Ifx.Archiving.SevenZip"):
                result = subprocess.run(
                    ["dotnet", "pack", str(ifx / "src" / project / f"{project}.csproj"),
                     "-c", "Release", "-o", str(feed)],
                    capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(len(list(feed.glob("*.nupkg"))), 2)
            consumer = workdir / "consumer"
            subprocess.run(["dotnet", "new", "console", "-o", str(consumer)],
                           check=True, capture_output=True, text=True)
            (consumer / "nuget.config").write_text(
                '<?xml version="1.0" encoding="utf-8"?>\n<configuration>'
                '<packageSources><clear />'
                f'<add key="local" value="{feed.as_posix()}" />'
                '<add key="nuget" value="https://api.nuget.org/v3/index.json" />'
                "</packageSources></configuration>\n", encoding="utf-8")
            project = next(consumer.glob("*.csproj"))
            text = project.read_text(encoding="utf-8")
            text = text.replace("</Project>",
                                '  <ItemGroup>\n'
                                '    <PackageReference Include="vc.Ifx.Archiving.SevenZip" Version="*'
                                '" />\n  </ItemGroup>\n</Project>')
            # Pin the consumer TFM to the package target framework so the closure does
            # not depend on the newest installed SDK.
            text = re.sub(r"<TargetFramework>[^<]+</TargetFramework>",
                          "<TargetFramework>net10.0</TargetFramework>", text)
            project.write_text(text, encoding="utf-8")
            result = subprocess.run(["dotnet", "restore", str(project)],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            assets = json.loads((consumer / "obj" / "project.assets.json").read_text(encoding="utf-8"))
            targets = next(iter(assets["targets"].values()))
            libraries = {name.split("/")[0] for name in targets}
            for required in ("vc.Ifx.Archiving.SevenZip", "vc.Ifx.Archiving",
                             "Microsoft.Extensions.DependencyInjection.Abstractions", "SharpCompress"):
                self.assertIn(required, libraries)
            for forbidden in ("Microsoft.EntityFrameworkCore", "AWSSDK.S3", "Confluent.Kafka",
                              "StackExchange.Redis", "RabbitMQ.Client", "Azure.Identity",
                              "OpenTelemetry.OpenTelemetry"):
                self.assertNotIn(forbidden, libraries)


class VerificationContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        require_bundles()

    def test_verify_passes_for_every_distribution_against_its_recorded_lock(self):
        for name in ("managed", "agentic", "governance", "lingua"):
            source = dist_dir(name)
            lock = source / "lock.json"
            self.assertTrue(lock.is_file(), f"{name}: lock.json was not recorded beside the package")
            result = subprocess.run(
                [sys.executable, "-I", str(ROOT / "tools" / "bundle.py"),
                 "--verify", "--output", str(source), "--lock", str(lock)],
                capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, f"{name}: {result.stdout + result.stderr}")

    def test_digest_mismatch_fails_verification(self):
        with tempfile.TemporaryDirectory() as work:
            workdir = Path(work)
            source = dist_dir("agentic")
            package, = source.glob("*.nupkg")
            shutil.copyfile(package, workdir / package.name)
            shutil.copyfile(source / "SHA256SUMS", workdir / "SHA256SUMS")
            data = bytearray((workdir / package.name).read_bytes())
            data[len(data) // 2] ^= 0xFF
            (workdir / package.name).write_bytes(bytes(data))
            result = subprocess.run(
                [sys.executable, "-I", str(ROOT / "tools" / "bundle.py"),
                 "--verify", "--output", str(workdir)],
                capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Digest mismatch", result.stdout + result.stderr)

    def test_unrelated_release_fails_verification(self):
        source = dist_dir("agentic")
        result = subprocess.run(
            [sys.executable, "-I", str(ROOT / "tools" / "bundle.py"),
             "--verify", "--output", str(source), "--lock", str(ROOT / "framework-lock.json")],
            capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Unrelated release", result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main(verbosity=2)