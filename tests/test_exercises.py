"""Exercise the driver protocol against the source build after integration smoke."""
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]
DRIVER = ROOT / "tools/exercises/run.py"


class Exercises(unittest.TestCase):
    def invoke(self, *args, request=None, **environment):
        env = {k: v for k, v in os.environ.items() if not k.startswith("VC_RUNTIME_")}
        return subprocess.run([sys.executable, DRIVER, *args], input=json.dumps(request),
                              env={**env, **environment}, text=True, capture_output=True, timeout=90)

    def request(self, key):
        guide = (ROOT / "upstream/governance/docs/ONBOARDING.md").read_text(encoding="utf-8")
        row = next(line for line in guide.splitlines() if line.startswith(f"| {key} |"))
        _, action, expected = (cell.strip() for cell in row.strip("|").split("|"))
        return dict(executionId="test", task=dict(id=key, baselineSha256="a" * 64,
                                                 action=action, expected=expected))

    def test_rejects_credentials_and_changed_or_unknown_cases(self):
        request = self.request("Q19")
        blocked = self.invoke("--driver", request=request, VC_RUNTIME_TOKEN="private-fixture")
        self.assertNotEqual(blocked.returncode, 0)
        self.assertNotIn("private-fixture", blocked.stderr + blocked.stdout)
        for field in ("id", "action", "expected", "baselineSha256"):
            with self.subTest(field=field):
                invalid = self.request("Q19")
                invalid["task"][field] = "unknown"
                result = self.invoke("--driver", request=invalid)
                self.assertEqual(result.returncode, 1, result.stderr)
                self.assertFalse(result.stdout)

    def test_review_and_gap_are_distinct(self):
        for key, code, state in (("Q02", 2, "blocked"), ("Q20", 2, "blocked"), ("Q42", 2, "blocked"),
                                 ("Q45", 0, "review-required")):
            result = self.invoke("--driver", request=self.request(key))
            self.assertEqual(result.returncode, code, f"{key} {result.stderr or result.stdout}")
            trace = json.loads(result.stdout)
            self.assertEqual((trace["id"], trace["executionId"], trace["state"]), (key, "test", state))
            self.assertNotIn("decision", trace)
            if code:
                self.assertTrue(trace["effects"]["gaps"])
                if key == "Q42":
                    self.assertIn("Missing ontology artifact", trace["effects"]["withoutOntology"])
                    self.assertRegex(trace["effects"]["ontology"]["sha256"], "^[0-9a-f]{64}$")
            else:
                receipts = trace["effects"]["confirmed"]
                self.assertEqual([r["revision"] for r in receipts], ["1", "2"])
                for receipt in receipts:
                    self.assertRegex(receipt["sha256"], "^[0-9a-f]{64}$")

    def test_refuses_existing_run(self):
        with TemporaryDirectory() as tmp:
            output = Path(tmp)
            (output / "baseline.json").write_bytes(b"previous")
            result = self.invoke("--output", output)
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertEqual({p.name: p.read_bytes() for p in output.iterdir()}, {"baseline.json": b"previous"})


if __name__ == "__main__":
    unittest.main()
