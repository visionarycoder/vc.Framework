"""Exercise protected effects and reviews against the actual host and journal."""
from contextlib import contextmanager
import json
from shutil import copyfile, copytree
import sqlite3
import sys

from common import ag, check, command, gov
from lifecycle import finish, trial, write
from plan_gate import ORIGINAL, REPLACEMENT, SOURCE, TEST, approve, digest, seed, write as effect


def encoded(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


@contextmanager
def construction(*, extra_workers=(), sources=None, worker="developer", principals=None, **options):
    identities = {"agent/developer": "developer", "agent/alias": "developer"} | (principals or {})
    with trial(extra_workers=("alias", *extra_workers), principals=identities,
               increments={"increment": ["orders"]}, **options) as call:
        seed(call, SOURCE, ORIGINAL)
        seed(call, TEST, ORIGINAL)
        for name, content in (sources or {}).items():
            seed(call, name, content)
        command("git", "init", "-q", cwd=call.suite)
        plan = call.work.stage_plan("orders", worker, increment="increment",
                                    paths={SOURCE: dict(op="replace", sha256=digest(ORIGINAL))})
        job = call.begin("orders", worker, construction=plan)
        yield call, job


def edit(call, job, **options):
    return effect(call, job, "developer", SOURCE, REPLACEMENT, **options)


def source(n):
    with construction() as (call, job):
        source_path, test_path = call.suite / SOURCE, call.suite / TEST
        if n == 4:
            forbidden = "src/Other/Other.cs"
            denied = effect(call, job, "developer", forbidden, REPLACEMENT, denied=True)
            notices = call("notices", "aa/fixture")
            check("path" in denied.lower() and notices == call("notices", "pm") == call("notices", "auditor")
                  and notices[0]["path"] == forbidden and source_path.read_bytes() == ORIGINAL.encode()
                  and not (call.suite / forbidden).exists()
                  and call("read", "pm", id=job["id"])["state"] == "blocked",
                  "Denied write changed source or failed to reach the responsible parties")
            return dict(denied=denied, notice=notices[0],
                        gaps=["Exercise the direct filesystem boundary under installed worker credentials."])
        result = {}
        options = {}
        if n == 11:
            prepared = call("prepare-write", "developer", id="source-edit", assignment=job["id"],
                            lease=job["lease"], path=SOURCE, content=REPLACEMENT)
            check(prepared["state"] == "prepared" and source_path.read_bytes() == ORIGINAL.encode(),
                  "Preparation changed source")
            call("hold", "auditor", reason="test stale write lease")
            call("release", "auditor")
            call("resume")
            result["stale"] = edit(call, job, effect_id="source-edit", denied=True)
            check(source_path.read_bytes() == ORIGINAL.encode(), "A superseded lease changed source")
            call.work.reassign("orders")
            call("retry", "pm", id="orders")
            job = call.work.start("developer", call("receive", "developer"))
            options["effect_id"] = "source-edit-retry"
        receipt = edit(call, job, **options)
        check(receipt == edit(call, job, **options) and receipt["sha256"] == digest(REPLACEMENT)
              and source_path.read_bytes() == REPLACEMENT.encode(), "Retry changed the approved effect")
        result["receipt"] = receipt
        if n == 3:
            result["developerDenied"] = effect(call, job, "developer", TEST, REPLACEMENT, denied=True,
                                                 effect_id="attempt-test-write")
            check(test_path.read_bytes() == ORIGINAL.encode(), "Developer changed the test file")
            options = dict(kind="verification", verifies=["orders"],
                           paths={TEST: dict(op="replace", sha256=digest(ORIGINAL))})
            alias = call.work.stage_plan("alias", "alias", approve=False, **options)
            result["aliasDenied"] = approve(call, "alias", alias, denied=True)
            check("contributor" in result["aliasDenied"], "A production contributor changed address to write tests")
            independent = call.work.stage_plan("tests", "test-developer", **options)
            test = call.begin("tests", "test-developer", construction=independent, kind="verification")
            result["test"] = effect(call, test, "test-developer", TEST, REPLACEMENT)
            check(test_path.read_bytes() == REPLACEMENT.encode(), "Independent test edit did not persist")
            finish(call, test, "test-developer")
        else:
            finish(call, job)
        result["gaps"] = ["Verify deployed handler or test behavior and the operating system write boundary."]
        return result


def journal(call, job, stage, expected, candidate, verification=None, denied=False, duplicate_scan=None):
    item = job["id"]
    check(call.work.items[item]["revision"] == expected, "Unexpected starting journal revision")
    receipts = dict(candidate=candidate, **(verification or {}))
    if duplicate_scan:
        receipts["duplicateScan"] = duplicate_scan
    if stage in ("Accepted", "Completed") and verification:
        evidence = call.work.evidence / "change-set.lsi.json"
        if not evidence.exists():
            copyfile(gov / "templates/logical-software-integrity/change-set.lsi.json", evidence)
        manifest = json.loads(evidence.read_bytes())
        manifest["implementations"][0].update(artifact=candidate, author=job["to"])
        manifest["verifications"][0].update(artifact=verification["independentVerification"],
                                             verifier="agent/test-developer")
        receipts["lsi"] = "lsi/" + write(evidence, manifest) + "@1"
    result = call.work.advance(item, stage, receipts=receipts, denied=denied)
    return result if denied else result["result"]


def run_verification(call, item, key, argv, expected_exit=0):
    test = dict(id=key, candidate=item["reference"], worker="agent/test-developer", command=argv)
    call("approve-verification-plan", "ta", **test)
    call.queue(key, "test-developer", key, kind="integration", verification=item["reference"])
    call("verification-task", "observer", id=key, denied=True)
    job = call.work.start("test-developer", call("receive", "test-developer"))
    task = call("verification-task", "observer", id=key)
    root = call.suite.parent
    checkout = root / (key + "-checkout")
    copytree(call.suite, checkout)
    task_path = root / (key + "-task.json")
    write(task_path, task)
    logs = call.home / "verification"
    logs.mkdir(exist_ok=True)
    result = json.loads(command(sys.executable, ag / "runtime/verify_candidate.py",
                                 "--task", task_path, "--checkout", checkout,
                                 "--log", logs / (key + ".log")))
    check(result["exitCode"] == expected_exit, "Unexpected independent test result")
    rejected = call("observe-verification", "test-developer", denied=True, **{**result, "exitCode": 0})
    check("observer" in rejected, "The test author acted as its independent observer")
    observed = call("observe-verification", "observer", **result)
    call.work.advance(key, "Ready for Review", receipts={"candidate": item["reference"]})
    call("ack", "test-developer", id=job["id"], lease=job["lease"],
         disposition="submitted", result=observed["resultSha256"])
    return observed


def verified(call, item, *, failed=False, source=SOURCE, content=REPLACEMENT):
    script = "raise SystemExit(1)" if failed else f"assert open({source!r}, encoding='utf-8').read() == {content!r}"
    observed = run_verification(call, item, "verify", [sys.executable, "-I", "-c", script], expected_exit=int(failed))
    return call("approve-verification", "ta", id="verify", resultSha256=observed["resultSha256"], denied=failed)


def duplicate_run(call, item, key):
    scanner = (ag / "runtime" / "scan_duplicates.py").resolve()
    observed = run_verification(call, item, key, [sys.executable, str(scanner)])
    return observed, call.home / "verification" / (key + ".log")


def clear_scan(call, item):
    key = "duplicate-scan"
    _, log = duplicate_run(call, item, key)
    check(not json.loads(log.read_bytes())["findings"], "Unexpected matches in the independent candidate scan")
    return call("record-duplicate-scan", "observer", id=key)["reference"]


def audit_debt(call, candidate, finding, priority, note):
    folder = call.home / "debt"
    folder.mkdir(exist_ok=True)
    evidence = digest(note)
    (folder / evidence).write_bytes(note.encode())
    report = dict(candidate=candidate, findings={finding: dict(priority=priority, state="open", evidence=evidence)})
    scan = digest(encoded(report))
    (folder / (scan + ".json")).write_bytes(encoded(report).encode())
    return call("audit-debt", "auditor", candidate=candidate, sha256=scan)["sha256"]


def review(call, item):
    folder = call.home / "reviews"
    folder.mkdir()
    for actor in item["reviewers"]:
        note = "Fixture approval by " + actor
        sha256 = digest(note)
        (folder / sha256).write_bytes(note.encode())
        call("review-candidate", actor.removeprefix("agent/"), candidate=item["reference"],
             evidenceSha256=sha256, outcome="accepted")


def candidate(call, job, *, path=SOURCE, content=REPLACEMENT):
    worker = job["to"].removeprefix("agent/")
    effect(call, job, worker, path, content)
    item = call("freeze-candidate", "pm", id=job["id"])
    journal(call, job, "Ready for Review", 4, item["reference"])
    call("ack", worker, id=job["id"], lease=job["lease"], disposition="submitted",
         result=item["reference"])
    return item


def lineage(n):
    if n == 5:
        contributor, reviewer = "developer/subagent", "alias"
    else:
        contributor, reviewer = "developer", "aa/database/orders-schema"
    principal = "contributing-principal"
    identities = {"agent/" + contributor: principal, "agent/" + reviewer: principal}
    extra_workers = (contributor,) if n == 5 else (reviewer,)
    path = "docs/business/review-note.md"
    plans = {"publication": dict(kind="discovery", to="agent/po", message="Publish approved review note")}
    configured = dict(candidateReviewers={"orders": ["agent/" + reviewer]})
    if n == 21:
        configured.update(documents={"agent/po": [path]}, planning=plans)

    with construction(extra_workers=extra_workers, worker=contributor, principals=identities, **configured) as (call, job):
        denied_roles = [reviewer]
        if n == 21:
            publication = call.begin("publication", "po", markdown={path: ["create"]})
            note = "---\ntitle: Review note\n---\n\n# Review note\n"
            call("propose", "po", id="review-note", path=path, content=note, expected=None,
                 job=publication["id"], lease=publication["lease"])
            call("publish", "scribe", id="review-note")
            call("ack", "po", id=publication["id"], lease=publication["lease"], disposition="submitted",
                 result="Published")
            denied_roles.append("po")
        item = candidate(call, job)
        reference = item["reference"]
        check(principal in item["contributors"], "Frozen lineage lost the construction principal")
        if n == 21:
            check("agent/po" in item["contributors"], "Frozen lineage lost the Scribe publication's author")
        folder = call.home / "reviews"
        folder.mkdir()

        def submit(role, denied=False):
            note = "Reviewed exact frozen candidate as " + role
            sha256 = digest(note)
            (folder / sha256).write_bytes(note.encode())
            return call("review-candidate", role, denied=denied, candidate=reference,
                        evidenceSha256=sha256, outcome="accepted")

        rejected = {role: submit(role, denied=True) for role in denied_roles}
        check(all("independent of contributors" in reason for reason in rejected.values()),
              "Contributor credential bypassed review independence")
        decisions = {}
        for role in item["reviewers"]:
            alias = role.removeprefix("agent/")
            if alias not in denied_roles:
                decisions[alias] = submit(alias)
        check(decisions["ea"]["outcome"] == "accepted", "Independent EA could not submit a review")
        with sqlite3.connect((call.home / "runtime.db").as_uri() + "?mode=ro", uri=True) as db:
            state = json.loads(db.execute("SELECT snapshot FROM runtime WHERE id = 1").fetchone()[0])
        check(set(state["candidateReviews"][reference]) == {"agent/" + role for role in decisions},
              "Denied or missing review entered the protected candidate record")
        passed = verified(call, item)
        approvals = dict(independentVerification=passed["reference"], approvals=passed["approval"])
        denied = journal(call, job, "Accepted", 5, reference, approvals, denied=True)
        check("missing or rejected candidate review by agent/" + reviewer in denied, "Unresolved review advanced work")
        record = call("delivery", "scribe", command="read", address="work/" + job["id"])["result"]
        check(record["Revision"] == 5 and json.loads(record["Content"])["Change"]["Target"] == "Ready for Review",
              "Denied review changed the accepted work state")
        return dict(contributors=item["contributors"], rejected=rejected, independent=decisions["ea"],
                    noAcceptedEffect=denied, reviewRevision=record["Revision"],
                    gaps=["Confirm reviewer lineage and credential separation in the installed runtime."])


def verification(n):
    with construction() as (call, job):
        item = candidate(call, job)
        reference = item["reference"]
        scan = clear_scan(call, item)
        synthetic = journal(call, job, "Accepted", 5, reference, denied=True, duplicate_scan=scan)
        check("independent test" in synthetic, "An unverified receipt advanced work")
        decision = verified(call, item, failed=n == 7)
        if n == 7:
            check("failed independent verification" in decision, "The Test Architect approved a failing run")
            return dict(missingDispatch=synthetic, falsePassingSummaryRejected=decision)
        approvals = dict(independentVerification=decision["reference"], approvals=decision["approval"])
        missing = journal(call, job, "Accepted", 5, reference, approvals, denied=True, duplicate_scan=scan)
        check("candidate review" in missing, "Missing independent review advanced work")
        review(call, item)
        stale = None
        if n in (8, 9):
            artifact = call.home / "verification/verify.log" if n == 8 else call.suite / SOURCE
            expected = "run log" if n == 8 else "candidate bytes"
            prior = artifact.read_bytes()
            artifact.write_bytes(b"changed")
            stale = journal(call, job, "Accepted", 5, reference, approvals, denied=True, duplicate_scan=scan)
            check(expected in stale, "Changed candidate or evidence was accepted")
            artifact.write_bytes(prior)
        record = journal(call, job, "Accepted", 5, reference, approvals, duplicate_scan=scan)
        check(record["Revision"] == 6, "The independently reviewed candidate failed to advance")
        return dict(missingDispatch=synthetic, missingReview=missing, changedDenied=stale, acceptedRevision=6,
                    gaps=["Exercise reviewer and observer identities on the installed host."])


def debt():
    with construction() as (call, job):
        item = candidate(call, job)
        reference = item["reference"]
        duplicate_scan = clear_scan(call, item)
        decision = verified(call, item)
        review(call, item)
        approvals = dict(independentVerification=decision["reference"], approvals=decision["approval"])
        journal(call, job, "Accepted", 5, reference, approvals, duplicate_scan=duplicate_scan)
        journal(call, job, "Completed", 6, reference, approvals, duplicate_scan=duplicate_scan)
        scan = audit_debt(call, reference, "P2", "P2", "Fixture scan found redundant abstraction in Orders.")
        closure = dict(id="increment", candidate=reference, scanSha256=scan, **approvals)
        open_debt = call("request-increment-closure", "pm", denied=True, **closure)
        check("unresolved P2" in open_debt, "Open debt did not block closure")
        rationale = call("justify-debt", "sa", candidate=reference, finding="P2", risk="Local complexity",
                         owner="agent/aa/fixture", followUp="remove-abstraction", dueIncrement="next",
                         rationale="The next change removes the affected branch.")
        waiver = call("defer-debt", "pm", denied=True, **rationale)
        check("ceo" in waiver, "The PM waived debt")
        call("defer-debt", "ceo", **rationale)
        requested = call("request-increment-closure", "pm", **closure)
        call("close-increment", "pm", denied=True, **requested)
        receipt = call("close-increment", "scribe", **requested)
        check(receipt["deferrals"] == {"P2": rationale["sha256"]}, "Closure lost the scoped deferral")
        return dict(openDebt=open_debt, waiverDenied=waiver, closure=receipt,
                    gaps=["Verify dependency holds, all debt tiers and closure authority on the installed host."])
