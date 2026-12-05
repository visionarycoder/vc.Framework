"""Black-box checks against the source CLI or an installed vc tool."""

from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
TOOL = os.getenv("VC_TEST_TOOL")
CLI = [TOOL, "framework"] if TOOL else [sys.executable, str(ROOT / "tools/framework.py")]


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
        return self.invoke("init", "--name", "Gamer")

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
        self.assertEqual(json.loads(self.lock.read_bytes()), json.loads((ROOT / self.lock.name).read_bytes()))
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
        self.invoke("init", "--name", "Gamer", ok=False)
        self.assertEqual(before, snapshot(self.suite))

    def test_readiness_and_schema(self):
        self.init()
        self.assertEqual(self.invoke("validate")["readiness"], "unchecked")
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
        self.invoke("start", ok=False)
        self.assertEqual(self.invoke("status")["state"], "stopped")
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
        self.invoke("init", "--name", "Gamer", ok=False)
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


if __name__ == "__main__":
    unittest.main()
