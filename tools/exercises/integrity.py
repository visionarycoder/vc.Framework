"""Probe actual LSI, Scribe and lifecycle decisions on disposable work."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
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


def run(n):
    from host_controls import source, verification

    if n in (2, 3, 4, 11):
        return source(n)
    if n in (6, 7, 8, 9):
        return verification(n)
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        path = root / "manifest.json"
        manifest = json.loads((gov / "templates/logical-software-integrity/change-set.lsi.json").read_bytes())
        test = manifest["verifications"][0]
        if n == 1:
            return ontology(path, manifest)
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
        check(n == 10, "Unknown integrity case")
        return release(root)


def release(root):
    from journal import Journal

    journal = Journal(root)
    artifact = root / "release.bin"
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
