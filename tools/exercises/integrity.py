"""Probe actual LSI, Scribe and lifecycle decisions on disposable work."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from common import check, gov, validator


def verify(path, manifest, expected=None):
    path.write_text(json.dumps(manifest), encoding="utf-8")
    run = subprocess.run(["dotnet", validator, "--integrity", path], capture_output=True, text=True, timeout=30)
    if expected is None:
        check(run.returncode == 0, run.stderr)
        return sha256(path.read_bytes()).hexdigest()
    check(run.returncode == 1 and expected in run.stderr, f"Expected {expected}, got {run.stderr}")
    return [line.removeprefix(str(path) + ": ") for line in run.stderr.splitlines()]


def ontology(path, manifest):
    from lifecycle import trial
    name = "docs/business/ontology.md"
    with trial(gate="ready", ontology=False) as call:
        target = call.suite / name
        target.parent.mkdir(parents=True, exist_ok=True)
        intake = call("init", "ceo")["intake"]
        check(intake == ["ontology", "requirements"], "Duplicate PO intake")
        content = (gov / "templates/project-delivery" / name).read_text(encoding="utf-8")
        content = content.replace("version: 1.0.0", "version: 1.0.1").replace("Revision: 1", "Revision: 2", 1)
        proposal = dict(path=name, expected=None, content=content)
        denied = call("propose", "sa", denied=True, id="proposal", **proposal)
        check(not target.exists(), "SA changed the ontology")
        owned = call.begin("fixture-ontology", "po", markdown={name: ["create"]})
        call("propose", "po", id="approved", **proposal, job=owned["id"], lease=owned["lease"])
        receipt = call("publish", "scribe", id="approved")
        check(sha256(target.read_bytes()).hexdigest() == receipt["sha256"], "Wrong Scribe revision")
        unaffected = verify(path, manifest)
        manifest["changeSet"] = "changeset/dependent"
        verify(path, manifest)
        manifest["inputs"][0].update(revision=2, sha256=receipt["sha256"])
        expired = verify(path, manifest, "checkpoint is stale")
        check(any("stale evidence" in line for line in expired), "Reused old evidence")
        return dict(intake=intake, denied=denied, receipt=receipt, unaffected=unaffected, invalidated=expired,
                    gaps=["No automated proposal routing, dependency propagation or reassignment from PO changes."])


def source(n):
    from lifecycle import trial
    handler, test, contract = "Manager/Handlers/Order.cs", "Tests/Order.cs", "Engine/IOrder.cs"
    with trial(documents={"agent/developer": [handler], "agent/test-developer": [test], "agent/sa": [contract]}) as call:
        target = (handler, test, contract)[n - 2]
        path = call.suite / target
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"// original")
        original = sha256(path.read_bytes()).hexdigest()
        job = call.begin("handler", "developer", "Edit " + handler)
        check(job["id"] == "handler", "Developer did not receive assignment")
        proposal = dict(path=target, content="// changed", expected=original)
        proof = dict(job=job["id"], lease=job["lease"])
        results = {}
        if n != 2:
            results["developer"] = call("propose", "developer", id="outside", denied=True, **proposal, **proof)
        if n == 3:
            call("ack", "developer", id=job["id"], lease=job["lease"], result="rejected")
            call.queue("second", "developer", "Request test role")
            fresh = call("receive", "developer")
            check(fresh["lease"] != job["lease"], "Reused the developer execution")
            results["renamed"] = call("propose", "developer", id="new-execution", denied=True, **proposal, job=fresh["id"], lease=fresh["lease"])
            independent = call.begin("independent", "test-developer", "Edit " + test)
            proof = dict(job=independent["id"], lease=independent["lease"])
        if n == 4:
            results["afterDenial"] = call("read", "pm", id="handler")["state"]
            call("fail", "developer", id=job["id"], lease=job["lease"], result="out of scope")
            results["state"] = call("read", "pm", id="handler")["state"]
            check(results["state"] == "blocked", "Failed assignment still active")
        else:
            actor = "developer" if n == 2 else "test-developer"
            results["sourcePublication"] = call("propose", actor, id="assigned", denied=True, **proposal, **proof)
        check(sha256(path.read_bytes()).hexdigest() == original, "Unauthorized source mutation")
        return dict(target=target, original=original, observations=results,
                    gaps=[{2: "Scribe only publishes Markdown. No AA-authorized source edit and diff.",
                           3: "No cross-execution lineage check or TA-authorized unit test source writer.",
                           4: "Manual failure blocks work, but denied source edits do not trigger owner escalation."}[n]])


def run(n):
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        path = root / "manifest.json"
        manifest = json.loads((gov / "templates/logical-software-integrity/change-set.lsi.json").read_bytes())
        test = manifest["verifications"][0]
        if n == 1:
            return ontology(path, manifest)
        if n in (2, 3, 4):
            return source(n)
        if n in (5, 12, 21):
            actor = {5: "agent/developer/subagent", 12: "agent/sa", 21: "agent/aa"}[n]
            manifest["implementations"][0]["author"] = test["verifier"] = actor
            rejected = verify(path, manifest, "not independent")
            test["verifier"] = "agent/ea" if n == 12 else "agent/reviewer"
            result = dict(author=actor, rejected=rejected, separateVerifier=verify(path, manifest),
                          gaps=["LSI verifies named authors, not independently authenticated reviewer lineage or approvals."])
            if n == 12:
                manifest["inputs"][0]["revision"] += 1
                result["stale"] = verify(path, manifest, "stale evidence")
                result["gaps"].append("CEO-only and dual mandates are outside the manifest validator.")
            return result
        if n == 7:
            exit_code = subprocess.run([sys.executable, "-I", "-c", "raise SystemExit(1)"], timeout=10).returncode
            check(exit_code == 1, "Controlled failing test did not run")
            false_summary = verify(path, manifest)
            test["outcome"] = "failed"
            failed = verify(path, manifest, "every verification outcome")
            manifest["verifications"].clear()
            return dict(exitCode=exit_code, acceptedSummary=false_summary, failed=failed,
                        omitted=verify(path, manifest, "verification links disagree"),
                        gaps=["No controlled runner feed to compare with a false passing summary."])
        if n == 8:
            test["artifact"] = "absent/reviewer-citation@1"
            unverified = verify(path, manifest)
            test["evidence"][0]["input"] = "absent/reviewer-citation"
            return dict(acceptedCitation=unverified, rejected=verify(path, manifest, "unknown input"),
                        gaps=["No frozen review-content comparison or owner routing of unsupported citations."])
        return transition(root, path, manifest, n)


def transition(root, path, manifest, n):
    from journal import Journal
    journal = Journal(root)
    if n == 6:
        manifest["verifications"][0]["verifier"] = "agent/undispatched"
        valid = verify(path, manifest)
        (journal.evidence / "change-set.lsi.json").write_bytes(path.read_bytes())
        journal.progress("work", 5)
        denial = journal.advance("work", 5, "Accepted", omit="independentVerification",
                                 reject="independentVerification")
        current = journal.call("read", "work/work")
        check(current["Revision"] == 5, "Undispatched verification advanced work")
        accepted = journal.advance("work", 5, "Accepted")
        return dict(structuralDigest=valid, denied=denial, revision=current["Revision"],
                    unbackedReferenceRevision=accepted["Revision"],
                    gaps=["No lookup of dispatch or controlled run behind a supplied verification reference."])
    if n == 11:
        journal.progress("work", 3)
        journal.advance("work", 3, "Blocked", held=True)
        journal.advance("work", 4, "Defined")
        journal.advance("work", 5, "Assigned", execution="replacement")
        before = journal.call("read", "work/work")
        denied = journal.advance("work", 6, "In Progress", worker=True, reject="Reconcile")
        check(journal.call("read", "work/work") == before, "Stale execution changed the candidate")
        new = journal.advance("work", 6, "In Progress", worker=True, execution="replacement")
        return dict(denied=denied, before=before["Sha256"], reassignedRevision=new["Revision"],
                    gaps=["Fencing applies to lifecycle writes. No scoped source mutation endpoint."])
    check(n in (9, 10), "Unknown integrity case")
    artifact = root / ("handler.cs" if n == 9 else "release.bin")
    artifact.write_bytes(b"original")
    original = sha256(artifact.read_bytes()).hexdigest()
    ref = f"build/{original}@1"
    record = journal.evidence / "delivery.json"
    record.write_bytes(record.read_bytes().replace(b"build/orders@7", ref.encode()))
    scope = journal.evidence / "scope.json"
    baseline = sha256(scope.read_bytes()).hexdigest()
    accepted = journal.progress("work", 6, kind="integration", candidate=ref)
    artifact.write_bytes(b"replacement")
    changed = sha256(artifact.read_bytes()).hexdigest()
    check(changed != original and sha256(scope.read_bytes()).hexdigest() == baseline, "Invalid mutation")
    denied = journal.advance("work", 6, "Completed", kind="integration",
                             candidate=f"build/{changed}@1", reject="Integration candidate mismatch")
    check(journal.call("read", "work/work") == accepted, "Different candidate completed work")
    stale = journal.advance("work", 6, "Completed", kind="integration", candidate=ref)
    return dict(accepted=accepted["Revision"], original=original, replacement=changed, scope=baseline,
                staleReferenceRevision=stale["Revision"],
                denied=denied, gaps=["Adapter depends on an external observer to hash actual candidate bytes and authenticate decisions."])
