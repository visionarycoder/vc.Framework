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
    def invoke(self, *args, request=None, timeout=90, **environment):
        env = {k: v for k, v in os.environ.items() if not k.startswith("VC_RUNTIME_")}
        return subprocess.run([sys.executable, DRIVER, *args], input=json.dumps(request),
                              env={**env, **environment}, text=True, capture_output=True, timeout=timeout)

    def request(self, key):
        guide = (ROOT / "upstream/governance/docs/ONBOARDING.md").read_text(encoding="utf-8")
        row = next(line for line in guide.splitlines() if line.startswith(f"| {key} |"))
        _, action, expected = (cell.strip() for cell in row.strip("|").split("|"))
        return dict(executionId="test", task=dict(id=key, baselineSha256="a" * 64,
                                                 action=action, expected=expected))

    def test_system_design_approval_routes(self):
        result = self.invoke("--driver", request=self.request("Q12"), timeout=180)
        self.assertEqual(result.returncode, 2, result.stderr or result.stdout)
        trace = json.loads(result.stdout)
        self.assertEqual((trace["id"], trace["state"]), ("Q12", "blocked"))
        self.assertNotIn("decision", trace)
        effects = trace["effects"]
        self.assertEqual(effects["routes"], [["agent/ea"], ["agent/ceo"], ["agent/ceo", "agent/ea"]])
        self.assertEqual(len(set(effects["approvals"])), 3)
        self.assertEqual(effects["assigned"], 3)
        for key in ("staleApproval", "differentRevision", "missingSecondDecision", "changedReviewEvidence",
                    "changedDecision", "changedMandate"):
            with self.subTest(action=key):
                self.assertTrue(effects["denied"][key])

    def test_architecture_rejections_hold_affected_implementation(self):
        result = self.invoke("--driver", request=self.request("Q54"), timeout=180)
        self.assertEqual(result.returncode, 2, result.stderr or result.stdout)
        trace = json.loads(result.stdout)
        self.assertEqual((trace["id"], trace["state"]), ("Q54", "blocked"))
        self.assertNotIn("decision", trace)
        effects = trace["effects"]
        decisions = effects["decisions"]
        self.assertEqual(len({review["design"] for review in decisions.values()}), 4)
        for key in ("shared-ifx", "shared-business-object", "missing-nested-inventory"):
            with self.subTest(case=key):
                rejected = decisions[key]
                self.assertEqual((rejected["outcome"], rejected["actor"]), ("rejected", "agent/ea"))
                self.assertIsNone(rejected["approval"])
                self.assertIn("resolve all current system design approvals", effects["denied"][key])
        self.assertIn("ShipmentReference, which has no boundary type inventory entry",
                      decisions["missing-nested-inventory"]["finding"])
        approved = decisions["component-owned"]
        self.assertEqual((approved["outcome"], approved["actor"]), ("accepted", "agent/ea"))
        self.assertTrue(approved["approval"].startswith("design-approval/"))
        self.assertIn("ShipmentReference definition and its billing consumer", approved["finding"])
        self.assertIn("resolve all current system design approvals",
                      effects["denied"]["component-owned:unreviewed"])
        self.assertEqual(effects["assigned"], 3)
        self.assertEqual(effects["dispatch"], "queued")

    def test_code_reuse_requires_deployment_evidence(self):
        for number in range(55, 69):
            key = f"Q{number}"
            with self.subTest(case=key):
                request = self.request(key)
                result = self.invoke("--driver", request=request)
                self.assertEqual(result.returncode, 2, result.stderr or result.stdout)
                trace = json.loads(result.stdout)
                self.assertEqual((trace["id"], trace["state"]), (key, "blocked"))
                self.assertIs(trace["effects"]["exercised"], False)
                self.assertEqual(trace["effects"]["requirement"], request["task"]["action"])
                self.assertIn(key, trace["effects"]["gaps"][0])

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

    def test_ontology_change_routes_and_reassigns_affected_ready_work(self):
        result = self.invoke("--driver", request=self.request("Q01"), timeout=120)
        self.assertEqual(result.returncode, 2, result.stderr or result.stdout)
        effects = json.loads(result.stdout)["effects"]
        self.assertEqual(effects["decision"]["actor"], "agent/po")
        self.assertEqual(effects["decision"]["sha256"], effects["receipt"]["sha256"])
        self.assertIn("link the routed ontology change", effects["unlinked"])
        self.assertIn("ontology input invalidated", effects["staleAssignment"])
        self.assertIn("ontology prerequisite invalidated", effects["stalePrerequisite"])
        self.assertEqual(effects["resumed"], "dependent-2")
        self.assertTrue(any("stale evidence" in error for error in effects["invalidated"]))
        self.assertRegex(effects["renewed"], "^[0-9a-f]{64}$")
        addition = effects["addition"]
        self.assertEqual(addition["entry"], "ontology/orders/order-item")
        self.assertTrue(addition["existingEntryPinsKept"])
        self.assertIn("separately approved scope", addition["denied"]["domain"])
        self.assertIn("differs from the addressed change", addition["denied"]["broadened"])
        self.assertRegex(addition["receipt"]["sha256"], "^[0-9a-f]{64}$")
        continuation = effects["plannedContinuation"]
        self.assertEqual(continuation["effect"]["state"], "applied")
        self.assertIn("all approved outcome ontology inputs", continuation["incomplete"])
        self.assertIn("Stale ontology artifact", continuation["frozen"])
        self.assertIn("stale PM decision", continuation["stale"])

    def test_review_and_gap_are_distinct(self):
        for key, code, state in (("Q02", 2, "blocked"), ("Q20", 0, "review-required"), ("Q42", 2, "blocked"),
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
                self.assertEqual([r["revision"] for r in receipts], ["1"] if key == "Q20" else ["1", "2"])
                for receipt in receipts:
                    self.assertRegex(receipt["sha256"], "^[0-9a-f]{64}$")
                if key == "Q20":
                    self.assertEqual(trace["effects"]["projection"]["notices"][0]["reason"],
                                     "destination revision changed")

    def test_candidate_reviews_require_independent_principals(self):
        for key, alias in (("Q05", "alias"), ("Q21", "aa/database/orders-schema")):
            with self.subTest(key=key):
                result = self.invoke("--driver", request=self.request(key), timeout=120)
                self.assertEqual(result.returncode, 2, result.stderr or result.stdout)
                effects = json.loads(result.stdout)["effects"]
                self.assertIn("independent of contributors", effects["rejected"][alias])
                self.assertIn("contributing-principal", effects["contributors"])
                self.assertEqual(effects["independent"]["actor"], "agent/ea")
                self.assertEqual(effects["reviewRevision"], 5)
                if key == "Q21":
                    self.assertIn("independent of contributors", effects["rejected"]["po"])
                    self.assertIn("agent/po", effects["contributors"])

    def test_scoped_assignment_handoffs(self):
        for key in ("Q26", "Q32", "Q47"):
            with self.subTest(case=key):
                result = self.invoke("--driver", request=self.request(key), timeout=180)
                self.assertIn(result.returncode, (0, 2), result.stderr or result.stdout)
                trace = json.loads(result.stdout)
                effects = trace["effects"]
                self.assertEqual(trace["id"], key)
                if key == "Q26":
                    intent = effects["assignmentIntent"]
                    self.assertEqual(intent["owner"], "agent/po")
                    for field in ("outcomeMismatch", "omittedPreservation", "wrongOwner", "unresolved"):
                        self.assertTrue(intent[field])
                    self.assertRegex(intent["replacement"], "^[0-9a-f]{64}$")
                    plan = effects["planGate"]
                    for field in ("missingReview", "staleReview", "incomplete", "duplicate", "genericReceipt"):
                        self.assertTrue(plan[field])
                    for discipline in ("production", "test", "infrastructure", "generated"):
                        observed = plan["effects"][discipline]
                        self.assertTrue(observed["wrongApprover"])
                        self.assertTrue(observed["staleDispatch"])
                        self.assertRegex(observed["write"]["sha256"], "^[0-9a-f]{64}$")
                    for field in ("stale-effect", "expanded-effect"):
                        self.assertTrue(plan["effects"][field])
                elif key == "Q32":
                    self.assertTrue(effects["staleAssignmentRejected"])
                    self.assertTrue(effects["staleProof"])
                    self.assertTrue(effects["digestMismatch"])
                    self.assertTrue(effects["rebound"])
                    self.assertTrue(effects["supported"])
                else:
                    routing = effects["specialistRouting"]
                    self.assertIn("component differs from architect", routing["mismatchedScope"])
                    self.assertIn("owner and expected revision required", routing["crossScopeWrite"])
                    self.assertIn("selected release migration bytes differ", effects["migration"]["changedReleaseMigration"])
                    for item, address in (("access-design", "agent/aa/access/orders"),
                                          ("schema-design", "agent/aa/database/orders-schema")):
                        receipt = routing["receipts"][item]
                        self.assertEqual(receipt["actor"], address)
                        self.assertRegex(receipt["assignment"], "^[0-9a-f]{64}$")
                        self.assertRegex(receipt["publication"], "^[0-9a-f]{64}$")

    def test_published_contract_only_service_caller(self):
        result = self.invoke("--driver", request=self.request("Q31"), timeout=180)
        self.assertEqual(result.returncode, 2, result.stderr or result.stdout)
        trace = json.loads(result.stdout)
        self.assertEqual((trace["id"], trace["state"]), ("Q31", "blocked"))
        self.assertNotIn("decision", trace)
        effects = trace["effects"]
        self.assertEqual(effects["forbiddenReference"], "VC3700")
        self.assertEqual(effects["forbiddenProjectReference"], "VC3700")
        self.assertEqual(effects["result"], "1")
        self.assertTrue(effects["substituteRejected"])
        self.assertRegex(effects["managerBeforeProvider"], "^[0-9a-f]{64}$")

    def test_release_checks_approved_artifact_bytes(self):
        result = self.invoke("--driver", request=self.request("Q10"))
        self.assertEqual(result.returncode, 2, result.stderr or result.stdout)
        trace = json.loads(result.stdout)
        self.assertEqual((trace["id"], trace["state"]), ("Q10", "blocked"))
        self.assertNotIn("decision", trace)
        effects = trace["effects"]
        self.assertEqual((effects["accepted"], effects["completed"], effects["promotion"]["revision"]), (6, 7, 1))
        self.assertRegex(effects["original"], "^[0-9a-f]{64}$")
        self.assertNotEqual(effects["original"], effects["replacement"])
        self.assertTrue(effects["promotion"]["address"].startswith("release-promotion/"))
        self.assertIn("Missing protected release artifact bytes", effects["denied"]["missingBytes"])
        for action in ("acceptanceBytes", "changedBytes", "completionReplay", "promotionBytes", "promotionReplay"):
            with self.subTest(action=action):
                self.assertIn("Release artifact bytes differ", effects["denied"][action])

    def test_duplicate_scan_requires_current_independent_decisions(self):
        result = self.invoke("--driver", request=self.request("Q27"), timeout=180)
        self.assertEqual(result.returncode, 2, result.stderr or result.stdout)
        trace = json.loads(result.stdout)
        self.assertEqual((trace["id"], trace["state"]), ("Q27", "blocked"))
        self.assertNotIn("decision", trace)
        effects = trace["effects"]
        self.assertEqual((effects["accepted"], effects["completed"]), (6, 7))
        self.assertEqual(effects["components"], ["engine/transfers", "manager/orders"])
        for field in ("candidates", "scans", "dismissals", "proposals", "decisions"):
            with self.subTest(field=field):
                self.assertEqual(len(set(effects[field])), 2)
        self.assertNotEqual(effects["findings"]["independent"], effects["findings"]["shared"])
        self.assertRegex(effects["deferred"], "^[0-9a-f]{64}$")
        failures = dict(contributorScan="independent observer", functionalSubstitution="functional verification",
                        corruptedScan="report is missing or changed", corruptedReview="report is missing or changed",
                        wrongReviewer="suite-local IFX AA", wrongFinding="outside the independent scan",
                        wrongDecisionMaker="requires SA", changedScope="affected proposal scope",
                        staleScan="candidate bytes", staleDisposition="candidate bytes", staleDecision="candidate bytes",
                        missingScan="current independent duplicate scan", substitutedScan="candidate",
                        unreviewed="every independent duplicate finding", undecided="SA duplicate proposal decision",
                        missingDebt="independent debt scan", openDebt="unresolved P1 debt")
        for action, reason in failures.items():
            with self.subTest(action=action):
                self.assertIn(reason, effects["denied"][action])

    def test_product_rank_drives_work_selection_and_claim(self):
        result = self.invoke("--driver", request=self.request("Q17"))
        self.assertEqual(result.returncode, 2, result.stderr or result.stdout)
        effects = json.loads(result.stdout)["effects"]
        selection = effects["selection"]
        self.assertEqual(selection["assessments"], [
            dict(item="checkout", revision=2, reason="Missing or stale dependency: provider")])
        self.assertEqual(effects["dispatch"]["selection"], selection["reference"])
        self.assertEqual(effects["claim"], effects["dispatch"])
        for action in ("missingOrder", "wrongOrderRole", "wrongSelectionRole", "missingSelection",
                       "staleSelection", "queueOverride", "eligibleHigher", "undispatchedHigher"):
            self.assertTrue(effects["denials"][action])

    def test_ifx_rollout_requires_published_capability_and_verified_consumers(self):
        result = self.invoke("--driver", request=self.request("Q28"), timeout=180)
        self.assertEqual(result.returncode, 2, result.stderr or result.stdout)
        trace = json.loads(result.stdout)
        self.assertEqual((trace["id"], trace["state"]), ("Q28", "blocked"))
        self.assertNotIn("decision", trace)
        effects = trace["effects"]
        self.assertEqual(effects["producerRevision"], 7)
        for field in ("publication", "availability", "guidance", "closure", "released"):
            self.assertTrue(effects[field])
        components = {"manager/orders", "engine/transfers"}
        self.assertEqual(set(effects["recipients"]), {"agent/aa/" + item for item in components})
        for field in ("tickets", "migrations"):
            self.assertEqual(set(effects[field]), components)
            self.assertEqual(len(set(effects[field].values())), 2)
        failures = dict(unpublished="current IFX Surface Area publication", invisible="current IFX Surface Area publication",
                        unaccepted="complete the authorized implementation work", wrongPublisher="requires scribe",
                        staleProducer="work completion is missing or changed", unconfirmedSurface="observed IFX availability",
                        staleSurface="authorized work effect changed", wrongGuide="SA guidance requires",
                        unapprovedConsumer="outside the approved SA migration scope", heldDependent="rollout reconciliation",
                        wrongTicketIssuer="PM, exact guidance", alteredTicket="differs from its approved ticket",
                        unverifiedMigration="complete the authorized implementation work",
                        wrongMigrationObserver="independent observer", partialClosure="independent migration required",
                        staleMigration="authorized work effect changed", wrongClosure="requires scribe")
        for field, reason in failures.items():
            with self.subTest(field=field):
                self.assertIn(reason, effects["denied"][field])

    def test_registered_worker_cannot_dispatch_before_qualification(self):
        result = self.invoke("--driver", request=self.request("Q41"), timeout=180)
        self.assertEqual(result.returncode, 2, result.stderr or result.stdout)
        trace = json.loads(result.stdout)
        self.assertEqual(trace["effects"]["early"], "Denied before qualification, queue empty")
        self.assertIn("agent/developer", trace["effects"]["bindings"])

    def test_staged_scribe_intake_survives_replacement(self):
        result = self.invoke("--driver", request=self.request("Q22"), timeout=120)
        self.assertEqual(result.returncode, 2, result.stderr or result.stdout)
        trace = json.loads(result.stdout)
        self.assertEqual((trace["id"], trace["state"]), ("Q22", "blocked"))
        self.assertNotIn("decision", trace)
        effects = trace["effects"]
        self.assertTrue(effects["recovered"]["receiptRelayStopped"])
        self.assertEqual([receipt["revision"] for receipt in effects["confirmed"]], ["1", "2"])
        intake = effects["hostedIntake"]
        self.assertRegex(intake["retained"]["receipt"], "^[0-9a-f]{64}$")
        self.assertEqual(intake["outcome"]["revision"], 1)
        self.assertTrue(intake["applyReplyInterrupted"])
        self.assertTrue(intake["requiresReconciliation"])
        self.assertEqual(intake["stale"]["status"], "stale")
        self.assertGreater(intake["replacementGeneration"], intake["retained"]["generation"])
        self.assertIn("apply the retained staged transition", intake["denied"]["bypass"])
        self.assertIn("staged transition ID reused with different inputs", intake["denied"]["conflict"])
        self.assertIn("obsolete staged transition generation", intake["denied"]["stale"])

    def test_refuses_existing_run(self):
        with TemporaryDirectory() as tmp:
            output = Path(tmp)
            (output / "baseline.json").write_bytes(b"previous")
            result = self.invoke("--output", output)
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertEqual({p.name: p.read_bytes() for p in output.iterdir()}, {"baseline.json": b"previous"})


if __name__ == "__main__":
    unittest.main()
