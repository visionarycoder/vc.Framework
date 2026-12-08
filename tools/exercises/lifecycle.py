"""Exercise the pinned host with disposable prior-readiness inputs, never live approvals."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import secrets
import sqlite3
import subprocess
import sys
import time
from tempfile import NamedTemporaryFile

from common import ag, gov, delivery, validator, check, command

sys.path.insert(0, str(ag / "tests"))
from test_harness_qualification import HarnessQualificationTests, digest, write
from work_fixture import WorkFixture

policy = gov / "templates/agent-context/recovery-policy.json"
recovery = ag / ".agents/skills/harness-qualification/scripts/recovery.py"


@contextmanager
def trial(documents=None, start=True, gate="planned", name="orders", ontology=True, extra_workers=(), *,
          maintain_oversight=True, **options):
    """Each operation authenticates in a new process against one temporary host."""
    f = HarnessQualificationTests()
    f.setUp()
    try:
        home, suite = f.root.resolve() / "host", f.root.resolve() / "suite"
        home.mkdir(mode=0o700)
        suite.mkdir()
        folder = home / "qualification"
        f.baseline, f.report, f.receipts = folder / "baseline.json", folder / "report.json", folder / "receipts"
        f.receipts.mkdir(parents=True)
        templates = gov / "templates/project-delivery"
        scope = json.loads((templates / "scope.json").read_bytes())
        scope["suite"] = name
        record = json.loads((templates / "delivery.json").read_bytes())
        record["suite"] = name
        record["scopeSha256"] = write(home / "scope.json", scope)
        write(home / "delivery.json", record)
        write(suite / "framework.json", dict(suiteId=name))
        write(suite / "framework-lock.json", {"repositories": {"governance": {"revision": "fixture"}}})
        roles = ["ceo", "pm", "auditor", "supervisor", "scribe", "po", "sa", "developer", "ta", "ea",
                 "test-developer", "aa/fixture", "observer", *extra_workers]
        tokens = {r: secrets.token_hex(32) for r in roles}
        publication, = record["ontologies"]
        ontology_path = publication["path"]
        owners = {path: actor for actor, paths in (documents or {}).items() for path in paths}
        owners.setdefault(ontology_path, "agent/po")
        for path in owners:
            check((suite / path).resolve().is_relative_to(suite), "External trial document")
            (suite / path).parent.mkdir(parents=True, exist_ok=True)
        grant = dict(suiteId=name, launch=scope["launch"], root=str(suite), governance=str(gov),
                     authorityHome=str(f.root.resolve() / "authority"),
                     harnessRevision="fixture", validator=str(validator), delivery=str(delivery),
                     operators={"agent/" + r: sha256(t.encode()).hexdigest() for r, t in tokens.items()},
                     agents={"agent/" + r: None for r in ["pm", *roles[5:]]}, documents=owners, concurrency=2)
        grant.update(options)
        planning = dict(grant.get("planning", {}))
        planning["fixture-ontology"] = dict(kind="discovery", to="agent/po", message="Publish fixture ontology")
        grant["planning"] = planning
        write(home / "grant.json", grant)
        f.source.update(suite=name, governanceRevision="fixture", harnessRevision="fixture",
                        onboardingSha256=digest(gov / "docs/ONBOARDING.md"), policySha256=digest(policy))
        write(f.baseline, f.source)
        auditor_interval = json.loads(policy.read_bytes())["auditorHeartbeatSeconds"]
        next_auditor_pulse = None

        def call(action, role="ceo", denied=False, tool="host", lose_reply=False, clock_offset=0, **payload):
            nonlocal next_auditor_pulse
            if (maintain_oversight and next_auditor_pulse is not None and time.monotonic() >= next_auditor_pulse
                    and action not in ("status", "pulse", "tick", "serve", "pause", "stop", "hold", "release")):
                next_auditor_pulse = time.monotonic() + auditor_interval
                if call("status", "auditor")["state"] == "running":
                    call("pulse", "auditor")
            script = ag / "runtime" / (tool + ".py")
            args = [sys.executable, "-E", "-s", script, action, "--suite", suite]
            if clock_offset:
                # Advance the observation clock in this disposable invocation only.
                clock_probe = """import runpy
import sys
import time
from pathlib import Path
from unittest.mock import patch

offset = float(sys.argv.pop(1))
sys.argv.pop(0)
sys.path.insert(0, str(Path(sys.argv[0]).parent))
with patch("time.time", return_value=time.time() + offset):
    runpy.run_path(sys.argv[0], run_name="__main__")
