"""Black-box checks against the source CLI or an installed vc tool."""

from contextlib import closing, redirect_stdout
from hashlib import sha256
from importlib.util import module_from_spec, spec_from_file_location
from io import StringIO
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
TOOL = os.getenv("VC_TEST_TOOL")
CLI = [TOOL, "framework"] if TOOL else [sys.executable, "-I", str(ROOT / "tools/framework.py")]


def snapshot(root):
    return {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}


class Adoption(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory(prefix="vc test ")
        self.addCleanup(temp.cleanup)
        self.suite = Path(temp.name) / "game suite"
        self.suite.mkdir()
        self.lock = self.suite / "framework-lock.json"
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("VC_RUNTIME_")}

    def invoke(self, *args, ok=True):
        run = subprocess.run([*CLI, *args, "--suite", str(self.suite), "--json"],
                             cwd=self.suite.parent, capture_output=True, text=True, timeout=30, env=self.env)
        self.assertEqual(run.returncode == 0, ok, run.stdout + run.stderr)
        result = json.loads(run.stdout)
        self.assertIsInstance(result, dict)
        return result

    def init(self):
        return self.invoke("init", "--name", "example-suite")

    def framework_revision(self):
        stamp = ROOT / "revision.txt"
        return stamp.read_text().strip() if stamp.exists() else subprocess.check_output(
            ["git", "-C", str(ROOT), "rev-parse", "HEAD"], text=True).strip()

    def decision_file(self, **overrides):
        payload = {"suiteId": json.loads((self.suite / "framework.json").read_bytes())["suiteId"],
                   "framework": self.framework_revision(),
                   "decision": "decision/uninstall@1"}
        payload.update(overrides)
        path = self.suite.parent / "uninstall-decision.json"
        path.write_text(json.dumps(payload), encoding="utf-8")
        self.addCleanup(path.unlink, missing_ok=True)
        return str(path)

    def runtime_home(self, state):
        home = self.suite.parent / "runtime home"
        home.mkdir(exist_ok=True)
        with closing(sqlite3.connect(home / "runtime.db")) as con:
            con.execute("CREATE TABLE IF NOT EXISTS runtime(id INTEGER PRIMARY KEY, snapshot TEXT)")
            con.execute("INSERT OR REPLACE INTO runtime VALUES(1, ?)", (json.dumps(state),))
            con.commit()
        self.env["VC_RUNTIME_HOME"] = str(home)

    def test_empty_and_interrupted(self):
        self.invoke("validate", ok=False)
        staged = self.init()
        for change in staged["changes"]:
            self.assertIsNone(change["before"])
            self.assertEqual(change["after"], sha256((self.suite / change["path"]).read_bytes()).hexdigest())
        self.invoke("doctor")
        self.invoke("validate")
        for name in ("framework.json", "AGENTS.md", "docs/plan/status.md",
                     "docs/business/intake.json", ".gitignore", ".github/workflows/framework.yml"):
            self.assertTrue((self.suite / name).stat().st_size, name)
        adopted = json.loads(self.lock.read_bytes())
        self.assertEqual(adopted, json.loads((ROOT / self.lock.name).read_bytes()))
        for name in ("AGENTS.md", "docs/design/README.md", "docs/plan/status.md", "docs/business/ontology.md"):
            front_matter = (self.suite / name).read_text(encoding="utf-8").split("---\n", 2)[1]
            self.assertRegex(front_matter, r"(?m)^last_updated: \d{4}-\d{2}-\d{2}$")
        governance = adopted["repositories"]["governance"]["revision"]
        suite_entry = (self.suite / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn(f"/blob/{governance}/docs/", suite_entry)
        self.assertIn("documentation-standards.md#markdown-and-front-matter", suite_entry)
        design_index = (self.suite / "docs/design/README.md").read_text(encoding="utf-8")
        self.assertIn(f"/blob/{governance}/docs/", design_index)
        self.assertIn("system-design.md#diagramming", design_index)
        self.assertIn("documentation-standards.md#activity-diagrams", design_index)
        before = snapshot(self.suite)
        (self.suite / "docs/design/README.md").unlink()
        self.invoke("validate", ok=False)
        self.init()
        self.assertEqual(before, snapshot(self.suite))
        self.invoke("validate")

    def test_existing_input_and_identity(self):
        original = self.suite / "docs/business/requirements/board/game.md"
        original.parent.mkdir(parents=True)
        original.write_bytes(b"# Game\r\n\r\nPreserve this.\r\n")
        (self.suite / ".gitignore").write_bytes(b"local-only/\n")
        self.init()
        self.assertEqual(original.read_bytes(), b"# Game\r\n\r\nPreserve this.\r\n")
        self.assertIn("local-only/", (self.suite / ".gitignore").read_text())
        self.assertIn(original.relative_to(self.suite).as_posix(),
                      (self.suite / "docs/business/intake.json").read_text())
        before = snapshot(self.suite)
        self.assertEqual(self.init()["changes"], [])
        self.invoke("init", "--name", "Other", ok=False)
        self.assertEqual(before, snapshot(self.suite))

        original.write_text("# Revised game", encoding="utf-8")
        self.invoke("validate", ok=False)
        self.assertEqual(before[Path("docs/business/intake.json")],
                         (self.suite / "docs/business/intake.json").read_bytes())

    def test_unrelated_workflow_is_preserved(self):
        workflow = self.suite / ".github/workflows/framework.yml"
        workflow.parent.mkdir(parents=True)
        workflow.write_text("name: existing", encoding="utf-8")
        before = snapshot(self.suite)
        self.invoke("init", "--name", "example-suite", ok=False)
        self.assertEqual(before, snapshot(self.suite))

    def test_gate_artifact_hooks_shipped(self):
        self.init()
        for name in (".githooks/pre-commit", ".githooks/pre-push"):
            hook = self.suite / name
            source = hook.read_text(encoding="utf-8")
            self.assertTrue(source.startswith("#!"), name)
            compile(source, name, "exec")
            self.assertTrue(os.access(hook, os.X_OK), name)

    def test_readiness_and_schema(self):
        self.init()
        validation = self.invoke("validate")
        self.assertEqual(validation["structure"], "valid")
        self.assertEqual(validation["validationScope"], "adoption-structure")
        self.assertEqual(validation["designApproval"], "unchecked")
        self.assertEqual(validation["readiness"], "unchecked")
        for command in ("start", "qualify"):
            failure = self.invoke(command, ok=False)
            if TOOL:
                self.assertIn("VC_RUNTIME_HOME", failure["error"])
        config = self.suite / "framework.json"
        data = json.loads(config.read_bytes())
        data["technology"] = {"clients": ["MAUI", "Blazor"], "orchestration": "Aspire"}
        config.write_text(json.dumps(data), encoding="utf-8")
        self.invoke("validate")
        data["technology"]["clients"].append("MAUI")
        config.write_text(json.dumps(data), encoding="utf-8")
        self.invoke("validate", ok=False)

    def test_selected_init_preserves_project_files_and_reproduces_lock(self):
        owned = self.suite / "AGENTS.md"
        owned.write_bytes(b"Existing project rules.\n")
        self.invoke("init", "--name", "selection-fixture", "--select", "agentic.module", "--module", "developer")
        locked = self.lock.read_bytes()
        data = json.loads(locked)
        self.assertEqual(data["resolved"], ["agentic.module"])
        self.assertEqual(set(data["repositories"]), {"agentic"})
        self.assertEqual(set(snapshot(self.suite)),
                         {Path("framework.json"), Path("framework-lock.json"), Path("AGENTS.md")})
        self.assertEqual(owned.read_bytes(), b"Existing project rules.\n")
        self.lock.unlink()
        self.invoke("init")
        self.assertEqual(self.lock.read_bytes(), locked)
        self.assertFalse(self.invoke("validate")["verifiedSources"])
        self.assertIn("managed", self.invoke("start", ok=False)["error"])
        self.assertIn("Selective adoption", self.invoke("uninstall", ok=False)["error"])

    def test_selected_capabilities_require_consistent_closure(self):
        for args in (("--select", "unknown"), ("--select", "managed", "--select", "governance.checks"),
                     ("--select", "agentic.module"), ("--select", "governance.checks", "--profile", "wire")):
            self.invoke("init", "--name", "selection-fixture", *args, ok=False)
        self.assertEqual(snapshot(self.suite), {})
        self.invoke("init", "--name", "selection-fixture", "--select", "ifx.archiving.sevenzip")
        adopted = json.loads(self.lock.read_bytes())
        self.assertEqual(adopted["resolved"], ["ifx.archiving", "ifx.archiving.sevenzip"])
        self.assertEqual(set(adopted["repositories"]), {"ifx"})
        self.assertEqual(set(adopted["packages"]), {"vc.Ifx.Archiving", "vc.Ifx.Archiving.SevenZip"})
        adopted["packages"].pop("vc.Ifx.Archiving")
        self.lock.write_text(json.dumps(adopted), encoding="utf-8")
        self.assertIn("selected package", self.invoke("validate", ok=False)["error"])

    def test_selected_upgrade_resumes_and_unrelated_pins_do_not_invalidate(self):
        self.invoke("init", "--name", "selection-fixture", "--select", "governance.checks")
        original = self.lock.read_bytes()
        self.assertFalse(self.invoke("drift")["drifted"])
        altered = json.loads(original)
        altered["repositories"]["governance"]["revision"] = "0" * 40
        older = (json.dumps(altered) + "\n").encode()
        self.lock.write_bytes(older)
        self.invoke("validate")
        preview = self.invoke("upgrade")
        self.assertEqual(preview["from"], sha256(older).hexdigest())
        self.assertEqual(preview["to"], sha256(original).hexdigest())
        self.assertEqual(self.lock.read_bytes(), older)
        self.invoke("upgrade", "--apply", ok=False)
        decision = self.suite.parent / "upgrade-decision.json"
        authorization = {**preview, "decision": "decision/upgrade@1"}
        decision.write_text(json.dumps(authorization), encoding="utf-8")
        history = self.suite / "docs/plan/upgrades" / (preview["from"] + ".json")
        history.parent.mkdir(parents=True)
        evidence = (json.dumps({**authorization, "previous": older.decode()}, indent=2) + "\n").encode()
        history.write_bytes(evidence)
        result = self.invoke("upgrade", "--apply", "--input", str(decision))
        self.assertFalse(result["requalificationRequired"])
        self.assertEqual(history.read_bytes(), evidence)
        self.assertEqual(self.lock.read_bytes(), original)
        self.assertFalse(self.invoke("drift")["drifted"])

    def test_selected_hydration_uses_the_adopted_pin_without_siblings(self):
        self.invoke("init", "--name", "selection-fixture", "--select", "agentic.module", "--module", "developer")
        checkouts = self.suite.parent / "upstream"
        agentic = checkouts / "agentic"
        modules = agentic / ".agents/modules"
        (modules / "developer").mkdir(parents=True)
        (modules / "developer/MODULE.md").write_bytes(b"Role guide.\n")
        (modules / "catalog.json").write_text(json.dumps({"roles": {"dev": {"module": "developer"}}}), encoding="utf-8")
        git = ["git", "-C", str(agentic), "-c", "user.name=Fixture", "-c", "user.email=fixture@example.test",
               "-c", "commit.gpgsign=false"]
        subprocess.run([*git, "init", "--quiet"], check=True)
        subprocess.run([*git, "add", "."], check=True)
        subprocess.run([*git, "commit", "-qm", "Selected role fixture"], check=True)
        actual = subprocess.check_output([*git, "rev-parse", "HEAD"], text=True).strip()
        adopted = json.loads(self.lock.read_bytes())
        adopted["repositories"]["agentic"]["revision"] = actual
        self.lock.write_text(json.dumps(adopted), encoding="utf-8")
        result = self.invoke("hydrate", "--checkouts", str(checkouts))
        self.assertEqual(set(result["checkouts"]), {"agentic"})
        self.assertEqual({path.name for path in checkouts.iterdir()}, {"agentic"})
        self.assertTrue(self.invoke("validate", "--checkouts", str(checkouts))["verifiedSources"])
        self.assertIn("agentic", self.invoke("drift", ok=False)["behind"])
        self.assertIn("governance", self.invoke("drift", ok=False)["unselected"])
        (modules / "developer/MODULE.md").write_text("Changed bytes", encoding="utf-8")
        self.assertIn("local changes", self.invoke("validate", "--checkouts", str(checkouts), ok=False)["error"])

    def test_hydrate_fetches_exact_pins_and_reuses_only_clean_checkouts(self):
        workspace = self.suite.parent.resolve()
        seed, checkouts = workspace / "seed", workspace / "checkouts"
        seed.mkdir()
        spec = spec_from_file_location("framework_cli_fixture", ROOT / "tools/framework.py")
        cli = module_from_spec(spec)
        with patch.object(sys, "path", [str(ROOT / "tools"), *sys.path]):
            spec.loader.exec_module(cli)

        def git(folder, *args):
            result = subprocess.run(
                ["git", "-C", folder, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.test",
                 "-c", "commit.gpgsign=false", *args], text=True, capture_output=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            return result.stdout.strip()

        def commit(text):
            (seed / "source.txt").write_text(text, encoding="utf-8")
            git(seed, "add", "source.txt")
            git(seed, "commit", "-qm", text)
            return git(seed, "rev-parse", "HEAD")

        git(seed, "init", "--quiet")
        pinned = commit("pinned")
        tip = commit("newer than pin")
        bundle = workspace / "remote.bundle"
        git(seed, "bundle", "create", bundle, "--all")
        urls = {key: f"https://github.com/visionarycoder/vc.{name}.git"
                for key, name in {"governance": "Governance", "agentic": "Agentic", "ifx": "Ifx", "lingua": "Lingua"}.items()}
        lock = {"schemaVersion": 1, "repositories": {
            key: {"repository": url.removeprefix("https://github.com/").removesuffix(".git"),
                  "revision": pinned} for key, url in urls.items()}}
        lock_path = workspace / "framework-lock.json"
        lock_path.write_text(json.dumps(lock), encoding="utf-8")
        native_git = cli.hydrate_git
        available = {urls["governance"], urls["agentic"], urls["lingua"]}
        fetched = []
        expected_revisions = dict.fromkeys(urls.values(), pinned)

        def local_git(folder, *args):
            if args[0] != "fetch":
                return native_git(folder, *args)
            origin = native_git(folder, "remote", "get-url", "origin")
            self.assertEqual(args, ("fetch", "--no-tags", "--depth=1", "origin", expected_revisions[origin]))
            if origin not in available:
                raise ValueError(f"Unavailable fixture remote: {origin}")
            fetched.append(origin)
            return native_git(folder, "bundle", "unbundle", bundle)

        def hydrate(*, ok=True, use_suite_lock=False, destination=checkouts):
            output = StringIO()
            args = ["vc", "hydrate", "--suite", str(self.suite), "--checkouts", str(destination), "--json"]
            if use_suite_lock:
                args.append("--suite-lock")
            with patch.object(sys, "argv", args), patch.object(cli, "ROOT", workspace), \
                    patch.object(cli, "hydrate_git", side_effect=local_git), redirect_stdout(output):
                code = cli.main()
            self.assertEqual(code, 0 if ok else 1, output.getvalue())
            return json.loads(output.getvalue())

        self.assertIn("vc.Ifx.git", hydrate(ok=False)["error"])
        self.assertEqual(sorted(path.name for path in checkouts.iterdir()), ["agentic", "governance"])
        available.add(urls["ifx"])
        observed = hydrate()
        self.assertEqual(fetched, list(urls.values()))
        self.assertEqual(observed["lockSha256"], sha256(lock_path.read_bytes()).hexdigest())
        for key in urls:
            path = checkouts / key
            self.assertEqual(git(path, "rev-parse", "HEAD"), pinned)
            self.assertEqual(git(path, "rev-parse", "--abbrev-ref", "HEAD"), "HEAD")
            self.assertEqual(observed["checkouts"][key]["revision"], pinned)
            self.assertEqual((path / "source.txt").read_text(encoding="utf-8"), "pinned")
        governance = checkouts / "governance"
        untracked = governance / "untracked.txt"
        untracked.write_text("preserve data", encoding="utf-8")
        self.assertIn("has local changes", hydrate(ok=False)["error"])
        self.assertEqual(untracked.read_text(encoding="utf-8"), "preserve data")
        untracked.unlink()
        git(governance, "checkout", "--quiet", "--detach", tip)
        self.assertIn(f"expected {pinned}", hydrate(ok=False)["error"])
        self.assertEqual(git(governance, "rev-parse", "HEAD"), tip)
        self.assertEqual(snapshot(self.suite), {})
        adopted_checkouts = workspace / "adopted"
        self.assertIn("Missing suite lock", hydrate(ok=False, use_suite_lock=True, destination=adopted_checkouts)["error"])
        self.assertFalse(adopted_checkouts.exists())
        suite_lock = self.suite / "framework-lock.json"
        lock["repositories"]["governance"]["revision"] = tip
        suite_lock.write_text(json.dumps(lock), encoding="utf-8")
        before = snapshot(self.suite)
        self.assertIn("Suite lock differs from this Framework release", hydrate(ok=False)["error"])
        nested = self.suite / "scratch"
        result = hydrate(ok=False, use_suite_lock=True, destination=nested)
        self.assertIn("outside the suite", result["error"])
        self.assertFalse(nested.exists())
        self.assertEqual(snapshot(self.suite), before)
        self.assertEqual(fetched, list(urls.values()))
        expected_revisions[urls["governance"]] = tip
        observed = hydrate(use_suite_lock=True, destination=adopted_checkouts)
        self.assertEqual(observed["lockSha256"], sha256(suite_lock.read_bytes()).hexdigest())
        for key, url in urls.items():
            self.assertEqual(git(adopted_checkouts / key, "rev-parse", "HEAD"), expected_revisions[url])
        self.assertEqual(snapshot(self.suite), before)

        lock["repositories"]["governance"]["repository"] = "example/redirect"
        suite_lock.write_text(json.dumps(lock), encoding="utf-8")
        rejected = workspace / "rejected"
        self.assertIn("Invalid governance pin", hydrate(ok=False, use_suite_lock=True, destination=rejected)["error"])
        self.assertFalse(rejected.exists())
        self.assertEqual(fetched, list(urls.values()) * 2)

    @unittest.skipUnless(TOOL or (ROOT / "upstream/agentic").is_dir(), "Requires the pinned runtime")
    def test_installed_host(self):
        suite_id = self.init()["suiteId"]
        home = self.suite.parent.resolve() / "private"
        home.mkdir(mode=0o700)
        grant = {"suiteId": suite_id, "root": str(self.suite.resolve()), "launch": "fixture@1",
                 "operators": {"agent/ceo": sha256(b"fixture").hexdigest()}}
        (home / "grant.json").write_text(json.dumps(grant), encoding="utf-8")
        self.env.update(VC_RUNTIME_HOME=str(home), VC_RUNTIME_TOKEN="fixture")
        self.assertEqual(self.invoke("host", "init")["state"], "stopped")
        self.assertEqual(self.invoke("start")["state"], "running")
        self.invoke("host", "readiness", ok=False)
        self.assertEqual(self.invoke("status")["state"], "running")
        self.assertEqual(self.invoke("stop")["state"], "stopped")
        self.env["VC_RUNTIME_TOKEN"] = "wrong"
        self.invoke("status", ok=False)

    @unittest.skipUnless(TOOL or (ROOT / "upstream/agentic").is_dir(), "Requires the pinned runtime")
    def test_provision_and_ceo_commands(self):
        suite_id = self.init()["suiteId"]
        home = self.suite.parent.resolve() / "operator"
        home.mkdir(mode=0o700)
        self.env.update(VC_RUNTIME_HOME=str(home), VC_RUNTIME_TOKEN="ceo")
        roles = [dict(address="agent/" + role, credential=sha256(role.encode()).hexdigest())
                 for role in ("ceo", "pm", "po", "ta", "scribe", "auditor", "supervisor")]
        launch = dict(suiteId=suite_id, root=str(self.suite.resolve()), launch="fixture@1", roles=roles, governance=str(home / "governance"))
        path = home / "launch.json"
        path.write_text(json.dumps(launch), encoding="utf-8")
        self.invoke("provision")
        self.assertIn("baseline.json", self.invoke("qualify", "observe", ok=False)["error"])
        grant = (home / "grant.json").read_bytes()
        self.invoke("provision")
        path.write_text(json.dumps(dict(launch, launch="changed@2")), encoding="utf-8")
        self.invoke("provision", ok=False)
        self.assertEqual(grant, (home / "grant.json").read_bytes())
        self.invoke("serve", "--once", "--role", "pm", ok=False)
        self.env["VC_RUNTIME_TOKEN"] = "pm"
        self.invoke("serve", "--once", "--role", "pm")
        request = home / "request.json"
        request.write_text(json.dumps(dict(id="one", question="Review launch?")), encoding="utf-8")
        self.invoke("ceo", "escalate", "--input", str(request))
        request.write_text(json.dumps(dict(id="one", answer="Review")), encoding="utf-8")
        self.invoke("ceo", "decide", "--input", str(request), ok=False)
        self.env["VC_RUNTIME_TOKEN"] = "ceo"
        self.invoke("ceo", "decide", "--input", str(request))
        self.assertEqual(self.invoke("ceo")["decisions"][0]["answer"], "Review")
        self.assertEqual(self.invoke("status")["state"], "stopped")

    def test_application_smoke(self):
        self.init()
        self.env["VC_RUNTIME_TOKEN"] = "must-stay-private"
        windows = os.name == "nt"
        script = self.suite / ("probe.cmd" if windows else "probe")
        check = ("@if defined VC_RUNTIME_TOKEN exit /b 2\n@if not exist framework.json exit /b 3\n"
                 if windows else "#!/bin/sh\n[ -z \"$VC_RUNTIME_TOKEN\" ] && test -f framework.json || exit 2\n")
        for code in (0, 1):
            script.write_text(check + ("exit /b " if windows else "exit ") + str(code) + "\n", encoding="utf-8")
            script.chmod(0o700)
            self.invoke("smoke", "--application", str(script), ok=code == 0)

    def test_pin_drift_and_upgrade(self):
        self.init()
        new = sha256(self.lock.read_bytes()).hexdigest()
        manifest = json.loads(self.lock.read_bytes())
        manifest["repositories"]["agentic"]["revision"] = "a" * 40
        self.lock.write_text(json.dumps(manifest), encoding="utf-8")
        before = snapshot(self.suite)
        self.invoke("validate", ok=False)
        self.invoke("init", "--name", "example-suite", ok=False)
        preview = self.invoke("upgrade")
        old = sha256(self.lock.read_bytes()).hexdigest()
        self.assertEqual((preview["from"], preview["to"]), (old, new))
        self.invoke("upgrade", "--apply", ok=False)
        self.assertEqual(before, snapshot(self.suite))
        decision = self.suite.parent / "decision.json"
        suite_id = json.loads((self.suite / "framework.json").read_bytes())["suiteId"]

        def apply(expected, ok):
            decision.write_text(json.dumps({"suiteId": suite_id, "from": expected, "to": new,
                                            "decision": "decision/upgrade@1"}), encoding="utf-8")
            return self.invoke("upgrade", "--apply", "--input", str(decision), ok=ok)

        apply("0" * 64, False)
        self.assertEqual(before, snapshot(self.suite))
        self.assertTrue(apply(old, True)["requalificationRequired"])
        self.invoke("validate")
        self.assertEqual(json.loads(self.lock.read_bytes()), json.loads((ROOT / self.lock.name).read_bytes()))

    def test_drift_detection(self):
        self.init()
        clean = self.invoke("drift")
        self.assertFalse(clean["drifted"])
        self.assertEqual(clean["behind"], {})
        manifest = json.loads(self.lock.read_bytes())
        manifest["repositories"]["agentic"]["revision"] = "a" * 40
        self.lock.write_text(json.dumps(manifest), encoding="utf-8")
        drifted = self.invoke("drift", ok=False)
        self.assertTrue(drifted["drifted"])
        self.assertEqual(drifted["behind"]["agentic"]["revision"], "a" * 40)
        self.assertEqual(drifted["current"]["agentic"]["revision"],
                         json.loads((ROOT / "framework-lock.json").read_bytes())["repositories"]["agentic"]["revision"])

    def test_validate_reports_machine_readable_drift(self):
        self.init()
        manifest = json.loads(self.lock.read_bytes())
        manifest["repositories"]["agentic"]["revision"] = "a" * 40
        self.lock.write_text(json.dumps(manifest), encoding="utf-8")
        failed = self.invoke("validate", ok=False)
        self.assertIn("Pin mismatch", failed["error"])
        self.assertTrue(failed["drift"]["drifted"])
        self.assertEqual(failed["drift"]["behind"]["agentic"]["revision"], "a" * 40)
        self.assertEqual(failed["drift"]["current"]["agentic"]["revision"],
                         json.loads((ROOT / "framework-lock.json").read_bytes())["repositories"]["agentic"]["revision"])

    def test_uninstall_removes_framework_and_preserves_suite_content(self):
        requirement = self.suite / "docs/business/requirements/board/game.md"
        requirement.parent.mkdir(parents=True)
        requirement.write_bytes(b"# Game\r\n\r\nPreserve this.\r\n")
        source = self.suite / "src" / "game.cs"
        source.parent.mkdir(parents=True)
        source.write_bytes(b"// game\r\n")
        self.init()
        suite_id = json.loads((self.suite / "framework.json").read_bytes())["suiteId"]
        agents_before = (self.suite / "AGENTS.md").read_bytes()
        gitignore_before = (self.suite / ".gitignore").read_bytes()
        result = self.invoke("uninstall", "--input", self.decision_file())
        self.assertEqual(result["structure"], "uninstalled")
        self.assertEqual(result["suiteId"], suite_id)
        for name in ("framework.json", "framework-lock.json", "AGENTS.md", "docs/design/README.md",
                     "docs/plan/status.md", "docs/business/ontology.md",
                     ".github/workflows/framework.yml", ".githooks/pre-commit", ".githooks/pre-push"):
            self.assertFalse((self.suite / name).exists(), name)
        self.assertEqual(result["removed"], sorted(result["removed"]))
        for name in ("framework.json", "framework-lock.json", "AGENTS.md"):
            self.assertIn(name, result["removed"])
        # Suite-owned content survives byte-for-byte, including the intake index.
        self.assertEqual(requirement.read_bytes(), b"# Game\r\n\r\nPreserve this.\r\n")
        self.assertEqual(source.read_bytes(), b"// game\r\n")
        self.assertTrue((self.suite / "docs/business/intake.json").is_file())
        # Removed bytes are archived for recovery under docs/plan/uninstall/<revision>.
        archived = self.suite / result["archived"]
        record = json.loads((archived / "record.json").read_bytes())
        self.assertEqual(record["suiteId"], suite_id)
        self.assertEqual(record["decision"], "decision/uninstall@1")
        self.assertEqual(result["decision"], "decision/uninstall@1")
        self.assertEqual(result["host"], "absent")
        self.assertEqual({entry["path"] for entry in record["files"]}, set(result["removed"]))
        for entry in record["files"]:
            self.assertEqual(sha256((archived / entry["path"]).read_bytes()).hexdigest(), entry["sha256"])
        self.assertEqual((archived / "AGENTS.md").read_bytes(), agents_before)
        self.assertEqual((archived / ".gitignore").read_bytes(), gitignore_before)
        # The framework ignore rule was the only rule, so .gitignore is removed.
        self.assertEqual(result["gitignore"], "reverted")
        self.assertFalse((self.suite / ".gitignore").exists())

    def test_uninstall_preserves_suite_ignore_rules(self):
        (self.suite / ".gitignore").write_bytes(b"local-only/\n")
        self.init()
        self.assertIn("/.agentic/local/", (self.suite / ".gitignore").read_text())
        result = self.invoke("uninstall", "--input", self.decision_file())
        self.assertEqual(result["gitignore"], "reverted")
        remaining = (self.suite / ".gitignore").read_text()
        self.assertIn("local-only/", remaining)
        self.assertNotIn("/.agentic/local/", remaining)

    def test_uninstall_requires_initialized_suite(self):
        failure = self.invoke("uninstall", ok=False)
        self.assertIn("Suite not initialized", failure["error"])
        self.assertEqual(snapshot(self.suite), {})
        failure = self.invoke("validate", ok=False)
        self.assertIn("Suite not initialized", failure["error"])

    def test_uninstall_requires_bound_external_decision(self):
        self.init()
        before = snapshot(self.suite)
        failure = self.invoke("uninstall", ok=False)
        self.assertIn("External decision required", failure["error"])
        inside = self.suite / "decision.json"
        inside.write_text(json.dumps({"suiteId": "00000000-0000-0000-0000-000000000000",
                                      "framework": self.framework_revision(),
                                      "decision": "decision/uninstall@1"}), encoding="utf-8")
        failure = self.invoke("uninstall", "--input", str(inside), ok=False)
        self.assertIn("External decision required", failure["error"])
        inside.unlink()
        for overrides in ({"suiteId": "00000000-0000-0000-0000-000000000000"},
                          {"framework": "0" * 40}, {"decision": "decision/uninstall@0"}):
            failure = self.invoke("uninstall", "--input", self.decision_file(**overrides), ok=False)
            self.assertIn("Decision mismatch", failure["error"])
        self.assertEqual(before, snapshot(self.suite))

    def test_uninstall_host_guard_blocks_active_host(self):
        self.init()
        self.runtime_home({"state": "running", "jobs": {"job-1": {"state": "running"}}})
        before = snapshot(self.suite)
        failure = self.invoke("uninstall", "--input", self.decision_file(), ok=False)
        self.assertIn("Host is active", failure["error"])
        self.assertEqual(before, snapshot(self.suite))
        result = self.invoke("uninstall", "--input", self.decision_file(), "--force")
        self.assertEqual(result["structure"], "uninstalled")
        self.assertEqual(result["host"], "overridden")

    def test_uninstall_host_guard_blocks_inflight_jobs(self):
        self.init()
        self.runtime_home({"state": "stopped", "jobs": {"job-1": {"state": "running"}}})
        failure = self.invoke("uninstall", "--input", self.decision_file(), ok=False)
        self.assertIn("Host is active", failure["error"])
        self.assertTrue((self.suite / "framework.json").is_file())

    def test_uninstall_host_guard_passes_when_stopped(self):
        self.init()
        self.runtime_home({"state": "stopped", "jobs": {}})
        result = self.invoke("uninstall", "--input", self.decision_file())
        self.assertEqual(result["host"], "stopped")
        self.assertEqual(result["structure"], "uninstalled")

    def test_uninstall_host_guard_fails_closed_on_unreadable_state(self):
        self.init()
        home = self.suite.parent / "runtime home"
        home.mkdir()
        (home / "runtime.db").write_bytes(b"not a database")
        self.env["VC_RUNTIME_HOME"] = str(home)
        failure = self.invoke("uninstall", "--input", self.decision_file(), ok=False)
        self.assertIn("Cannot confirm host state", failure["error"])
        result = self.invoke("uninstall", "--input", self.decision_file(), "--force")
        self.assertEqual(result["host"], "overridden")

    def test_force_requires_uninstall(self):
        self.init()
        failure = self.invoke("validate", "--force", ok=False)
        self.assertIn("--force requires uninstall", failure["error"])


class Purity(unittest.TestCase):
    """The framework is stand-alone: no project-instance references and no machine paths."""

    def test_no_project_instance_references(self):
        run = subprocess.run([sys.executable, str(ROOT / "tools/check_purity.py")],
                             cwd=ROOT, capture_output=True, text=True, timeout=120)
        self.assertEqual(run.returncode == 0, True, run.stdout + run.stderr)


if __name__ == "__main__":
    unittest.main()
