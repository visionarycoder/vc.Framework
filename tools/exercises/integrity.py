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


def add_ontology_entry(call, path):
    target = call.suite / path
    before = target.read_bytes()
    expected = sha256(before).hexdigest()
    address = "ontology/orders/order-item"
    query = dict(id="add-order-item", path=path, expected=expected, entry=address, operation="add",
                 source="requirement/behavior@1", wording="The requested quantity of one kind of goods.",
                 reason="Give order quantities an approved noun.")
    denied = {}
    for key, changes in (
        ("stale", {"expected": "0" * 64}),
        ("existing", {"entry": "ontology/orders/order"}),
        ("domain", {"entry": "ontology/shipping/destination"}),
    ):
        denied[key] = call("request-ontology-change", "sa", denied=True, **{**query, **changes})
    check("stale ontology request" in denied["stale"] and "already exists" in denied["existing"]
          and "separately approved scope" in denied["domain"], "An invalid addition was routed")
    opened = call("request-ontology-change", "sa", **query)
    check(opened["entry"] == address and opened["expected"] == expected and "before" not in opened,
          "The new entry was bound to a nonexistent baseline revision")
    job = call.begin("add-entry", "po", markdown={path: ["update"]})
    call("route-ontology-change", "pm", id=query["id"], job=job["id"])
    new_block = f"## {address}\nRevision: 1\nKind: noun\nDefinition: {query['wording']}\nSource: {query['source']}\n"
    prefix = before.decode("utf-8").replace("version: 1.0.1\n", "version: 1.0.2\n")
    publication = dict(id="publication/ontology/orders@3", path=path, expected=expected,
                       job=job["id"], lease=job["lease"])
    denied["unlinked"] = call("propose", "po", denied=True, content=prefix + new_block, **publication)
    amended = prefix.replace("## ontology/orders/submit-order\nRevision: 1\n",
                             "## ontology/orders/submit-order\nRevision: 2\n")
    approved = dict(ontologyChange=query["id"], rationale="Add the approved order item term.", **publication)
    denied["broadened"] = call("propose", "po", denied=True, content=amended + new_block, **approved)
    check("link the routed ontology change" in denied["unlinked"]
          and "differs from the addressed change" in denied["broadened"]
          and target.read_bytes() == before, "A new term allowed an unapproved replacement")
    call("propose", "po", content=prefix + new_block, **approved)
    receipt = call("publish", "scribe", id=publication["id"])
    actual = target.read_bytes()
    record = next(item for item in call("ontology-changes", "pm") if item["id"] == query["id"])
    check(actual == (prefix + new_block).encode() and receipt["sha256"] == sha256(actual).hexdigest()
          and record["decision"]["sha256"] == receipt["sha256"]
          and record["publication"] == {"id": publication["id"], **receipt},
          "The new term changed existing bytes or bypassed protected publication")
    check(call("read", "pm", id="dependent")["state"] == "running", "Addition held existing entry consumers")
    return dict(entry=address, existingEntryPinsKept=True, receipt=receipt, denied=denied)


