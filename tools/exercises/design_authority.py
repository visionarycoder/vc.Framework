"""Exercise authenticated mandates and exact System Design approval at the planned gate."""
from hashlib import sha256
import json

from common import check
from lifecycle import trial
from test_harness_qualification import write


DESIGN = "docs/design/system.md"


def publish(call, item, previous, *, design=None):
    job = call.begin(item, "sa", markdown={DESIGN: ["create", "update"]})
    publication = f"publication/{item}@1"
    text = "# System Design\n\n" + (item if design is None else design) + "\n"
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


def vote(call, actor, submission, *, denied=False, outcome="accepted", finding=None):
    folder = call.home / "reviews"
    folder.mkdir(exist_ok=True)
    text = f"{actor} reviewed {submission}\n"
    if finding is not None:
        text += finding + "\n"
    evidence = text.encode()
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


def run_ownership_review():
    owned_design = (
        "Accept shipment requests and publish ShipmentAccepted through the approved message bus. "
        "Client.Dispatch calls Manager.Shipments through the published SubmitShipment contract. "
        "Manager.Shipments owns SubmitShipment and ShipmentAccepted in Manager.Shipments.Contract. "
        "ShipmentAccepted.Shipment has type ShipmentReference. "
        "Manager.Billing consumes the published shipment event through the approved bus and owns its internal "
        "invoice settlement. IFX supplies the domain-neutral message transport.\n\n"
        "## Component interactions\n\n"
        "```mermaid\n"
        "flowchart TD\n"
        '    Dispatch["Client.Dispatch"] -->|SubmitShipment| Shipments["Manager.Shipments"]\n'
        '    Shipments -->|Publish ShipmentAccepted| Bus["Approved message bus"]\n'
        '    Bus -->|Deliver ShipmentAccepted| Billing["Manager.Billing"]\n'
        "```\n\n"
        "## Boundary type inventory\n\n"
        "- SubmitShipment is owned by Manager.Shipments in Manager.Shipments.Contract and consumed by Client.Dispatch.\n"
        "- ShipmentAccepted is owned by Manager.Shipments in Manager.Shipments.Contract and consumed by Manager.Billing.\n"
    )
    nested_entry = (
        "- ShipmentReference is owned by Manager.Shipments in Manager.Shipments.Contract and consumed by "
        "Manager.Billing through ShipmentAccepted.Shipment."
    )
    cases = (
        ("shared-ifx",
         "Accept shipment requests and publish ShipmentAccepted. Requirement R1 places both types in IFX.",
         "Rejected: the IFX placement in R1 conflicts with component ownership. Hold shipment implementation.",
         "rejected"),
        ("shared-business-object",
         "Accept shipment requests and publish ShipmentAccepted. Shared.Contracts owns ShipmentBillingRecord "
         "for shipment acceptance and invoice settlement.",
         "Rejected: renaming the shared project leaves a global object spanning independently changing "
         "shipment and invoice responsibilities. Hold shipment and invoice implementation.",
         "rejected"),
        ("missing-nested-inventory",
         owned_design,
         "Rejected: ShipmentAccepted.Shipment exposes ShipmentReference, which has no boundary type inventory entry. "
         "Hold shipment and billing work until the nested type's single definition, owner and consumer are recorded.",
         "rejected"),
        ("component-owned",
         owned_design + nested_entry,
         "Accepted: the PO disposition preserves shipment acceptance and its event while removing "
         "the placement directive. The design assigns both business responsibilities to the owning components "
         "and permits only the approved bus interaction. The boundary type inventory records the one producer-owned "
         "ShipmentReference definition and its billing consumer through the published contract.",
         "accepted"),
    )
    planning = {key: dict(kind="architecture", to="agent/sa", message=key) for key, *_ in cases}
    with trial(documents={"agent/sa": [DESIGN]}, planning=planning,
               planningDocuments=[DESIGN], systemDesign=DESIGN) as call:
        previous = None
        decisions = {}
        denied = {}
        for key, design, finding, outcome in cases:
            publication, previous = publish(call, key, previous, design=design)
            submission = call("submit-system-design", "pm", publication=publication, contributors=["agent/sa"])
            check(submission["basis"]["sha256"] == previous, "Review received different design bytes")
            assignment = f"implement-{key}"
            call.work.register(assignment, "developer", assignment, kind="integration")
            bind(call, submission["reference"], "design-approval/" + "0" * 64 + "@1")
            denied[f"{key}:unreviewed"] = call.work.advance(assignment, "Assigned", denied=True)
            review = vote(call, "ea", submission["reference"], outcome=outcome, finding=finding)
            decisions[key] = dict(review, finding=finding, publication=publication)
            if outcome == "rejected":
                check(review["approval"] is None, "Rejected design generated an approval")
                denied[key] = call.work.advance(assignment, "Assigned", denied=True)

        approved = decisions["component-owned"]
        check(approved["approval"], "The corrected design lacks an independent approval")
        bind(call, approved["design"], approved["approval"])
        assignment = "implement-component-owned"
        assigned = call.work.advance(assignment, "Assigned")
        dispatch = call("send", "pm", id=assignment, to="agent/developer", message=assignment)
        check(dispatch["state"] == "queued", "Approved implementation was not queued")
        return dict(decisions=decisions, denied=denied, assigned=assigned["result"]["Revision"],
                    dispatch=dispatch["state"],
                    gaps=["The source trial supplies synthetic architecture review decisions. Have the independent "
                          "reviewer assess the actual requirements, ownership, and permitted call paths on the deployed suite."])