"""
                args[3:3] = ["-c", clock_probe, str(clock_offset)]
            if action == "serve":
                args.extend(["--role", role, "--once"])
            if payload:
                with NamedTemporaryFile(dir=home, delete=False) as request:
                    request.write(json.dumps(payload).encode())
                args.extend(["--input", request.name])
            env = dict(os.environ, VC_RUNTIME_HOME=str(home), VC_RUNTIME_TOKEN=tokens[role])
            proc = subprocess.run(args, env=env, text=True, stderr=subprocess.PIPE, timeout=45,
                                  stdout=subprocess.DEVNULL if lose_reply else subprocess.PIPE)
            check(proc.returncode == int(denied) and not proc.stderr,
                  f"{action} unexpected exit {proc.returncode}: {proc.stdout} {proc.stderr}")
            if not denied and action in ("start", "restart", "resume"):
                next_auditor_pulse = time.monotonic() + auditor_interval
            if lose_reply:
                return None
            value = json.loads(proc.stdout)
            return value["error"] if denied else value

        work = WorkFixture(home, call, name, scope["launch"])

        def queue(item, role=None, message=None, *, markdown=None, construction=None, kind=None, **payload):
            registered = planning.get(item, {})
            role = role or registered["to"].removeprefix("agent/")
            message = message if message is not None else registered.get("message", item)
            work.assign(item, role, message, purpose=registered.get("kind"), markdown=markdown,
                        construction=construction, kind=kind)
            return call("send", "pm", id=item, to="agent/" + role, message=message, **payload)

        def begin(item, role, message=None, *, markdown=None, construction=None, kind=None):
            queue(item, role, message, markdown=markdown, construction=construction, kind=kind)
            job = call("receive", role)
            check(job and job["id"] == item, "Fixture received another assignment")
            return work.start(role, job)

        def publish_ontology(job=None):
            content = (templates / ontology_path).read_bytes().decode("utf-8")
            if job is None:
                job = begin("fixture-ontology", "po", markdown={ontology_path: ["create"]})
            call("propose", "po", id=publication["publication"], path=ontology_path, content=content, expected=None,
                 job=job["id"], lease=job["lease"])
            receipt = call("publish", "scribe", id=publication["publication"])
            check(receipt["sha256"] == publication["sha256"], "Ontology publication mismatch")
            call("ack", "po", id=job["id"], lease=job["lease"], disposition="submitted", result=receipt["sha256"])
            return receipt

        call.suite, call.home, call.publish_ontology = suite, home, publish_ontology
        call.work, call.queue, call.begin = work, queue, begin
        call("init")
        work.initialize()
        call("prepare", tool="qualify")
        f.cases = json.loads(f.report.read_bytes())["cases"]
        f.record()  # Test fixture for previous qualification only. Destroyed when the trial ends.
        paths = dict(grant=home / "grant.json", configuration=suite / "framework.json", validator=validator,
                     lock=suite / "framework-lock.json", delivery=home / "delivery.json", report=f.report)
        write(home / "pm.json", dict(actor="agent/pm", decision="approved", gate=gate,
              **{k + "Sha256": digest(v) for k, v in paths.items()}))
        if start:
            call("start")
            if ontology:
                call.publish_ontology()
        yield call
    finally:
        f.doCleanups()


def due(role, seconds, expected, *flags):
    actual = command(sys.executable, recovery, "--policy", policy, "--role", role,
                     "--silence", str(seconds), *map(str, flags)).strip()
    check(actual == expected, f"Recovery returned {actual}, expected {expected}")
    return actual


def send(c, key, role="developer", **options):
    return c.queue(key, role, key, **options)


def finish(c, job, role="developer", action="ack", denied=False):
    return c(action, role, denied=denied, id=job["id"], lease=job["lease"], result="trial")


def sleeping_activation(c, limit):
    def acknowledge(job, context, role="developer", denied=False, activation=None):
        return c("ack", role, denied=denied, id=job["id"], lease=job["lease"],
                 activation=activation or job["activation"], context=context, result="trial")

    def verify_checkpoint(job, previous_job, value, receipt, generation, revision, previous=""):
        checkpoint = job["checkpoint"]
        check(checkpoint == dict(address="agent/developer", activation=previous_job["activation"],
                                 generation=generation, assignment=previous_job["assignment"]["sha256"],
                                 execution=previous_job["assignment"]["execution"], revision=revision,
                                 previous=previous, context=value, sha256=receipt["checkpointSha256"]),
              "The prior actor's exact checkpoint was not rehydrated")
        record = {key: value for key, value in checkpoint.items() if key != "sha256"}
        actual = sha256(json.dumps(record, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        check(actual == checkpoint["sha256"], "Context checkpoint digest changed")

    send(c, "first")
    old = c("receive", "developer")
    check(old["checkpoint"] is None, "Unrelated context attached to first activation")
    first_context = {"notes": ["private continuity"], "pending": {"item": "follow-up", "lines": [2, 5]}}
    generation = c("status")["generation"]
    foreign = acknowledge(old, first_context, role="sa", denied=True)
    first_receipt = acknowledge(old, first_context)
    check("inactive lease" in foreign and c("status")["agents"]["agent/developer"] == "sleeping"
          and c("receive", "developer") is None, "A sleeping actor was activated without eligible work")
    quiet = due("worker", limit + 1, "wait", "--sleeping", "quiet")
    wake = due("worker", limit + 1, "request-activation", "--sleeping", "eligible")

    send(c, "other", "sa")
    other = c("receive", "sa")
    check(other["checkpoint"] is None, "Another actor received private context")
    finish(c, other, "sa")
    send(c, "next")
    fresh = c("receive", "developer")
    check(fresh["to"] == old["to"] and fresh["lease"] != old["lease"]
          and fresh["activation"] != old["activation"]
          and fresh["assignment"]["execution"] != old["assignment"]["execution"]
          and c("receive", "developer") is None, "Wake reused identity or issued a competing activation")
    verify_checkpoint(fresh, old, first_context, first_receipt, generation, 1)
    replay = acknowledge(old, {"notes": ["replay"]}, denied=True)
    mismatched = acknowledge(fresh, {"notes": ["wrong activation"]}, activation=old["activation"], denied=True)
    check("inactive lease" in replay and "current actor activation required" in mismatched
          and c("read", "developer", id=old["id"])["state"] == "responded",
          "A previous activation acknowledged current work")
    check("private continuity" not in json.dumps(c("overview", "pm"))
          and "private continuity" not in json.dumps(c("read", "pm", id=old["id"])),
          "Context escaped through PM overview or mailbox read")

    second_context = {"notes": ["reviewed"], "pending": {}}
    second_receipt = acknowledge(fresh, second_context)
    check(c("restart")["generation"] == generation + 1, "Expected a new host generation")
    send(c, "after-restart")
    latest = c("receive", "developer")
    verify_checkpoint(latest, fresh, second_context, second_receipt, generation, 2, first_receipt["checkpointSha256"])
    check(latest["activation"] not in (old["activation"], fresh["activation"]), "Restart reused an activation")
    finish(c, latest)

    c("stop")
    current = c.home / "grant.json"
    successor = c.home / "next-grant.json"
    original = json.loads(current.read_bytes())
    retired_grant = json.loads(current.read_bytes())
    del retired_grant["agents"]["agent/developer"]
    del retired_grant["operators"]["agent/developer"]
    c("rebind", sha256=write(successor, retired_grant))
    successor.replace(current)
    retired = c("receive", "developer", denied=True)
    reregister = c("rebind", denied=True, sha256=write(successor, original))
    check("unknown credential" in retired and "retired address" in reregister, "Retired actor regained its identity")
    return dict(sleep=quiet, wake=wake, address=fresh["to"], firstActivation=old["activation"],
                newActivation=fresh["activation"], previousExecution=old["assignment"]["execution"],
                execution=fresh["assignment"]["execution"], checkpointRevisions=[1, 2], stale=replay,
                foreign=foreign, mismatched=mismatched, retired=reregister, audit=c("audit", "auditor"),
                gaps=["The installed wake scheduler still needs elapsed-time and session shutdown evidence."])


def renew_construction(c, item, worker):
    approval = c.work.stage_plan(item, worker)
    check(approval["planSha256"] == c.work.items[item]["scope"]["planSha256"],
          "Recovery changed the approved plan")
    c.work.reassign(item)
    c("retry", "pm", id=item)


def contributor_rehydration():
    former, replacement = "developer", "dev/backup"
    former_principal = "original-contributor"
    identities = {"agent/" + former: former_principal, "agent/ea": former_principal}
    with trial(extra_workers=(replacement,), principals=identities) as c:
        send(c, "context", former)
        sleep = c("receive", former)
        saved_context = {"pending": {"item": "same-source", "review": False}}
        checkpoint = c("ack", former, id=sleep["id"], lease=sleep["lease"], result="checkpoint",
                       activation=sleep["activation"], context=saved_context)
        check(c("status")["agents"]["agent/" + former] == "sleeping", "Contributor remained active in sleep")
        key = "same-source"
        retained, queued, new = ("src/lineage/retained.py", "src/lineage/queued.py", "src/lineage/new.py")
        (c.suite / retained).parent.mkdir(parents=True)
        create = dict(op="create", sha256=None)
        plan = c.work.stage_plan(key, former, paths={retained: create, queued: create})
        old = c.begin(key, former, construction=plan)
        restored = old["checkpoint"]
        check(restored["context"] == saved_context and restored["sha256"] == checkpoint["checkpointSha256"]
              and restored["activation"] == sleep["activation"] != old["activation"]
              and restored["execution"] == sleep["assignment"]["execution"],
              "Fresh process did not restore the sleeping contributor's checkpoint")

        def prepare(id, path, content):
            request = dict(id=id, assignment=old["id"], lease=old["lease"], path=path, content=content)
            check(c("prepare-write", former, **request)["state"] == "prepared", "Effect was not durably queued")
            return request

        recorded = prepare("retained-write", retained, "def carried_forward():\n    return 19\n")
        stale = prepare("queued-write", queued, "def stale_write():\n    return -1\n")
        # Simulate a crash after the first file reached disk but before its receipt was recorded.
        (c.suite / retained).write_bytes(recorded["content"].encode())
        c.work.advance(key, "Blocked")
        check(c("status")["agents"]["agent/" + former] == "sleeping", "Blocked contributor retained a live session")
        fresh_plan = c.work.stage_plan(key, replacement, paths={new: create})
        work = c.work.items[key]
        work["execution"] += 1
        c.work.advance(key, "Defined")
        work.update(worker=replacement, plan=fresh_plan["plan"])
        work["scope"]["planSha256"] = fresh_plan["planSha256"]
        c.work.advance(key, "Assigned")
        c("send", "pm", id="fresh-contributor", item=key, to="agent/" + replacement, message=key)
        fresh = c.work.start(replacement, c("receive", replacement))
        check(fresh["checkpoint"] is None and fresh["lease"] != old["lease"]
              and fresh["assignment"]["execution"] != old["assignment"]["execution"],
              "Reassignment transferred private context or stale authority")
        rejected = c("apply-write", former, denied=True, **stale)
        check(rejected == "inactive lease" and not (c.suite / queued).exists()
              and (c.suite / retained).read_bytes() == recorded["content"].encode(),
              "Old write took effect or a reconciled file disappeared")
        c("write", replacement, id="fresh-write", assignment=fresh["id"], lease=fresh["lease"],
          path=new, content="def add_context():\n    return 23\n")
        candidate = c("freeze-candidate", "pm", id=fresh["id"])
        check(set(candidate["contributors"]) == {former_principal, "agent/" + replacement},
              "Recovered candidate lost its earlier contributor")
        evidence = c.home / "reviews"
        evidence.mkdir()
        payload = b"Review evidence for the exact reconciled candidate"
        review_hash = sha256(payload).hexdigest()
        (evidence / review_hash).write_bytes(payload)
        decision = dict(candidate=candidate["reference"], outcome="accepted", evidenceSha256=review_hash)
        self_review = c("review-candidate", "ea", denied=True, **decision)
        independent = c("review-candidate", "sa", **decision)
        check(self_review == "verification must be independent of contributors and other reviewers"
              and independent["actor"] == "agent/sa", "Restored lineage did not govern review authority")
        return dict(checkpoint=checkpoint["checkpointSha256"], previous=old["assignment"]["execution"],
                    current=fresh["assignment"]["execution"], retained=candidate["contributors"],
                    staleWrite=rejected, selfReview=self_review, independent=independent["actor"],
                    audit=c("audit", "auditor"),
                    gaps=["Observe physical session replacement and rehydration on each installed qualified harness."])


def monitor_loss(c, role):
    # Fault injection only. The real supervisor detects missing beats on its own.
    with sqlite3.connect(c.home / "runtime.db") as db:
        db.execute("DELETE FROM heartbeats WHERE actor=?", ("agent/" + role,))
    db.close()
    alert = c("serve", "supervisor", tool="service")
    overview = c("overview")
    check(alert["alerts"] == ["agent/" + role] and overview["state"] == "paused"
          and overview["hold"]["missing"] == alert["alerts"]
          and overview["decisions"][-1]["actor"] == "agent/supervisor", "Missing supervisor hold or CEO alert")
    return alert


def audited_pm_progress(p):
    def start_check(c, item):
        job = c.begin(item, "developer")
        c("register-operation", "pm", id=item, assignment=job["assignment"]["sha256"],
          nextCheck=time.time() + 30, progress="observer/operation@1")
        return job

    with trial(name="progress") as c:
        offset = 31 + p["pmRecoverySeconds"]
        recovered = start_check(c, "observed-before-fence")
        check(c("audit-progress", "auditor")["overduePm"] == [], "Alarm before the PM response deadline")
        prior, = c("serve", "auditor", tool="service", clock_offset=offset)["overduePm"]
        observation_request = dict(id=recovered["id"], assignment=recovered["assignment"]["sha256"],
                                   evidence="observer/operation@2")
        check(c("review-operation", "pm", denied=True, **observation_request),
              "The PM recorded progress before the check was due")
        check(c("review-operation", "pm", clock_offset=offset, denied=True, **observation_request) ==
              "the independent operation observation is required", "The PM supplied its own evidence")
        c("observe-operation", "auditor", clock_offset=offset, **observation_request)
        c("review-operation", "pm", clock_offset=offset, **observation_request)
        check(c("tick", "supervisor", clock_offset=offset)["alerts"] == [], "A stale progress alarm fenced recovery")
        finish(c, recovered)

        missed = start_check(c, "unobserved-check")
        check(c("audit-progress", "pm", denied=True) == "requires auditor", "The PM authenticated its own audit")
        c("pulse", "pm")
        check(c("recovery-scan", "pm", clock_offset=offset)["operationChecks"] == [missed["id"]],
              "The due check was missing from the PM scan")
        observation, = c("serve", "auditor", tool="service", clock_offset=offset)["overduePm"]
        check(observation["assignment"] == missed["assignment"]["sha256"] and prior["id"] != observation["id"]
              and c("audit-progress", "auditor", clock_offset=offset)["overduePm"] == [observation],
              "Lost, duplicated or misbound progress observation")
        result = c("serve", "supervisor", tool="service", clock_offset=offset)
        overview = c("overview")
        check(result["alerts"] == ["agent/pm"] and result["missedHeartbeats"] == []
              and overview["hold"]["overduePm"] == [observation["id"]] and overview["hold"]["missing"] == []
              and len([decision for decision in overview["decisions"] if decision["id"] == observation["id"]
                       and decision["actor"] == "agent/auditor"]) == 1,
              "Healthy heartbeats hid an independent progress hold")
        check(c("tick", "supervisor", clock_offset=offset)["alerts"] == []
              and finish(c, missed, denied=True) == "audit hold", "Fencing was repeated or bypassed")
        c("supervisor-recovery-start", "supervisor", target="agent/pm", id="observed-outage")
        return dict(alarm=observation, supervisor=result)


def dependency_release():
    worker = "sa"
    plan = {item: dict(kind="architecture", to="agent/" + worker, message=item)
            for item in ("waiting", "dependent", "free")}
    with trial(planning=plan) as c:
        waiting = c.begin("waiting", worker)
        finish(c, waiting, worker, "fail")
        c.work.advance("waiting", "Blocked")
        c.work.items["waiting"]["execution"] += 1
        c.work.advance("waiting", "Defined")
        transitions = ("Assigned", "In Progress", "Ready for Review", "Accepted", "Completed")
        prerequisite = c.work.items["waiting"]["revision"] + len(transitions)
        c.work.register("dependent", worker, "dependent", purpose="architecture",
                        dependencies={"waiting": prerequisite})
        denial = c.work.advance("dependent", "Assigned", denied=True)
        pending = c("serve", "pm", tool="service")["waitingForAssignment"]
        check(denial and "dependent" in pending and c("receive", worker) is None,
              "An incomplete prerequisite released dependent work")
        free = c.begin("free", worker)
        finish(c, free, worker)
        check(c("status")["agents"]["agent/" + worker] == "sleeping", "Blocked work kept the worker active")

        c.work.advance("waiting", "Assigned")
        c("retry", "pm", id="waiting")
        job = c.work.start(worker, c("receive", worker))
        c.work.advance("waiting", "Ready for Review")
        c("ack", worker, id=job["id"], lease=job["lease"], disposition="submitted", result="reviewed plan")
        approvals = dict(approvals="approval/design@1", independentVerification="review/design@1")
        for target in ("Accepted", "Completed"):
            c.work.advance("waiting", target, receipts=approvals)
        check(c.work.items["waiting"]["revision"] == prerequisite, "Prerequisite revision changed")
        c.work.advance("dependent", "Assigned", lose_reply=True)
        check(c("status")["queued"] == 0 and c("status")["agents"]["agent/" + worker] == "sleeping",
              "The lost assignment reply should leave the worker asleep until the PM's next check")
        for _ in range(2):
            c("serve", "pm", tool="service")
        check(c("status")["queued"] == 1, "The PM's independent poll did not dispatch exactly once")
        release = c("receive", worker)
        check(release["id"] == "dependent", "Completed prerequisite did not release its dependent")
        return dict(denied=denial, unrelated=free["id"], prerequisite=prerequisite,
                    lostAssignmentReply=True, release=finish(c, release, worker))


def alias_routing():
    aliases = {"alias/dev": "agent/old-developer", "agent/old-developer": "orders/agent/developer"}
    with trial(aliases=aliases) as c, trial(name="other", aliases={"alias/dev": "agent/developer"}) as other:
        c.work.assign("same", "developer", "same")
        other.work.assign("same", "developer", "same")
        sent = c("send", "pm", id="same", to="alias/dev", message="same")
        other("send", "pm", id="same", to="alias/dev", message="same")
        replay = c("send", "pm", id="same", to="agent/developer", message="same")
        check(sent == replay and c("status")["queued"] == 1, "Alias replay created a second delivery")
        roster = c("status")["agents"]
        destinations = {
            "wrongSuite": ("other/agent/developer", "wrong-suite recipient"),
            "unknownAgent": ("agent/unknown", "unregistered recipient"),
            "unknownAlias": ("alias/unknown", "unregistered recipient"),
        }
        errors = {}
        for name, (destination, expected) in destinations.items():
            errors[name] = c("send", "pm", denied=True, id=name, to=destination, message="test")
            check(expected in errors[name], errors[name])
        notices = {row["id"]: row["request"]["to"] for row in c("notices", "pm") if row["action"] == "send"}
        check(notices == {name: destination for name, (destination, _) in destinations.items()},
              "Missing durable rejected routes")
        check(c("status")["agents"] == roster, "Routing created a new identity")
        job = c("receive", "developer")
        check(job["id"] == "same" and job["to"] == "agent/developer" and c("receive", "developer") is None
              and other("status")["queued"] == 1, "Cross-suite dispatch or duplicate delivery")
        result = finish(c, job)
        check(other("receive", "developer")["id"] == "same", "Wrong remote mailbox")
        c("stop")
        grant = json.loads((c.home / "grant.json").read_bytes())
        for key, mapping, expected in (
            ("cycle", {"alias/dev": "alias/loop", "alias/loop": "alias/dev"}, "alias cycle"),
            ("collision", {"agent/developer": "agent/sa"}, "alias collides"),
            ("crossSuiteAlias", {"alias/dev": "other/agent/developer"}, "wrong-suite recipient"),
            ("retarget", {**aliases, "alias/dev": "agent/sa"}, "alias cannot be rebound"),
            ("unknownTarget", {"alias/dev": "agent/unknown"}, "not a registered mailbox"),
        ):
            candidate = write(c.home / "next-grant.json", dict(grant, aliases=mapping))
            errors[key] = c("rebind", denied=True, sha256=candidate)
            check(expected in errors[key], errors[key])
        duplicate = json.dumps({key: value for key, value in grant.items() if key != "aliases"}).removesuffix("}")
        duplicate += ', "aliases": {"alias/dev": "agent/sa", "alias/dev": "agent/developer"}}'
        next_grant = c.home / "next-grant.json"
        next_grant.write_bytes(duplicate.encode())
        errors["duplicateAlias"] = c("rebind", denied=True, sha256=digest(next_grant))
        check("Duplicate JSON key" in errors["duplicateAlias"], "Ambiguous alias grant was accepted")
        check(c("read", "pm", id="same")["state"] == "responded", "Rejected route changed accepted history")
        return dict(errors=errors, local=result, canonical=job["to"], replay=replay, remote=1, notices=notices)


def planned_reboot():
    with trial(start=False) as c:
        source = c.suite / "docs/business/requirements/orders.md"
        intake = c.suite / "docs/business/intake.json"
        source.parent.mkdir(parents=True)

        def reconcile_intake():
            return write(intake, {"schemaVersion": 1, "inputs": [
                dict(path=source.relative_to(c.suite).as_posix(), sha256=digest(source),
                     classification="original-input")]})

        source.write_bytes(b"# Orders\n\nAllow customer placement.\n")
        baseline = reconcile_intake()
        c("start")
        c.publish_ontology()
        working = c.begin("working", "developer")
        send(c, "pending")
        inspection = c("requirements-status", "pm")
        check(inspection["approvedSha256"] == inspection["requirementsSha256"] == baseline,
              "Activation did not bind the original requirement bytes")

        draft = dict(id="maintenance-1", requirementsSha256=baseline)
        wrong_planner = c("plan-reboot", "pm", denied=True, **draft)
        plan = c("plan-reboot", **draft)
        ref = {"rebootPlan": plan["reference"]}
        check(plan["priorState"] == "running" and plan["generation"] == 1 and plan["running"] == ["working"]
              and c("status")["state"] == "paused", "Reboot plan did not durably pause the current execution")
        absent = c("restart", denied=True)
        source.write_bytes(b"# Orders\n\nRequire supervisor approval for placement.\n")
        unindexed = c("restart", denied=True, **ref)
        updated = reconcile_intake()
        unacknowledged = c("restart", denied=True, **ref)
        stale = c("restart", denied=True, requirementsSha256=baseline, **ref)

        c("hold", "auditor", reason="independent review")
        held = c("restart", denied=True, requirementsSha256=updated, **ref)
        c("release", "auditor")
        check(c("status")["state"] == "paused" and c("status")["generation"] == 1,
              "Releasing an audit hold activated the paused host")
        wrong_resumer = c("resume", "pm", denied=True, requirementsSha256=updated, **ref)
        recovered = c("resume", requirementsSha256=updated, **ref)
        status = c("status")
        old_lease = finish(c, working, denied=True)
        check(recovered["generation"] == 2 and c("delivery", "scribe", command="generation")["result"] == 2
              and status["queued"] == 0 and status["blocked"] == 2
              and set(status["agents"].values()) == {"sleeping"}
              and c("read", "pm", id="pending")["reason"] == "requirements changed, reconcile assignment",
              "Changed requirements released an old lease or assignment")
        replay = c("restart", denied=True, **ref)
        check(wrong_planner == wrong_resumer == "requires ceo"
              and absent == replay == "exact pending reboot plan required"
              and unindexed == "reconcile requirements intake with the Product Owner"
              and unacknowledged == stale == "CEO must explicitly acknowledge the current requirements digest"
              and held == "audit hold" and old_lease == "inactive lease", "Wrong reboot safety check")

        c("pause")
        paused = c("plan-reboot", id="maintenance-2", requirementsSha256=updated)
        check(paused["priorState"] == "paused" and c("serve", "supervisor", tool="service")["state"] == "paused",
              "Planned maintenance bypassed an explicit pause")
        unchanged = c("restart", rebootPlan=paused["reference"])
        view = c("requirements-status", "pm")
        check(unchanged["generation"] == 3 and view["approvedSha256"] == updated and view["rebootPlan"] is None
              and c("status")["running"] == c("status")["queued"] == 0, "Unchanged handback woke sleeping workers")
        return dict(plan=plan, recovery=recovered, unchanged=unchanged,
                    denials=[wrong_planner, absent, unindexed, unacknowledged, stale,
                             held, wrong_resumer, old_lease, replay], monitor=monitor_loss(c, "auditor"),
                    gaps=["Observe an installed host reboot, independent service recovery and automatic reactivation of eligible work."])


def run(n):
    if n == 36:
        return dependency_release()
    if n == 33:
        return alias_routing()
    if n == 39:
        return planned_reboot()
    if n == 38:
        return contributor_rehydration()
    p = json.loads(policy.read_bytes())
    limit = p["workerRecoverySeconds"]
    options = {"aliases": {"alias/dev": "agent/legacy-dev", "agent/legacy-dev": "agent/developer"}} if n == 40 else {}
    with trial(concurrency=1 if n == 37 else 2, **options) as c:
        if n == 13:
            send(c, "stalled")
            old = c("receive", "developer")
            claim = dict(id=old["id"], lease=old["lease"])
            check(c("worker-heartbeat", "sa", denied=True, **claim) == "inactive lease",
                  "Another role supplied the worker's heartbeat")
            recent = p["firstNudgeSeconds"] - p["workerHeartbeatSeconds"]
            heartbeat = c("worker-heartbeat", "developer", clock_offset=recent, **claim)
            check(c("recovery-scan", "sa", denied=True) == "requires pm", "Another role could issue a nudge")
            check(c("tick", "supervisor", clock_offset=p["firstNudgeSeconds"])["nudges"] == [],
                  "Supervisor issued a worker nudge")
            for index, threshold in enumerate(("firstNudgeSeconds", "secondNudgeSeconds"), 1):
                delay = p[threshold]
                notice, = c("recovery-scan", "pm", clock_offset=delay)["nudges"]
                check(notice["number"] == index and notice["assignment"] == old["assignment"]["sha256"]
                      and c("recovery-scan", "pm", clock_offset=delay)["nudges"] == [], "Lost or duplicate PM nudge")
            notices = c("read", "developer", id="stalled")["response"]["nudges"]
            check([notice["number"] for notice in notices] == [1, 2], "Worker mailbox missed its nudges")
            expiry = c("serve", "pm", tool="service", clock_offset=limit)
            check(expiry["expired"] == ["stalled"] and finish(c, old, denied=True) == "inactive lease",
                  "Recovery deadline did not fence the stale lease")
            c.work.register("parked", "developer", "Wait for the prerequisite", dependencies={"stalled": 6})
            check(c.work.advance("parked", "Assigned", denied=True), "An incomplete dependency dispatched work")
            waiting = c("recovery-scan", "pm", clock_offset=limit)
            check(not any(waiting.values()), "Known blocked work triggered activation or nudges")
            denied = c("retry", "sa", denied=True, id="stalled", reconciliation="resolved")
            c.work.reassign("stalled")
            c("retry", "pm", id="stalled")
            fresh = c("receive", "developer")
            check(fresh["lease"] != old["lease"], "Reused lease")
            return dict(nudges=notices, heartbeat=heartbeat, expired=expiry["expired"], waiting=waiting,
                        nonPm=denied, retry=finish(c, fresh),
                        gaps=["Exercise wake notifications and worker prompt delivery in the installed harness."])
        if n in (14, 15):
            send(c, "active")
            job = c("receive", "developer")
            denied = c("restart", "supervisor", denied=True)
            alert = monitor_loss(c, "pm" if n == 14 else "auditor")
            blocked = finish(c, job, denied=True)
            check(c("tick", "supervisor")["alerts"] == [] and c("status")["generation"] == 1,
                  "Competing generation or duplicate alert")
            c("release", "auditor")
            generation = c("restart")["generation"]
            stale = finish(c, job, denied=True)
            check(generation == 2 and c("status")["blocked"] == 1
                  and c("delivery", "scribe", command="generation")["result"] == 2,
                  "Restart did not fence active work in the host and journal")
            result = dict(supervisorRestart=denied, alert=alert, held=blocked, stale=stale,
                          generation=generation)
            if n == 14:
                result["overdue"] = audited_pm_progress(p)
                result["gaps"] = ["Exercise actual PM replacement and independent restoration in the installed supervisor."]
            else:
                result["limit"] = due("auditor", limit, "escalate-ceo", "--failed-attempts",
                                      p["maxSupervisorRecoveryAttempts"])
                result["gaps"] = ["An installed supervisor must exercise replacement and independently verify restored auditor coverage."]
            return result
        if n in (23, 24):
            send(c, "first")
            send(c, "second", "sa")
            first, second = c("receive", "developer"), c("receive", "sa")
            check(first["lease"] != second["lease"], "Shared execution token")
            mismatch = finish(c, first, "sa", denied=True)
            competing = c("send", "sa", denied=True, id="extra", to="agent/sa", message="extra")
            send(c, "third")
            c("hold", "auditor", reason="incident")
            before = c("overview")
            check(c("overview") == before and before["hold"] == "incident" and before["queued"] == 1
                  and before["running"] == 0 and before["blocked"] == 2, "Durable state mismatch between processes")
            c("restart", denied=True)
            c("release", "auditor")
            if n == 23:
                # The journal committed the authorized handoff before the runtime recorded it.
                c("stop")
                write(c.home / "handoff.json", dict(suiteId="orders", launch="decision/launch@1",
                                                    expectedGeneration=1))
                check(c("delivery", "scribe", command="activate")["result"] == 2
                      and c("status")["generation"] == 1, "Fault fixture missed the interrupted handoff")
                new = c("start")
            else:
                new = c("restart")
            stale = finish(c, first, denied=True)
            status = c("status")
            check(new["generation"] == 2 and status["blocked"] == 2 and status["agents"].keys() == before["agents"].keys()
                  and status["queued"] == 1 and c("delivery", "scribe", command="generation")["result"] == 2,
                  "Recovered wrong assignment, roster or journal generation")
            check(c("receive", "developer") is None, "Recovered execution used a stale plan approval")
            suspended = c("read", "pm", id="third")["reason"]
            check("journal assignment unavailable" in suspended, "Recovered work escaped the durable generation fence")
            renew_construction(c, "third", "developer")
            check(c("receive", "developer")["id"] == "third", "Reapproved work did not recover")
            return dict(generation=new["generation"], queued=before["queued"], blocked=status["blocked"],
                        mismatch=mismatch, competing=competing, stale=stale, suspended=suspended,
                        audit=c("audit", "auditor"),
                        gaps=["Portable pending effects and ownership reconciliation after total session loss."
                              if n == 23 else "Run with actual suite grants and competing PM credentials."])
        if n == 25:
            count = p["maxWorkerRecoveryAttempts"]
            long_run = c.begin("registered", "developer")
            c("register-operation", "pm", id=long_run["id"], assignment=long_run["assignment"]["sha256"],
              nextCheck=time.time() + 30, progress="observer/operation@1")
            check(c("recovery-scan", "pm")["operationChecks"] == [], "Checked before the registered deadline")
            checks = c("recovery-scan", "pm", clock_offset=31)
            check(checks["operationChecks"] == ["registered"]
                  and c("recovery-scan", "pm", clock_offset=31)["operationChecks"] == [],
                  "Registered check was lost or repeated")
            finish(c, long_run)
            send(c, "failing")
            for attempt in range(count + 1):
                finish(c, c("receive", "developer"), action="fail")
                if attempt != count:
                    c.work.reassign("failing")
                c("retry", "pm", id="failing", denied=attempt == count)
            c("restart")
            exhausted = c("retry", "pm", denied=True, id="failing", reconciliation="reviewed")
            check(exhausted == "recovery exhausted" and c("receive", "developer") is None, "Retried after limit")
            worker = c("recovery-incidents", "pm")["workers"][-1]
            check(len(worker["attempts"]) == count and all("failure" in a for a in worker["attempts"]),
                  "Worker attempt evidence did not survive restart")
            monitor_loss(c, "pm")
            target = "agent/pm"
            for attempt in range(p["maxSupervisorRecoveryAttempts"]):
                request = dict(target=target, id=f"attempt-{attempt}")
                started = c("supervisor-recovery-start", "supervisor", **request)
                check(c("supervisor-recovery-start", "supervisor", **request) == started,
                      "Replayed supervisor attempt consumed budget")
                failure = c("supervisor-recovery-failed", "supervisor", **request,
                            evidence=f"observer/recovery@{attempt + 1}")
            denial = c("supervisor-recovery-start", "supervisor", denied=True, target=target, id="extra")
            check(denial == "supervisor recovery exhausted"
                  and c("overview")["decisions"][-1]["id"] == failure["escalation"]
                  and c("release", "auditor", denied=True, reconciliation="auditor/review@1") ==
                  "CEO decision required for exhausted oversight recovery", "Exhausted recovery did not retain its hold")
            return dict(operationCheck=checks, workerAttempts=worker["attempts"], workerLimit=exhausted,
                        supervisorAttempts=c("recovery-incidents", "supervisor")["oversight"][-1],
                        supervisorLimit=denial)
        if n == 35:
            send(c, "prior")
            prior = c("receive", "developer")
            for item in ("a", "b"):
                c.work.assign(item, "developer", item)
            with ThreadPoolExecutor(3) as pool:
                writes = [pool.submit(send, c, key, lose_reply=True) for key in ("a", "b")]
                finish(c, prior)
                for future in writes:
                    future.result()
                check(c("status")["queued"] == 2, "Lost committed request")
                leases = list(pool.map(lambda _: c("receive", "developer"), range(2)))
            check(sum(bool(job) for job in leases) == 1, "Two active leases for the same worker")
            active = next(job for job in leases if job)
            replay = send(c, active["id"])
            conflict = c("send", "pm", denied=True, id=active["id"], to="agent/developer", message="changed")
            finish(c, active)
            other = c("receive", "developer")
            finish(c, other)
            completed = [c("read", "pm", id=key) for key in ("a", "b")]
            check(replay["state"] == "running" and {active["id"], other["id"]} == {"a", "b"}
                  and all(j["attempts"] == 1 and j["state"] == "responded" for j in completed)
                  and c("status")["queued"] == 0, "Duplicate effect")
            return dict(lostReplies=2, replay=replay, conflict=conflict,
                        gaps=["Lost replies and competing claims do not establish a notification interrupted during sleep."],
                        attempts={j["id"]: j["attempts"] for j in completed})
        if n == 37:
            send(c, "low", priority=1)
            send(c, "high", priority=2)
            send(c, "other", "sa")
            high = c("receive", "developer")
            check(high["id"] == "high" and c("receive", "sa") is None, "Capacity or priority violation")
            finish(c, high)
            other = c("receive", "sa")
            finish(c, other, "sa", "fail")
            c("serve", "pm", tool="service")
            alert = c("overview")["decisions"][-1]
            check(alert["id"] == "blocked-other-1", "Missing blocked-work escalation")
            original = c("read", "pm", id="low")["activation"]
            c("restart")
            check(c("read", "pm", id="low")["activation"] == original, "Restart replaced the activation deadline")
            check(c("receive", "developer", clock_offset=limit) is None, "An overdue activation claimed work")
            missed = c("serve", "pm", tool="service", clock_offset=limit)
            check(missed["activationMisses"] == ["low"], "PM did not observe the missed activation")
            renew_construction(c, "low", "developer")
            latest = c("read", "pm", id="low")
            request = dict(id="low", assignment=latest["assignment"]["sha256"], evidence="observer/activation@1")
            c("activation-failed", "pm", **request)
            c("restart")
            incidents = c("recovery-incidents", "pm")["workers"]
            incident = next(i for i in incidents if i["item"] == "low")
            check(len(incident["attempts"]) == 1 and incident["attempts"][0]["failure"] == "activation failed"
                  and c("receive", "developer") is None, "Failed wake lost its recorded attempt")
            return dict(first=high["id"], freed=other["id"], escalation=alert,
                        deadline=original["due"], missed=missed["activationMisses"], failed=incident)
        if n == 34:
            return sleeping_activation(c, limit)
        check(n == 40, "Unknown lifecycle exercise")
        c.work.assign("obligation", "developer", "obligation")
        c("send", "pm", id="obligation", to="alias/dev", message="obligation")
        job = c("receive", "developer")
        c("stop")
        path, next_path = c.home / "grant.json", c.home / "next-grant.json"
        grant = json.loads(path.read_bytes())
        successor = {**grant, "agents": dict(grant["agents"]), "operators": dict(grant["operators"]), "aliases": {}}
        del successor["agents"]["agent/developer"]
        del successor["operators"]["agent/developer"]
        candidate = write(next_path, successor)
        denial = c("rebind", denied=True, sha256=candidate)
        stale = finish(c, job, denied=True)
        check(c("status")["running"] == 1, "Unreconciled obligation disappeared")
        c("start")
        c("stop")
        check(c("status")["blocked"] == 1, "Restart lost pending obligation")
        unresolved = c("rebind", denied=True, sha256=candidate)
        check("outstanding obligations" in unresolved, "An unreconciled assignment did not block retirement")
        c("start")
        renew_construction(c, "obligation", "developer")
        finish(c, c("receive", "developer"))
        c("stop")
        c("rebind", sha256=candidate)
        next_path.replace(path)
        check("agent/developer" not in c("status")["agents"], "Still registered")
        routes = {address: c("send", "pm", denied=True, id="retired-" + address, to=address, message="test")
                  for address in ("agent/developer", *grant["aliases"])}
        check(set(routes.values()) == {"retired recipient"}, "A retired route accepted work")
        credential = c("receive", "developer", denied=True)
        check(credential == "unknown credential", "Retired worker credential remains usable")
        alias_reuse = write(next_path, dict(successor, aliases={"alias/dev": "agent/sa"}))
        alias_denied = c("rebind", denied=True, sha256=alias_reuse)
        check("retired address" in alias_denied, "Retired alias was registered again")
        registration = write(next_path, grant)
        retired = c("rebind", denied=True, sha256=registration)
        check("retired address" in retired and "agent/developer" not in c("status")["agents"],
              "A retired address was registered again")
        history = c("read", "pm", id="obligation")
        check(history["to"] == "agent/developer" and history["state"] == "responded", "Retirement lost mailbox history")
        return dict(activeTransfer=denial, stale=stale, unresolved=unresolved, reregister=retired,
                    retiredRoutes=routes, retiredAliasReuse=alias_denied, retiredCredential=credential,
                    preserved=history["state"])