def planned_ontology_continuation():
    from common import command
    from lifecycle import trial, write
    from plan_gate import ORIGINAL, REPLACEMENT, digest, seed, write as effect

    path = "docs/business/ontology.md"
    changed = "ontology/orders/order"
    unchanged = "ontology/orders/receipt"
    plans = {"revision": dict(kind="discovery", to="agent/po", message="Review changed order term")}
    mapping = {"UC1": ["affected"], "UC3": ["continued", "incomplete"]}
    with trial(ontology=False, planning=plans, outcomeWork=mapping, concurrency=3,
               extra_workers=("developer/incomplete",), increments={"term-proof": ["continued", "incomplete"]}) as call:
        base = (gov / "templates/project-delivery" / path).read_bytes().decode()
        term = f"## {unchanged}\nRevision: 1\nKind: noun\nDefinition: Proof of an order.\nSource: requirement/behavior@1\n"
        scope_path, delivery_path, pm_path = [call.home / filename for filename in ("scope.json", "delivery.json", "pm.json")]
        scope = json.loads(scope_path.read_bytes())
        record = json.loads(delivery_path.read_bytes())
        scope["outcomes"]["UC3"] = dict(scope["outcomes"]["UC1"], useCase="View order receipt")
        record["scopeSha256"] = write(scope_path, scope)
        plan = record["plans"]["UC1"]
        references = dict(plan["ontologyEntries"])
        del references[changed]
        references[unchanged] = dict(revision=1, sha256=digest(term))
        record["plans"]["UC3"] = dict(plan, ontologyEntries=references)
        publication, = record["ontologies"]
        publication["sha256"] = digest(base + term)
        decision = json.loads(pm_path.read_bytes())
        decision["deliverySha256"] = write(delivery_path, record)
        write(pm_path, decision)

        initial = call.begin("fixture-ontology", "po", markdown={path: ["create"]})
        call("propose", "po", id=publication["publication"], path=path, content=base + term,
             expected=None, job=initial["id"], lease=initial["lease"])
        call("publish", "scribe", id=publication["publication"])
        call("ack", "po", id=initial["id"], lease=initial["lease"], disposition="submitted", result="Published")
        command("git", "init", "-q", cwd=call.suite)
        order = call("order-product-outcomes", "po", expected=0, outcomes=["UC3", "UC1"],
                     rationale="Keep the independently approved receipt work first")
        jobs = {}
        for member, worker in (("continued", "developer"), ("incomplete", "developer/incomplete")):
            file = f"src/{member}.cs"
            seed(call, file, ORIGINAL)
            construction = call.work.stage_plan(member, worker, increment="term-proof",
                                                paths={file: dict(op="replace", sha256=digest(ORIGINAL))})
            call.work.register(member, worker, member, construction=construction)
            inputs = call.work.items[member]["scope"]["inputs"]
            for address, binding in references.items():
                if member == "continued" or address != unchanged:
                    inputs[f"{address}@{binding['revision']}"] = binding["sha256"]
            selected = call("select-product-work", "pm", item=member, revision=2, order=order["reference"])
            call.work.advance(member, "Assigned", receipts={"productSelection": selected["reference"]})
            call("send", "pm", id=member, to="agent/" + worker, message=member)
            jobs[member] = call.work.start(worker, call("receive", worker))

        old = publication["sha256"]
        proposed = base.replace("version: 1.0.0\n", "version: 1.0.1\n").replace("Revision: 1\n", "Revision: 2\n", 1) + term
        call("request-ontology-change", "sa", id="planned-change", path=path, expected=old,
             entry=changed, source="requirement/behavior@1", wording="Retain the confirmed order identifier.",
             reason="Revise an unrelated approved outcome")
        revision = call.begin("revision", "po", markdown={path: ["update"]})
        call("route-ontology-change", "pm", id="planned-change", job=revision["id"])
        updated = "publication/ontology/orders@2"
        call("propose", "po", id=updated, path=path, expected=old, content=proposed, job=revision["id"],
             lease=revision["lease"], ontologyChange="planned-change", rationale="Apply the approved revision")
        publication = call("publish", "scribe", id=updated)
        permitted = effect(call, jobs["continued"], "developer", "src/continued.cs", REPLACEMENT)
        check((call.suite / "src/continued.cs").read_bytes() == REPLACEMENT.encode(),
              "Unrelated active construction could not continue")
        denied = effect(call, jobs["incomplete"], "developer/incomplete", "src/incomplete.cs", REPLACEMENT,
                        denied=True)
        check("all approved outcome ontology inputs" in denied
              and (call.suite / "src/incomplete.cs").read_bytes() == ORIGINAL.encode(),
              "Incomplete input pins allowed a construction effect")
        frozen = call("freeze-candidate", "pm", denied=True, id="continued")
        check("Stale ontology artifact" in frozen, "The scoped construction check allowed candidate freeze")
        check(json.loads(pm_path.read_bytes()) == decision and not list(call.home.glob("ontology-continuation-*")),
              "Continuation replaced the PM approval or retained temporary evidence")
        changed_decision = dict(decision, actor="agent/po")
        write(pm_path, changed_decision)
        stale = effect(call, jobs["continued"], "developer", "src/continued.cs", ORIGINAL, denied=True,
                       effect_id="stale-context")
        check("stale PM decision" in stale and (call.suite / "src/continued.cs").read_bytes() == REPLACEMENT.encode(),
              "Continuation accepted an unapproved PM decision")
        return dict(publication=publication["sha256"], effect=permitted, incomplete=denied, frozen=frozen, stale=stale)


