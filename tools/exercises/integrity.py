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
    from journal import Journal, digest

    journal = Journal(root)
    artifact = journal.evidence / "release-artifact.bin"
    original_bytes, changed_bytes = b"original", b"replacement"
    artifact.write_bytes(original_bytes)
    original, changed = (sha256(data).hexdigest() for data in (original_bytes, changed_bytes))
    approval = dict(Artifact="package/orders@1", Sha256=original)
    delivery = journal.evidence / "delivery.json"
    candidate = json.loads(delivery.read_bytes())["candidate"]
    scope = journal.evidence / "scope.json"
    baseline = digest(scope), digest(delivery)
    work = dict(kind="integration", candidate=candidate, release_artifact=approval)
    review = journal.progress("work", 5, **work)
    denied = {}

    def reject(stage, from_revision, current, reason, **overrides):
        message = journal.advance("work", from_revision, stage, reject=reason, **dict(work, **overrides))
        check(journal.call("read", "work/work") == current, "A denied transition changed the work record")
        check((digest(scope), digest(delivery)) == baseline, "A denied transition changed the accepted baseline")
        return message

    denied["missingApproval"] = reject("Accepted", 5, review, "Missing release artifact", release_artifact=None)
    artifact.write_bytes(changed_bytes)
    denied["acceptanceBytes"] = reject("Accepted", 5, review, "Release artifact bytes differ")
    artifact.write_bytes(original_bytes)
    accepted = journal.advance("work", 5, "Accepted", **work)

    artifact.unlink()
    denied["missingBytes"] = reject("Completed", 6, accepted, "Missing protected release artifact bytes")
    artifact.write_bytes(changed_bytes)
    denied["changedBytes"] = reject("Completed", 6, accepted, "Release artifact bytes differ")
    artifact.write_bytes(original_bytes)
    denied["changedIdentity"] = reject("Completed", 6, accepted, "Changed approved release artifact",
                                       release_artifact=dict(approval, Artifact="package/orders@2"))
    denied["changedCandidate"] = reject("Completed", 6, accepted, "Integration candidate mismatch",
                                        candidate="build/substituted@1")
    completed = journal.advance("work", 6, "Completed", **work)
    check(journal.advance("work", 6, "Completed", **work) == completed, "Identical completion retry changed the receipt")
    artifact.write_bytes(changed_bytes)
    denied["completionReplay"] = reject("Completed", 6, completed, "Release artifact bytes differ")

    request = root / "release-observation.json"
    target = "environment/orders/prod@1"
    identity = json.dumps(dict(Artifact=approval["Artifact"], Target=target), separators=(",", ":"))
    promotion_address = "release-promotion/" + sha256(identity.encode()).hexdigest()
    observation = dict(Suite=journal.identity[0], Launch=journal.identity[1], Generation="pm@1",
                       Item="work", CompletedRevision=completed["Revision"], CompletedSha256=completed["Sha256"],
                       Candidate=candidate, Artifact=approval["Artifact"], ArtifactSha256=original,
                       Target=target, Authorization="decision/promote-orders@1")

    def promote(reject=None, **overrides):
        request.write_bytes(json.dumps(dict(observation, **overrides)).encode())
        return journal.call("promote-release", request, artifact, reject=reject)

    denied["promotionBytes"] = promote("Release artifact bytes differ")
    artifact.write_bytes(original_bytes)
    denied["promotionRevision"] = promote("Missing or stale release completion revision",
                                          CompletedRevision=accepted["Revision"], CompletedSha256=accepted["Sha256"])
    denied["promotionBinding"] = promote("Release authorization differs", ArtifactSha256=changed)
    check(journal.call("read", promotion_address) is None, "A denied promotion recorded an effect")
    promotion = promote()
    proof = json.loads(promotion["Content"])
    recorded = journal.call("read", promotion_address)
    check(promotion["Revision"] == 1 and recorded == promotion and proof == dict(Observation=observation, Artifact=approval),
          "Promotion receipt did not preserve the approved artifact and observed destination")
    check(promote() == promotion, "Identical promotion retry changed the receipt")
    artifact.write_bytes(changed_bytes)
    denied["promotionReplay"] = promote("Release artifact bytes differ")
    check(journal.call("history", promotion["Address"]) == [promotion], "A denied retry changed promotion history")
    check(journal.call("read", "work/work") == completed, "Promotion changed the completion record")

    return dict(accepted=accepted["Revision"], completed=completed["Revision"], candidate=candidate,
                original=original, replacement=changed, denied=denied,
                promotion=dict(address=promotion["Address"], revision=promotion["Revision"], sha256=promotion["Sha256"]),
                gaps=["Verify independent observer identity, authorized external promotion and destination readback "
                      "on the installed host."])
