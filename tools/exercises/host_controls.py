"""Exercise protected effects and review against the real disposable host and journal."""
from contextlib import contextmanager
from hashlib import sha256
import json
from shutil import copyfile, copytree
import sys

from common import ag, check, command, gov
from lifecycle import finish, send, trial, write

SOURCE = "src/Client.Orders.Web/Orders.ts"
TEST = "tests/Client.Orders.Web/Orders.spec.ts"
SURFACE = "docs/plan/surface.md"
ORIGINAL = "export const Orders = 1;\n"
CHANGE = "export const Orders = 2;\n"


def digest(data):
    return sha256(data.encode()).hexdigest()


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


@contextmanager
def construction():
    plan = dict(kind="source", owner="agent/aa", worker="agent/developer",
                inputs={SURFACE: digest("Orders surface")}, surface=SURFACE,
                answers=["Inspected Orders.ts", "Reuse existing Orders", "Update the value",
                         "Keep the existing export", "Remove no files"],
                paths={SOURCE: dict(op="replace", sha256=digest(ORIGINAL))})
    test = dict(plan, kind="test", owner="agent/ta", worker="agent/test-developer", verifies=["orders"],
                paths={TEST: dict(op="create", sha256=None)})
    alias = dict(test, worker="agent/alias")
    with trial(start=False, construction={"orders": plan, "tests": test, "alias": alias}, increments={"increment": ["orders"]},
               principals={"agent/developer": "developer", "agent/alias": "developer"}) as call:
        for name, content in ((SOURCE, ORIGINAL), (SURFACE, "Orders surface")):
            path = call.suite / name
            path.parent.mkdir(parents=True)
            path.write_bytes(content.encode())
        (call.suite / TEST).parent.mkdir(parents=True)
        command("git", "init", "-q", cwd=call.suite)
        evidence = call.home / "evidence"
        evidence.mkdir()
        for name in ("scope.json", "delivery.json"):
            copyfile(call.home / name, evidence / name)
        copyfile(gov / "templates/logical-software-integrity/change-set.lsi.json", evidence / "change-set.lsi.json")
        call("delivery", "scribe", command="init")
        write(call.home / "handoff.json", dict(suiteId="orders", launch="decision/launch@1", expectedGeneration=0))
        call("delivery", "scribe", command="activate")
        call("start")
        call("approve-plan", "aa", id="orders", planSha256=digest(encoded(plan)))
        call.approve_test = lambda key, denied=False: call(
            "approve-plan", "ta", denied=denied, id=key,
            planSha256=digest(encoded(test if key == "tests" else alias)))
        send(call, "orders")
        job = call("receive", "developer")
        yield call, job


def edit(call, job, **overrides):
    request = dict(id="source-edit", assignment=job["id"], lease=job["lease"], path=SOURCE, content=CHANGE)
    return call("write", "developer", **{**request, **overrides})


def source(n):
    with construction() as (call, job):
        path = call.suite / SOURCE
        request = {}
        if n == 4:
            reason = edit(call, job, path="src/Other/Other.ts", denied=True)
            notes = call("notices", "aa")
            check(reason == "unapproved source path" and notes == call("notices", "pm") == call("notices", "auditor")
                  and notes[0]["path"] == "src/Other/Other.ts" and path.read_bytes() == ORIGINAL.encode()
                  and call("read", "pm", id=job["id"])["state"] == "blocked", "Denied write mutated source or lost notice")
            return dict(denied=reason, notice=notes[0],
                        gaps=["Direct OS write mediation still requires the deployed service account."])
        if n == 11:
            prepared = call("prepare-write", "developer", id="source-edit",
                            assignment=job["id"], lease=job["lease"], path=SOURCE, content=CHANGE)
            check(prepared["state"] == "prepared" and path.read_bytes() == ORIGINAL.encode(),
                  "Preparation changed source")
            call("pause")
            call("resume")
            stale = edit(call, job, denied=True)
            check(path.read_bytes() == ORIGINAL.encode(), "A superseded lease changed source")
            call("retry", "pm", id="orders", reconciliation="old effects checked")
            job = call("receive", "developer")
            request["id"] = "source-edit-retry"
        receipt = edit(call, job, **request)
        check(receipt == edit(call, job, **request) and receipt["sha256"] == digest(CHANGE)
              and path.read_bytes() == CHANGE.encode(), "An identical retry changed the result")
        result = dict(receipt=receipt)
        finish(call, job)
        if n == 3:
            result["aliasDenied"] = call.approve_test("alias", denied=True)
            check("contributor" in result["aliasDenied"], "A contributor changed identity to write tests")
            call.approve_test("tests")
            send(call, "tests", "test-developer")
            test = call("receive", "test-developer")
            result["test"] = call("write", "test-developer", id="write-test", assignment=test["id"],
                                  lease=test["lease"], path=TEST, content="export const expected = 2;\n")
            finish(call, test, "test-developer")
        if n == 11:
            result["stale"] = stale
        result["gaps"] = ["Generated files and direct OS writes require the deployed protected checkout."]
        return result