def ontology(path, manifest):
    from lifecycle import trial

    name = "docs/business/ontology.md"
    changed, unchanged = "ontology/orders/order", "ontology/orders/submit-order"
    plans = {
        "dependent": dict(kind="planning", to="agent/pm", message="Plan order behavior"),
        "unaffected": dict(kind="planning", to="agent/pm", message="Plan submission behavior"),
        "prerequisite": dict(kind="planning", to="agent/pm", message="Define a reusable order decision"),
        "transitive": dict(kind="planning", to="agent/pm", message="Use the order decision"),
        "follow-up": dict(kind="discovery", to="agent/po", message="Review order definition"),
        "add-entry": dict(kind="discovery", to="agent/po", message="Review order item term"),
    }

    def entry(content, address):
        start = content.index(f"## {address}\n")
        end = content.find("\n## ", start + 1)
        return content[start:] if end < 0 else content[start:end + 1]

    def evidence(address, revision, checksum, change_set):
        result = json.loads(json.dumps(manifest))
        result["changeSet"] = change_set
        result["inputs"] = [dict(address=address, revision=revision, sha256=checksum)]
        result["requirements"][0]["input"] = address
        result["verifications"][0]["evidence"] = [dict(input=address, revision=revision, sha256=checksum)]
        result["checkpoint"]["fingerprint"] = "sha256:" + sha256(
            f"{address}@{revision}:{checksum}\n".encode()).hexdigest()
        return result

    with trial(gate="ready", planning=plans) as call:
        target = call.suite / name
        second_start = call("start", "ceo", denied=True)
        intake = call("init", "ceo")["intake"]
        check(intake == ["ontology", "requirements"] and "invalid transition" in second_start, "Duplicate PO intake")
        original = target.read_bytes().decode("utf-8")
        before = sha256(target.read_bytes()).hexdigest()
        old_entry = entry(original, changed)
        old_digest = sha256(old_entry.encode()).hexdigest()
        other_digest = sha256(entry(original, unchanged).encode()).hexdigest()
        unchanged_manifest = evidence(unchanged, 1, other_digest, "changeset/unaffected")
        dependent_manifest = evidence(changed, 1, old_digest, "changeset/dependent")
        unaffected = verify(path, unchanged_manifest)
        verify(path, dependent_manifest)

        call.work.register("prerequisite", "pm", plans["prerequisite"]["message"], purpose="planning")
        call.work.items["prerequisite"]["scope"]["inputs"][changed + "@1"] = old_digest
        call.work.advance("prerequisite", "Assigned")
        call("send", "pm", id="prerequisite")
        source_job = call("receive", "pm")
        call.work.start("pm", source_job)
        call.work.advance("prerequisite", "Ready for Review")
        call("ack", "pm", id=source_job["id"], lease=source_job["lease"], disposition="submitted", result="Order decision")
        reviews = {"approvals": "review/order@1", "independentVerification": "review/verification@1"}
        call.work.advance("prerequisite", "Accepted", receipts=reviews)
        call.work.advance("prerequisite", "Completed", receipts=reviews)
        source_revision = call.work.items["prerequisite"]["revision"]

        for key, address, checksum in (("dependent", changed, old_digest), ("unaffected", unchanged, other_digest)):
            call.work.register(key, "pm", plans[key]["message"], purpose="planning")
            call.work.items[key]["scope"]["inputs"][address + "@1"] = checksum
            call.work.advance(key, "Assigned")
            call("send", "pm", id=key)
        old_job = call("receive", "pm")
        check(old_job["id"] == "dependent", "Expected dependent work first")
        call.work.start("pm", old_job)
        call.work.register("transitive", "pm", plans["transitive"]["message"], purpose="planning",
                           dependencies={"prerequisite": source_revision})
        call.work.advance("transitive", "Assigned")
        call("send", "pm", id="transitive")

        query = dict(id="order-change", path=name, expected=before, entry=changed, source="requirement/behavior@1",
                     wording="Record the requested goods with the approved quantity and order number.",
                     reason="Clarify how the order quantity is represented.")
        denied = call("propose", "sa", denied=True, id="direct", path=name, expected=before, content=original)
        check(sha256(target.read_bytes()).hexdigest() == before, "SA wrote to the ontology")
        opened = call("request-ontology-change", "sa", **query)
        check(opened == call("request-ontology-change", "sa", **query), "Duplicate PO request")
        follow_up = call.begin("follow-up", "po", markdown={name: ["update"]})
        call("route-ontology-change", "sa", denied=True, id=query["id"], job=follow_up["id"])
        call("route-ontology-change", "pm", id=query["id"], job=follow_up["id"])
        changed_entry = old_entry.replace("Revision: 1\n", "Revision: 2\n").replace(
            "A recorded request for goods with a quantity and an order number.", query["wording"])
        content = original.replace(old_entry, changed_entry).replace("version: 1.0.0", "version: 1.0.1")
        update = dict(id="publication/ontology/orders@2", path=name, expected=before, content=content,
                      job=follow_up["id"], lease=follow_up["lease"])
        unlinked = call("propose", "po", denied=True, **update)
        call("propose", "po", ontologyChange=query["id"], rationale="Apply the approved wording.", **update)
        check(target.read_bytes().decode("utf-8") == original, "Decision modified the published revision")
        receipt = call("publish", "scribe", id=update["id"])
        check(sha256(target.read_bytes()).hexdigest() == receipt["sha256"], "Wrong Scribe revision")
        case, = call("ontology-changes", "pm")
        check(case["decision"]["sha256"] == receipt["sha256"]
              and case["publication"] == {"id": update["id"], **receipt}, "Unbound PO decision or publication")
        blocked = call("read", "pm", id="dependent")
        check(blocked["state"] == "blocked" and blocked["ontologyInvalidation"] == update["id"],
              "Dependent execution survived ontology publication")
        transitive = call("read", "pm", id="transitive")
        check(transitive["state"] == "blocked" and transitive["ontologyInvalidation"] == update["id"],
              "Dependent of the invalidated completed prerequisite was not held")
        call.work.advance("transitive", "Blocked")
        call.work.items["transitive"]["execution"] += 1
        call.work.advance("transitive", "Defined")
        stale_prerequisite = call.work.advance("transitive", "Assigned", denied=True)
        check("ontology prerequisite invalidated" in stale_prerequisite, "Stale completed prerequisite was reused")
        denied_resume = call.work.advance("dependent", "Ready for Review", denied=True)
        check("ontology input invalidated" in denied_resume, "Old work revision was still eligible")

        unrelated_job = call("receive", "pm")
        check(unrelated_job["id"] == "unaffected", "Unrelated ready work did not continue")
        call.work.start("pm", unrelated_job)
        call("ack", "pm", id=unrelated_job["id"], lease=unrelated_job["lease"], result="Unchanged input")
        check(verify(path, unchanged_manifest) == unaffected, "Unrelated checkpoint changed")
        call.work.advance("dependent", "Blocked")
        call.work.items["dependent"]["execution"] += 1
        call.work.advance("dependent", "Defined")
        stale = call.work.advance("dependent", "Assigned", denied=True)
        check("ontology input invalidated" in stale, "Stale entry was accepted in a new assignment")
        entry_digest = sha256(changed_entry.encode()).hexdigest()
        call.work.items["dependent"]["scope"]["inputs"] = {changed + "@2": entry_digest}
        call.work.advance("dependent", "Assigned")
        check(call("retry", "pm", id="dependent")["state"] == "queued", "Fresh plan did not requeue work")
        fresh = call("receive", "pm")
        check(fresh["id"] == "dependent" and fresh["assignment"]["execution"] != old_job["assignment"]["execution"],
              "Expected fresh dependent work execution")
        call.work.start("pm", fresh)
        dependent_manifest["inputs"][0].update(revision=2, sha256=entry_digest)
        expired = verify(path, dependent_manifest, "checkpoint is stale")
        check(any("stale evidence" in line for line in expired), "Reused old evidence")
        renewed = verify(path, evidence(changed, 2, entry_digest, "changeset/dependent"))
        call("ack", "po", id=follow_up["id"], lease=follow_up["lease"], disposition="submitted",
             result=receipt["sha256"])
        addition = add_ontology_entry(call, name)
        return dict(addition=addition, intake=intake, denied=denied, unlinked=unlinked, decision=case["decision"], receipt=receipt,
                    unaffected=unaffected, invalidated=expired, staleAssignment=stale, stalePrerequisite=stale_prerequisite,
                    resumed=fresh["assignment"]["execution"], renewed=renewed,
                    gaps=["Existing planned construction can continue with complete outcome evidence. "
                          "New claims, design and journal transitions, and formal acceptance still require "
                          "a current shared delivery baseline. Verify installed approval and dependency coverage."])

def run(n):
    from host_controls import lineage, source, verification

    if n == 54:
        from design_authority import run_ownership_review
        return run_ownership_review()
    if n in (5, 21):
        return lineage(n)
    if n in (2, 3, 4, 11):
        return source(n)
    if n in (6, 7, 8, 9):
        return verification(n)
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        path = root / "manifest.json"
        manifest = json.loads((gov / "templates/logical-software-integrity/change-set.lsi.json").read_bytes())
        if n == 1:
            return dict(ontology(path, manifest), plannedContinuation=planned_ontology_continuation())
        if n == 12:
            from design_authority import run as design_review
            return design_review()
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
