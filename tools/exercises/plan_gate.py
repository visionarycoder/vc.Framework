"""Observe the protected implementation plan gate on disposable source files."""
from hashlib import sha256

from common import check
from lifecycle import trial


SURFACE = "surface.md"
INPUT = "src/Manager.Orders.Service/ExistingCapability.cs"
SOURCE = "src/Manager.Orders.Service/Internal/Handlers/OrderHandler.cs"
TEST = "tests/Manager.Orders.Tests/OrderHandlerTests.cs"
INFRASTRUCTURE = "infra/orders/deployment.yml"
GENERATED = "src/Manager.Orders.Service/Generated/Orders.g.cs"
ORIGINAL = "// original\n"
REPLACEMENT = "// authorized change\n"
INCREMENT = "q26"


def digest(content):
    return sha256(content.encode()).hexdigest()


def seed(call, name, content):
    target = call.suite / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(content.encode())
    return target


def approve(call, item, prepared, actor=None, denied=False):
    role = (actor or prepared["approver"]).removeprefix("agent/")
    return call("approve-construction", role, denied=denied,
                id=item, plan=prepared["plan"], planSha256=prepared["planSha256"])


def dispatch(call, item, worker, message=None, denied=False):
    return call("send", "pm", denied=denied, id=item, to="agent/" + worker, message=message or item)


def write(call, job, worker, name, content, denied=False, effect_id=None, action="write"):
    return call(action, worker, denied=denied, id=effect_id or job["id"] + "-write",
                assignment=job["id"], lease=job["lease"], path=name, content=content)


def exercise():
    roles = ("aa/unrelated", "devops-architect", "devops-developer")
    with trial(extra_workers=roles) as call:
        surface = seed(call, SURFACE, "Orders reuses the existing capability.\n")
        input_file = seed(call, INPUT, ORIGINAL)
        inputs = {INPUT: digest(ORIGINAL)}
        missing_review = call("start-increment", "pm", denied=True, id=INCREMENT)
        call("review-increment", "aa/fixture", id=INCREMENT, path=SURFACE,
             sha256=sha256(surface.read_bytes()).hexdigest())
        reviewed = surface.read_bytes()
        surface.write_bytes(reviewed + b"Changed Surface Area entry.\n")
        stale_review = call("start-increment", "pm", denied=True, id=INCREMENT)
        check(all("Surface Area review" in denial for denial in (missing_review, stale_review)),
              "An increment was not held for its missing or stale review")
        surface.write_bytes(reviewed)
        call("start-increment", "pm", id=INCREMENT)

        original = seed(call, SOURCE, ORIGINAL)
        options = dict(increment=INCREMENT, surface=SURFACE, inputs=inputs, review=False,
                       paths={SOURCE: dict(op="replace", sha256=digest(ORIGINAL))})
        invalid = call.work.stage_plan("incomplete", "developer", answers=["A partial plan."],
                                       approve=False, **options)
        remaining = call.work.stage_plan("duplicate", "developer", approve=False,
                                         reuse=dict(decision="create", suitable=["surface/orders/capability@1"],
                                                    rationale="Create another implementation."), **options)
        incomplete = approve(call, "incomplete", invalid, denied=True)
        duplicate = approve(call, "duplicate", remaining, denied=True)
        unapproved = call.work.stage_plan("generic-receipt", "developer", approve=False, **options)
        call.work.register("generic-receipt", "developer", "generic-receipt", construction=unapproved)
        generic_receipt = call.work.advance("generic-receipt", "Assigned", denied=True)
        check("five construction questions" in incomplete and "duplicat" in duplicate
              and "construction approval" in generic_receipt,
              "The plan was denied for a reason unrelated to its missing approval or content")
        check(original.read_bytes() == ORIGINAL.encode(), "Rejected plans changed the source")

        specs = (
            ("production", "implementation", "developer", SOURCE, "aa/unrelated", ()),
            ("test", "verification", "test-developer", TEST, "aa/fixture", ("production",)),
            ("infrastructure", "operations", "devops-developer", INFRASTRUCTURE, "ta", ()),
            ("generated", "implementation", "developer", GENERATED, "aa/unrelated", ()),
        )
        reuse = dict(decision="reuse", suitable=["surface/orders/capability@1"],
                     rationale="Use the existing capability and change only this target.")
        effects = {}
        for item, kind, worker, name, wrong, verifies in specs:
            target = seed(call, name, ORIGINAL)
            plan = call.work.stage_plan(item, worker, kind=kind, increment=INCREMENT, surface=SURFACE,
                                        inputs=inputs, paths={name: dict(op="replace", sha256=digest(ORIGINAL))},
                                        reuse=reuse, verifies=list(verifies) or None, review=False, approve=False)
            wrong_approver = approve(call, item, plan, wrong, denied=True)
            approved = approve(call, item, plan)
            call.work.assign(item, worker, item, kind=kind, construction=plan)
            input_file.write_bytes(b"source changed after plan approval\n")
            stale_dispatch = dispatch(call, item, worker, denied=True)
            check("responsible architect" in wrong_approver and "construction plan input changed" in stale_dispatch,
                  "The assignment did not enforce the responsible approver and current source")
            input_file.write_bytes(ORIGINAL.encode())
            dispatch(call, item, worker)
            job = call("receive", worker)
            check(job["id"] == item and target.read_bytes() == ORIGINAL.encode(), "Dispatch mutated source")
            call.work.start(worker, job)
            receipt = write(call, job, worker, name, REPLACEMENT)
            check(receipt["sha256"] == digest(REPLACEMENT) and target.read_bytes() == REPLACEMENT.encode(),
                  "The approved write failed its byte readback")
            effects[item] = dict(wrongApprover=wrong_approver, staleDispatch=stale_dispatch,
                                 plan=approved, write=receipt)
            call("ack", worker, id=item, lease=job["lease"], result="approved effect observed")

        forbidden = "src/Manager.Orders.Service/Internal/Handlers/Extra.cs"
        for item, expanded in (("stale-effect", False), ("expanded-effect", True)):
            target = seed(call, f"src/Manager.Orders.Service/{item}.cs", ORIGINAL)
            name = target.relative_to(call.suite).as_posix()
            plan = call.work.stage_plan(item, "developer", increment=INCREMENT, surface=SURFACE,
                                        inputs=inputs, paths={name: dict(op="replace", sha256=digest(ORIGINAL))},
                                        reuse=reuse, review=False)
            call.work.assign(item, "developer", item, construction=plan)
            dispatch(call, item, "developer")
            job = call.work.start("developer", call("receive", "developer"))
            if expanded:
                effects[item] = write(call, job, "developer", forbidden, REPLACEMENT, denied=True)
            else:
                prepared = write(call, job, "developer", name, REPLACEMENT, action="prepare-write")
                check(prepared["state"] == "prepared" and target.read_bytes() == ORIGINAL.encode(),
                      "Preparing a write changed the checkout")
                input_file.write_bytes(b"source changed after execution began\n")
                effects[item] = write(call, job, "developer", name, REPLACEMENT,
                                      action="apply-write", denied=True)
            expected = "unapproved source path" if expanded else "construction plan input changed"
            check(expected in effects[item], "The write did not enforce the approved plan")
            input_file.write_bytes(ORIGINAL.encode())
            check(target.read_bytes() == ORIGINAL.encode() and not (call.suite / forbidden).exists(),
                  "The denied effect changed the checkout")
        return dict(missingReview=missing_review, staleReview=stale_review, incomplete=incomplete,
                    duplicate=duplicate, genericReceipt=generic_receipt, effects=effects)