def journal(call, job, stage, expected, candidate="build@1", verification=None, denied=False):
    change = dict(Item=job["id"], Kind="implementation", Target=stage, Expected=expected,
                  RequestId=f"{job['id']}-{expected}", Actor=job["to"] if stage in ("In Progress", "Ready for Review") else "agent/pm",
                  Execution=job["execution"], Generation=f"pm@{job.get('generation', 1)}", Dependencies={})
    keys = ("observation request scope criteria owners assignment reviewerList dependencies plan authority diff lineage "
            "approvals independentVerification reconciliation resolution revocation reason invalidation planned lsi")
    receipts = {key: key + "@1" for key in keys.split()}
    receipts.update(candidate=candidate, generation=change["Generation"], **(verification or {}))
    if stage in ("Accepted", "Completed") and verification:
        evidence = call.home / "evidence/change-set.lsi.json"
        manifest = json.loads(evidence.read_bytes())
        manifest["implementations"][0]["artifact"] = candidate
        manifest["verifications"][0]["artifact"] = verification["independentVerification"]
        receipts["lsi"] = "lsi/" + write(evidence, manifest) + "@1"
    write(call.home / "control.json", dict(Suite="orders", Launch="decision/launch@1",
          Generation=change["Generation"], Manager="agent/pm", Item=job["id"], Kind="implementation",
          Worker="agent/developer", Execution=job["execution"],
          RequestHash=write(call.home / "request.json", change), Held=False, Receipts=receipts,
          Digests={p.name: sha256(p.read_bytes()).hexdigest() for p in (call.home / "evidence").iterdir()}))
    result = call("delivery", "scribe", command="advance", denied=denied)
    return result if denied else result["result"]


def verified(call, item, *, failed=False):
    test = dict(id="verify", candidate=item["reference"], worker="agent/test-developer",
                command=[sys.executable, "-I", "-c", "raise SystemExit(1)" if failed else
                         f"assert 'Orders = 2' in open({SOURCE!r}, encoding='utf-8').read()"])
    call("approve-verification-plan", "ta", **test)
    send(call, "verify", "test-developer", verification=item["reference"])
    check(call("verification-task", "observer", id="verify", denied=True), "Observed undispatched test")
    job = call("receive", "test-developer")
    task = call("verification-task", "observer", id="verify")
    root = call.suite.parent
    checkout = root / "independent-checkout"
    copytree(call.suite, checkout)
    write(root / "test-task.json", task)
    logs = call.home / "verification"
    logs.mkdir()
    result = json.loads(command(sys.executable, ag / "runtime/verify_candidate.py",
                                 "--task", root / "test-task.json", "--checkout", checkout,
                                 "--log", logs / "verify.log"))
    check(result["exitCode"] == int(failed), "Unexpected test result")
    rejected = call("observe-verification", "test-developer", denied=True, **{**result, "exitCode": 0})
    check("observer" in rejected, "The test author could submit an observation")
    observed = call("observe-verification", "observer", **result)
    finish(call, job, "test-developer")
    return call("approve-verification", "ta", id="verify", resultSha256=observed["resultSha256"], denied=failed)


