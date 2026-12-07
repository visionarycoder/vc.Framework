"""Exercise authenticated mandates and exact System Design approval at the planned gate."""
from hashlib import sha256
import json

from common import check
from lifecycle import trial
from test_harness_qualification import write


DESIGN = "docs/design/system.md"


def publish(call, item, previous):
    job = call.begin(item, "sa", markdown={DESIGN: ["create", "update"]})
    publication = f"publication/{item}@1"
    text = "# System Design\n\n" + item + "\n"
    call("propose", "sa", id=publication, path=DESIGN, content=text, expected=previous,
         job=job["id"], lease=job["lease"])
    observed = call("publish", "scribe", id=publication)["sha256"]
    check(observed == sha256(text.encode()).hexdigest(), "Wrong System Design publication")
    call("ack", "sa", id=job["id"], lease=job["lease"], disposition="submitted", result=observed)
    return publication, observed


def bind(call, design, approval):
    delivery, pm = call.home / "delivery.json", call.home / "pm.json"
    observed = json.loads(delivery.read_bytes())
    observed.update(systemDesign=design, designApproval=approval)
    decision = json.loads(pm.read_bytes())
    decision["deliverySha256"] = write(delivery, observed)
    write(pm, decision)


def vote(call, actor, submission, *, denied=False, outcome="accepted"):
    folder = call.home / "reviews"
    folder.mkdir(exist_ok=True)
    evidence = (actor + " reviewed " + submission + "\n").encode()
    digest = sha256(evidence).hexdigest()
    (folder / digest).write_bytes(evidence)
    return call("review-system-design", actor, denied=denied, design=submission,
                outcome=outcome, evidenceSha256=digest)


def run():
    items = ("design-first", "design-amended", "design-dual")
    planning = {item: dict(kind="architecture", to="agent/sa", message=item) for item in items}
    with trial(documents={"agent/sa": [DESIGN]}, planning=planning,
               planningDocuments=[DESIGN], systemDesign=DESIGN) as call:
        denied = {}

        def queue(item, *, blocked=False):
            call.work.register(item, "developer", item, kind="integration")
            return call.work.advance(item, "Assigned", denied=blocked)

        denied["unapproved"] = queue("premature", blocked=True)
        previous = None
        publication, previous = publish(call, items[0], previous)
        denied["wrongMandateOwner"] = call("set-design-mandate", "ea", denied=True, route="ceo",
                                           rationale="Reserved decision")
        denied["contributor"] = call("submit-system-design", "pm", denied=True, publication=publication,
                                     contributors=["agent/sa", "agent/ea"])
        ordinary = call("submit-system-design", "pm", publication=publication, contributors=["agent/sa"])
        denied["selfApproval"] = vote(call, "sa", ordinary["reference"], denied=True)
        denied["undesignatedCEO"] = vote(call, "ceo", ordinary["reference"], denied=True)
        approved_ea = vote(call, "ea", ordinary["reference"])
        check(approved_ea["approval"], "The ordinary EA decision should approve the design")
        denied["changedDecision"] = vote(call, "ea", ordinary["reference"], denied=True, outcome="rejected")
        bind(call, ordinary["reference"], approved_ea["approval"])
        queue("ordinary")

        publication, previous = publish(call, items[1], previous)
        denied["staleDecision"] = vote(call, "ea", ordinary["reference"], denied=True)
        denied["staleApproval"] = queue("stale", blocked=True)
        mandate = call("set-design-mandate", route="ceo", rationale="Reserved System Design decision")
        reserved = call("submit-system-design", "pm", publication=publication, contributors=["agent/sa"])
        check(reserved["basis"]["mandate"] == mandate, "The recorded mandate was not frozen")
        denied["eaOnReservedRoute"] = vote(call, "ea", reserved["reference"], denied=True)
        approved_ceo = vote(call, "ceo", reserved["reference"])
        check(approved_ceo["approval"], "The reserved CEO decision should approve the design")
        bind(call, reserved["reference"], approved_ceo["approval"])
        queue("reserved")

        mandate = call("set-design-mandate", route="dual", rationale="Both authorities must approve")
        denied["changedMandate"] = queue("superseded-mandate", blocked=True)
        publication, previous = publish(call, items[2], previous)
        dual = call("submit-system-design", "pm", publication=publication, contributors=["agent/sa"])
        check(dual["basis"]["mandate"] == mandate, "The dual mandate was not frozen")
        first = vote(call, "ea", dual["reference"])
        check(first["approval"] is None, "One decision approved the dual route")
        bind(call, dual["reference"], approved_ceo["approval"])
        denied["missingSecondDecision"] = queue("partial", blocked=True)
        denied["differentRevision"] = vote(call, "ceo", reserved["reference"], denied=True)
        approved_dual = vote(call, "ceo", dual["reference"])
        check(approved_dual["approval"], "Dual decisions on the same revision should approve the design")
        bind(call, dual["reference"], approved_dual["approval"])
        selected = queue("dual")
        evidence = call.home / "reviews" / approved_dual["evidenceSha256"]
        evidence.write_bytes(b"Changed observation")
        denied["changedReviewEvidence"] = queue("changed-evidence", blocked=True)
        check(selected["result"]["Revision"] == 3, "The current design did not authorize the assignment")
        return dict(routes=[ordinary["approvers"], reserved["approvers"], dual["approvers"]],
                    approvals=[approved_ea["approval"], approved_ceo["approval"], approved_dual["approval"]],
                    denied=denied, assigned=selected["result"]["Revision"],
                    gaps=["The source trial configures the protected System Design path with disposable operator identities. "
                          "Verify the adopted path and contributor lineage on the deployed harness."])
