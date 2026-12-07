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
def trial(documents=None, start=True, gate="planned", name="orders", ontology=True, extra_workers=(), **options):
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

        def call(action, role="ceo", denied=False, tool="host", lose_reply=False, clock_offset=0, **payload):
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


def renew_construction(c, item, worker):
    approval = c.work.stage_plan(item, worker)
    check(approval["planSha256"] == c.work.items[item]["scope"]["planSha256"],
          "Recovery changed the approved plan")
    c.work.reassign(item)
    c("retry", "pm", id=item)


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
        check(denial and c("receive", worker) is None, "An incomplete prerequisite released dependent work")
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
        c.queue("dependent", worker)
        release = c("receive", worker)
        check(release["id"] == "dependent", "Completed prerequisite did not release its dependent")
        return dict(denied=denial, unrelated=free["id"], prerequisite=prerequisite,
                    release=finish(c, release, worker),
                    gaps=["Exercise the independent fallback when a wake notification is lost."])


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


def run(n):
    if n == 36:
        return dependency_release()
    if n == 33:
        return alias_routing()
    p = json.loads(policy.read_bytes())
    limit = p["workerRecoverySeconds"]
    options = {"aliases": {"alias/dev": "agent/legacy-dev", "agent/legacy-dev": "agent/developer"}} if n == 40 else {}
    with trial(concurrency=1 if n == 37 else 2, **options) as c:
        if n == 13:
            send(c, "stalled")
            old = c("receive", "developer")
            actions = []
            for index, threshold in enumerate(("firstNudgeSeconds", "secondNudgeSeconds"), 1):
                delay = p[threshold]
                action = due("worker", delay, f"nudge-{index}")
                actions.extend([action, due("worker", delay, "wait", "--last-action", action)])
            actions.extend([due("worker", limit, "recover-worker"), due("worker", limit, "wait", "--parked")])
            finish(c, old, action="fail")
            denied = c("retry", "sa", denied=True, id="stalled", reconciliation="resolved")
            c.work.reassign("stalled")
            c("retry", "pm", id="stalled")
            fresh = c("receive", "developer")
            check(fresh["lease"] != old["lease"], "Reused lease")
            return dict(actions=actions, nonPm=denied, retry=finish(c, fresh),
                        gaps=["Recovery advises nudges but no PM-only nudge delivery or registered wait store."])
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
                result["overdue"] = due("pm", 0, "request-pm-recovery", "--overdue", p["pmRecoverySeconds"])
                result["gaps"] = ["No independent auditor progress alarm or idempotent automatic PM replacement."]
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
        if n in (34, 38):
            send(c, "first")
            old = c("receive", "developer")
            finish(c, old)
            check(c("status")["agents"]["agent/developer"] == "sleeping", "Not sleeping")
            quiet = due("worker", limit + 1, "wait", "--sleeping", "quiet")
            wake = due("worker", limit + 1, "request-activation", "--sleeping", "eligible")
            send(c, "next")
            fresh = c("receive", "developer")
            stale = finish(c, old, denied=True)
            history = c("read", "developer", id="first")
            check(fresh["lease"] != old["lease"] and history["state"] == "responded"
                  and c("receive", "developer") is None, "Repeated activation or lost history")
            result = dict(sleep=quiet, wake=wake, stale=stale, previous=history["state"],
                          current=finish(c, fresh), audit=c("audit", "auditor"))
            if n == 38:
                result["review"] = c("audit", "developer", denied=True)
                result["gaps"] = ["Auditor role isolation alone cannot prove contributor lineage or checkpoint replay."]
            else:
                result["gaps"] = ["Policy elapsed-time input only. No separate durable activation ID or context checkpoint."]
            return result
        if n == 39:
            send(c, "pending")
            c("pause")
            check(c("status")["state"] == "paused", "Pause lost")
            config = c.suite / "framework.json"
            original = config.read_bytes()
            config.write_bytes(original + b" ")
            changed = c("restart", denied=True)
            config.write_bytes(original)
            c("hold", "auditor", reason="review")
            hold = c("restart", denied=True)
            c("release", "auditor")
            c("restart")
            check(c("status")["queued"] == 1, "Lost queued work")
            return dict(changed=changed, hold=hold, monitor=monitor_loss(c, "auditor"),
                        gaps=["No planned OS reboot recovery or binding to changed requirement bytes."])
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