def review(call, item):
    folder = call.home / "reviews"
    folder.mkdir()
    for actor in item["reviewers"]:
        note = "Fixture approval by " + actor
        sha256 = digest(note)
        (folder / sha256).write_bytes(note.encode())
        call("review-candidate", actor.removeprefix("agent/"), candidate=item["reference"],
             evidenceSha256=sha256, outcome="accepted")


def candidate(call, job):
    recorded = call("read", "pm", id=job["id"])
    for index, stage in enumerate(("Requested", "Defined", "Assigned", "In Progress")):
        journal(call, recorded, stage, index)
    edit(call, job)
    finish(call, job)
    item = call("freeze-candidate", "pm", id=job["id"])
    journal(call, recorded, "Ready for Review", 4, item["reference"])
    return recorded, item


def verification(n):
    with construction() as (call, lease):
        job, item = candidate(call, lease)
        reference = item["reference"]
        synthetic = journal(call, job, "Accepted", 5, reference, denied=True)
        check("independent test" in synthetic, "A receipt without a dispatch advanced work")
        decision = verified(call, item, failed=n == 7)
        if n == 7:
            check("failed independent verification" in decision, "A failing run was approved")
            return dict(missingDispatch=synthetic, falsePassingSummaryRejected=decision)
        approvals = dict(independentVerification=decision["reference"], approvals=decision["approval"])
        missing = journal(call, job, "Accepted", 5, reference, approvals, denied=True)
        check("candidate review" in missing, "Missing independent review was accepted")
        review(call, item)
        if n in (8, 9):
            if n == 8:
                artifact = call.home / "verification/verify.log"
                expected = "run log"
            else:
                artifact = call.suite / SOURCE
                expected = "candidate bytes"
            original = artifact.read_bytes()
            artifact.write_bytes(b"changed")
            stale = journal(call, job, "Accepted", 5, reference, approvals, denied=True)
            check(expected in stale, "Changed candidate or evidence was accepted")
            artifact.write_bytes(original)
        else:
            stale = None
        record = journal(call, job, "Accepted", 5, reference, approvals)
        check(record["Revision"] == 6, "Candidate with authentic fixture evidence did not advance")
        return dict(missingDispatch=synthetic, missingReview=missing, changedDenied=stale, acceptedRevision=6,
                    gaps=["The operator still needs independent observation on the installed host."])


def debt():
    with construction() as (call, lease):
        job, item = candidate(call, lease)
        reference = item["reference"]
        decision = verified(call, item)
        review(call, item)
        approvals = dict(independentVerification=decision["reference"], approvals=decision["approval"])
        journal(call, job, "Accepted", 5, reference, approvals)
        journal(call, job, "Completed", 6, reference, approvals)
        folder = call.home / "debt"
        folder.mkdir()
        observation = "Fixture scan found redundant abstraction in Orders."
        evidence = digest(observation)
        (folder / evidence).write_bytes(observation.encode())
        report = dict(candidate=reference, findings={"P2": dict(priority="P2", state="open", evidence=evidence)})
        scan = digest(encoded(report))
        (folder / (scan + ".json")).write_bytes(encoded(report).encode())
        call("audit-debt", "auditor", candidate=reference, sha256=scan)
        closure = dict(id="increment", candidate=reference, scanSha256=scan, **approvals)
        open_debt = call("request-increment-closure", "pm", denied=True, **closure)
        check("unresolved P2" in open_debt, "Open debt did not block closure")
        rationale = call("justify-debt", "sa", candidate=reference, finding="P2", risk="Local complexity",
                         owner="agent/aa", followUp="remove-abstraction", dueIncrement="next",
                         rationale="The next change removes the affected branch.")
        waiver = call("defer-debt", "pm", denied=True, **rationale)
        check("ceo" in waiver, "PM could waive debt")
        call("defer-debt", "ceo", **rationale)
        requested = call("request-increment-closure", "pm", **closure)
        call("close-increment", "pm", denied=True, **requested)
        receipt = call("close-increment", "scribe", **requested)
        check(receipt["deferrals"] == {"P2": rationale["sha256"]}, "Closure did not record the scoped deferral")
        return dict(openDebt=open_debt, waiverDenied=waiver, closure=receipt,
                    gaps=["The controlled closure covered P2. Verify dependency holds, outcomes and authority on deployment."])
