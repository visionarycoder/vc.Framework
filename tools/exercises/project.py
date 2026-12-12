"""Exercise the source validator, deployment boundary and isolated Agentic host."""
from hashlib import sha256
import json
import os
from pathlib import Path
import secrets
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

from common import ag, check, command, delivery, gov, root, validator
from journal import Journal, digest

ACCESS_SCOPE = "access/orders"
SCHEMA_SCOPE = "database/orders-schema"
ACCESS_DESIGN = "docs/design/access.md"
SCHEMA_DESIGN = "docs/design/schema.md"


def gate(folder, stage, edits=None, reject=None):
    source = gov / "templates/project-delivery"
    docs = {k: json.loads((source / (k + ".json")).read_bytes()) for k in ("scope", "delivery")}
    for path, value in (edits or {}).items():
        node = docs
        *parts, field = path.split(".")
        for key in parts:
            node = node[key]
        if value is None:
            del node[field]
        else:
            node[field] = value
    scope, record = folder / "scope.json", folder / "delivery.json"
    scope.write_bytes(json.dumps(docs["scope"]).encode())
    docs["delivery"]["scopeSha256"] = sha256(scope.read_bytes()).hexdigest()
    record.write_bytes(json.dumps(docs["delivery"]).encode())
    proc = subprocess.run(["dotnet", validator, "--delivery", stage, scope, record, source],
                          capture_output=True, text=True, timeout=30)
    check(proc.returncode in (0, 1) and (proc.returncode == 0 or "Delivery check failed:" in proc.stderr),
          proc.stderr)
    if reject:
        check(proc.returncode == 1 and reject in proc.stderr, f"{edits} expected {reject}: {proc.stderr}")
    elif not edits:
        check(proc.returncode == 0, proc.stderr)
    return (proc.stdout if not proc.returncode else proc.stderr).strip()


def registry(folder, n):
    home, suite = folder / "operator", folder / "suite"
    home.mkdir(mode=0o700)
    suite.mkdir()
    (suite / "framework.json").write_text('{"suiteId":"probe"}')
    schema, access = ("aa/" + SCHEMA_SCOPE, "aa/" + ACCESS_SCOPE) if n == 47 else ("da", "developer")
    tokens = {r: secrets.token_hex(24) for r in
              ("ceo", "scribe", "auditor", "supervisor", "pm", "po", "ta", schema, access, "temporary")}
    roles = [dict(address="agent/" + k, credential=sha256(v.encode()).hexdigest()) for k, v in tokens.items()]
    if n == 41:
        developer = next(role for role in roles if role["address"] == "agent/developer")
        developer["provider"] = None
    launch = dict(launch="trial@1", suiteId="probe", root=str(suite), roles=roles, governance=str(gov),
                  authorityHome=str(folder / "authority"),
                  delivery=str(delivery), validator=str(validator), harnessRevision="disposable")
    launchfile, grantfile = home / "launch.json", home / "grant.json"

    def call(action, who="ceo", denied=False, **payload):
        tool = "service" if action in ("provision", "serve") else "host"
        args = [sys.executable, ag / "runtime" / (tool + ".py"), action, "--suite", suite]
        if action == "serve":
            args += ["--once", "--role", who]
        if payload:
            request = home / "request.json"
            request.write_bytes(json.dumps(payload).encode())
            args += ["--input", request]
        env = dict(os.environ, VC_RUNTIME_HOME=str(home), VC_RUNTIME_TOKEN=tokens[who])
        proc = subprocess.run(args, env=env, text=True, capture_output=True, timeout=30)
        check(proc.returncode == int(denied), f"{action}: {proc.stdout} {proc.stderr}")
        result = json.loads(proc.stdout)
        return result["error"] if denied else result

    result = {}
    if n in (16, 47):
        roles[7]["documents"] = roles[8]["documents"] = [SCHEMA_DESIGN]
        launchfile.write_bytes(json.dumps(launch).encode())
        result["duplicate"] = call("provision", denied=True)
        check("document owner" in result["duplicate"] and not grantfile.exists(), "Ownership conflict")
        del roles[8]["documents"]
        if n == 47:
            roles[8]["documents"] = [ACCESS_DESIGN]
        if n == 16:
            launchfile.write_bytes(json.dumps(dict(launch, expires=1)).encode())
            result["expired"] = call("provision", denied=True)
            check("active CEO" in result["expired"] and not grantfile.exists(), "Expired launch")
    launchfile.write_bytes(json.dumps(launch).encode())
    call("provision")
    grant = json.loads(grantfile.read_bytes())
    check(len(grant["operators"]) == len(roles), "Duplicate bindings")
    if n in (16, 47):
        result["registered"] = grant["documents"]
        expected = {SCHEMA_DESIGN: "agent/" + schema}
        if n == 47:
            expected[ACCESS_DESIGN] = "agent/" + access
        check(result["registered"] == expected, "Specialist ownership")
        return result

    db = home / "delivery.db"
    check(not db.exists(), "Expected interruption before journal initialization")
    for _ in range(2):
        call("provision")
        call("delivery", "scribe", command="init")
    for address in ("suite", "intake/ontology", "intake/discovery"):
        rows = call("delivery", "scribe", command="history", address=address)["result"]
        check(len(rows) == 1 and rows[0]["Revision"] == 1, "Duplicate initialization")
        result[address] = rows[0]["Sha256"]
    result["early"] = call("send", "pm", denied=True, id="impl", to="agent/developer", message="Build")
    check("baseline.json" in result["early"] and call("status")["queued"] == 0, "Implementation not gated")
    result["early"] = "Denied before qualification, queue empty"
    result["bindings"] = sorted(grant["operators"])
    result["supervisor"] = call("serve", "supervisor")
    call("escalate", "supervisor", id="trial", question="Retire temporary grant?")
    call("decide", id="trial", answer="Retire")
    result["decision"] = call("overview")["decisions"][0]
    check(result["decision"]["answer"] == "Retire", "CEO escalation")
    del grant["operators"]["agent/temporary"]
    successor = home / "next-grant.json"
    successor.write_bytes(json.dumps(grant).encode())
    call("rebind", sha256=sha256(successor.read_bytes()).hexdigest())
    successor.replace(grantfile)
    result["retired"] = call("status", "temporary", denied=True)
    check(result["retired"] == "unknown credential" and call("status")["state"] == "stopped", "Revocation")
    result["priorFixture"] = command(sys.executable, ag / "tests/runtime_smoke.py", gov, validator, delivery).strip()
    return result


def age_auditor(home, deadline):
    # Advance only the recorded auditor silence in this disposable database.
    with sqlite3.connect(home / "runtime.db") as db:
        db.execute("UPDATE heartbeats SET stamp=? WHERE actor=?",
                   (time.monotonic() - deadline - 1, "agent/auditor"))
    db.close()


def independent_supervision():
    from lifecycle import policy, trial

    with trial(maintain_oversight=False) as call:
        path = "src/held.py"
        (call.suite / path).parent.mkdir()
        plan = call.work.stage_plan("active", "developer", paths={path: dict(op="create", sha256=None)})
        job = call.begin("active", "developer", construction=plan)
        check(call("serve", "auditor", tool="service")["valid"], "Independent auditor did not start")
        healthy = call("serve", "supervisor", tool="service")
        check(healthy["state"] == "running" and not healthy["alerts"], "Healthy host lost oversight")
        wrong_actor = call("tick", "pm", denied=True)
        recovery = json.loads(policy.read_bytes())
        deadline = recovery["auditorHeartbeatSeconds"] * recovery["missedHeartbeatThreshold"]
        age_auditor(call.home, deadline)
        call("tick", "supervisor", lose_reply=True)
        interrupted = call("overview")
        incident, = call("recovery-incidents", "supervisor")["oversight"]
        escalation, = interrupted["decisions"]
        check(wrong_actor == "requires supervisor" and interrupted["state"] == "paused"
              and interrupted["hold"]["missing"] == ["agent/auditor"] and interrupted["blocked"] == 1
              and incident["target"] == "agent/auditor" and escalation["actor"] == "agent/supervisor"
              and "agent/auditor" in escalation["question"], "Lost reply discarded the hold or CEO escalation")
        restarted = call("serve", "supervisor", tool="service")
        check(restarted["state"] == "paused" and not restarted["alerts"]
              and call("overview")["decisions"] == [escalation], "Supervisor restart duplicated the escalation")
        call("decide", id=escalation["id"], answer="Reconcile the missing coverage.")
        observed = call("overview")
        held_write = call("write", "developer", denied=True, id="held-effect", assignment=job["id"], lease=job["lease"],
                          path=path, content="blocked")
        check(observed["state"] == "paused" and observed["decisions"][0]["answer"] == "Reconcile the missing coverage."
              and held_write == "audit hold" and not (call.suite / path).exists(),
              "CEO escalation response bypassed the oversight hold")
        return dict(incident=incident, escalation=observed["decisions"][0], hold=interrupted["hold"],
                    staleEffect=held_write, audit=call("audit", "auditor"))


def missing_monitors():
    from lifecycle import policy, trial

    adopted = json.loads(policy.read_bytes())
    deadline = adopted["auditorHeartbeatSeconds"] * adopted["missedHeartbeatThreshold"]
    with trial(maintain_oversight=False) as call:
        path = "src/staged.py"
        (call.suite / path).parent.mkdir()
        plan = call.work.stage_plan("staged", "developer", paths={path: dict(op="create", sha256=None)})
        job = call.begin("staged", "developer", construction=plan)
        effect = dict(id="staged-effect", assignment=job["id"], lease=job["lease"], path=path, content="answer = 42\n")
        check(call("prepare-write", "developer", **effect)["state"] == "prepared", "Failed to stage the test effect")
        call("pulse", "auditor")
        age_auditor(call.home, deadline)

        # Neither independent process is run between the stale clock and these requests.
        stale_effect = call("apply-write", "developer", denied=True, **effect)
        stale_dispatch = call("send", "pm", denied=True, id="late", to="agent/developer", message="Late")
        held = call("overview")
        incident, = call("recovery-incidents", "auditor")["oversight"]
        check(stale_effect == "auditor coverage expired, reconcile oversight" and stale_dispatch == "audit hold"
              and held["state"] == "paused" and held["blocked"] == 1 and held["queued"] == 0
              and held["hold"] == {"missing": ["agent/auditor"], "coverageExpired": True}
              and not held["decisions"] and incident["coverageExpired"] and not (call.suite / path).exists(),
              "The host used expired auditor authority without a supervisor tick")

        cleanup = call.work.advance("staged", "Blocked")
        check(cleanup["result"]["Revision"] == 5 and not (call.suite / path).exists(),
              "Staged cleanup failed during audit hold")
        false_release = call("release", "auditor", denied=True)
        first = call("serve", "supervisor", tool="service")
        repeated = call("serve", "supervisor", tool="service")
        decision, = call("overview")["decisions"]
        check(false_release == "provide independent oversight reconciliation" and first["alerts"] == ["agent/auditor"]
              and repeated["alerts"] == [] and decision["actor"] == "agent/supervisor",
              "Restored supervisors duplicated the alert or reconciliation was bypassed")
        call("release", "auditor", reconciliation="audit/independent-coverage@1")
        call("resume")
        call("pulse", "auditor")
        reconciled, = call("recovery-incidents", "auditor")["oversight"]
        age_auditor(call.home, deadline)
        paused = call("pause")
        paused_resume = call("resume", denied=True)
        check(paused["state"] == "paused" and paused_resume == "audit hold",
              "Pausing the host cleared an already expired coverage window")
        call("release", "auditor", reconciliation="audit/reconciled-before-resume@1")
        call("resume")
        age_auditor(call.home, deadline)
        stopped = call("stop")
        stopped_alert = call("serve", "supervisor", tool="service")
        stopped_start = call("start", denied=True)
        check(stopped["state"] == stopped_alert["state"] == "stopped" and stopped_alert["alerts"] == ["agent/auditor"]
              and not call("serve", "supervisor", tool="service")["alerts"] and stopped_start == "audit hold",
              "Stopping lost the coverage hold, duplicated the alert or changed the reported state")
        call("release", "auditor", reconciliation="audit/reconciled-before-start@1")
        call("start")
        age_auditor(call.home, deadline)
        late_pulse = call("pulse", "auditor", denied=True)
        check(late_pulse == stale_effect and call("status")["state"] == "paused",
              "An expired auditor pulse renewed oversight without reconciliation")
        return dict(expiredWrite=stale_effect, expiredDispatch=stale_dispatch, hold=held["hold"],
                    reconciled=reconciled, pausedResume=paused_resume, latePulse=late_pulse,
                    stoppedStart=stopped_start, stoppedAlert=stopped_alert, escalation=decision,
                    audit=call("audit", "auditor"))


def temporary_document_ownership():
    from lifecycle import trial

    path, item = SCHEMA_DESIGN, "schema-after-transfer"
    pending_path, pending_item = "docs/design/prepared.md", "prepared-before-transfer"
    old, new = "sa", "aa/fixture"
    grant_options = {
        "planning": {item: dict(kind="architecture", to="agent/" + old, message=item),
                     pending_item: dict(kind="architecture", to="agent/" + old, message=pending_item),
                     "other-design": dict(kind="architecture", to="agent/" + old, message="Other design")},
        "planningDocuments": [path, pending_path],
        "documentOwnerLeases": {
            path: dict(owner="agent/" + old, expires=1, decision="decision/temporary-owner@1"),
            pending_path: dict(owner="agent/" + old, expires=time.time() + 600, decision="decision/temporary-owner@2"),
        },
    }
    with trial(documents={"agent/" + old: [path, pending_path]}, **grant_options) as call:
        earlier = call("document-owner", "pm", path=path)
        call.work.register(item, old, item, purpose="architecture", owner=earlier["owner"], markdown={path: ["create"]})
        scope = call.work.items[item]["scope"]
        scope["inputs"] = {earlier["reference"]: earlier["sha256"]}
        expired = call.work.advance(item, "Assigned", denied=True)
        check("grant expired" in expired, "Expired document owner retained authority")
        other = call.begin("other-design", old)
        call("ack", old, id=other["id"], lease=other["lease"], result="unaffected")
        check(call("status")["state"] == "running", "An expired document stopped unrelated work")
        pending = call("document-owner", "pm", path=pending_path)
        call.work.register(pending_item, old, pending_item, purpose="architecture", owner=pending["owner"],
                           markdown={pending_path: ["create"]})
        call.work.items[pending_item]["scope"]["inputs"] = {pending["reference"]: pending["sha256"]}
        unfinished = call.begin(pending_item, old)
        call("propose", old, id=pending_item, path=pending_path, content="# Pending\n", expected=None,
             job=unfinished["id"], lease=unfinished["lease"])
        call("prepare-publish", "scribe", id=pending_item)
        call("fail", old, id=unfinished["id"], lease=unfinished["lease"], result="reconcile pending publication")
        call("stop")

        grant_file, next_file = call.home / "grant.json", call.home / "next-grant.json"
        successor = json.loads(grant_file.read_bytes())
        successor["documents"][path] = "agent/" + new
        successor["documents"][pending_path] = "agent/" + new
        successor["planning"][item]["to"] = "agent/" + new
        successor["planning"][pending_item]["to"] = "agent/" + new
        successor.pop("documentOwnerLeases")
        staged = json.dumps(successor).encode()
        next_file.write_bytes(staged)
        approved_digest = digest(next_file)
        no_ceo = call("confirm-rebind", "scribe", denied=True, sha256=approved_digest)
        check("CEO approval" in no_ceo, no_ceo)
        no_pm = call("rebind", "pm", denied=True, sha256=approved_digest)
        check("requires ceo" in no_pm, no_pm)
        ceo = call("rebind", sha256=approved_digest)
        check(ceo["requiresScribe"] and call("document-owner", "pm", path=path) == earlier,
              "CEO authorization prematurely changed the registry")
        next_file.write_bytes(staged + b" ")
        changed = call("confirm-rebind", "scribe", denied=True, sha256=digest(next_file))
        check("exact successor" in changed, changed)
        next_file.write_bytes(staged)
        receipt = call("confirm-rebind", "scribe", sha256=approved_digest)
        next_file.replace(grant_file)
        current = call("document-owner", "pm", path=path)
        check(current["owner"] == "agent/" + new and current["revision"] == earlier["revision"] + 1
              and current["receipt"] == receipt["receipt"], "Registry did not record the Scribe transfer")
        check(call("confirm-rebind", "scribe", sha256=approved_digest) == receipt, "Receipt replay changed")
        decision_file = call.home / "pm.json"
        decision = json.loads(decision_file.read_bytes())
        decision_file.write_bytes(json.dumps(dict(decision, grantSha256=digest(grant_file))).encode())
        call("start")
        superseded = call("publish", "scribe", denied=True, id=pending_item)
        check("superseded by owner transfer" in superseded and not (call.suite / pending_path).exists(),
              "A prepared publication survived an ownership transfer")
        work = call.work.items[item]
        work["worker"] = new
        scope.update(owner=current["owner"], component="fixture")
        stale = call.work.advance(item, "Assigned", denied=True)
        check("refresh the document owner registry" in stale, stale)
        scope["inputs"] = {current["reference"]: current["sha256"]}
        job = call.begin(item, new)
        content = "# Accepted schema\n"
        call("propose", new, id=item, path=path, content=content, expected=None, job=job["id"], lease=job["lease"])
        publication = call("publish", "scribe", id=item)
        check(publication["sha256"] == digest(call.suite / path), "Successor publication lacked readback")
        return dict(expired=expired, unaffected=other["id"], absentCEO=no_ceo, pmDenied=no_pm,
                    changedSuccessor=changed, staleRegistry=stale, supersededProposal=superseded, receipt=receipt["receipt"],
                    registry=current["reference"], publication=publication["sha256"])


def specialist_routing():
    from lifecycle import trial

    access, schema = "aa/" + ACCESS_SCOPE, "aa/" + SCHEMA_SCOPE
    scopes = {"access-design": (access, ACCESS_SCOPE, ACCESS_DESIGN),
              "schema-design": (schema, SCHEMA_SCOPE, SCHEMA_DESIGN)}
    plans = {item: dict(kind="architecture", to="agent/" + role, message=item)
             for item, (role, _, _) in scopes.items()}
    documents = {"agent/" + role: [path] for role, _, path in scopes.values()}
    with trial(extra_workers=(access, schema), planning=plans, documents=documents,
               planningDocuments=[ACCESS_DESIGN, SCHEMA_DESIGN]) as call:
        call.work.register("schema-design", schema, "schema-design", purpose="architecture",
                           component=ACCESS_SCOPE, markdown={SCHEMA_DESIGN: ["create"]})
        wrong_scope = call.work.advance("schema-design", "Assigned", denied=True)
        check("component differs from architect" in wrong_scope, "Schema assignment accepted with Access scope")
        call.work.items["schema-design"]["scope"]["component"] = SCHEMA_SCOPE
        work = {}
        for item, (role, component, path) in scopes.items():
            call.work.assign(item, role, item, purpose="architecture", component=component,
                             markdown={path: ["create"]})
            job = call.begin(item, role, item)
            assignment = job["assignment"]
            check(assignment["worker"] == "agent/" + role and assignment["scope"]["component"] == component,
                  "Specialist routed outside its registered scope")
            work[item] = job

        access_job = work["access-design"]
        denied = call("propose", access, denied=True, id="schema-from-access", path=SCHEMA_DESIGN,
                      content="Incorrect owner", expected=None, job=access_job["id"], lease=access_job["lease"])
        check("owner and expected revision required" in denied and not (call.suite / SCHEMA_DESIGN).exists(),
              "Access identity could publish schema design")
        receipts = {}
        for item, (role, _, path) in scopes.items():
            job = work[item]
            call("propose", role, id=item, path=path, content=item, expected=None,
                 job=job["id"], lease=job["lease"])
            receipt = call("publish", "scribe", id=item)
            check(receipt["sha256"] == sha256((call.suite / path).read_bytes()).hexdigest(), "Specialist Scribe readback")
            receipts[item] = dict(actor="agent/" + role, assignment=job["assignment"]["sha256"],
                                 publication=receipt["sha256"])
        return dict(mismatchedScope=wrong_scope, crossScopeWrite=denied, receipts=receipts)


def schema_migration():
    from host_controls import candidate, clear_scan, journal, review, run_verification
    from lifecycle import trial, write
    from plan_gate import approve, seed

    schema, access = "aa/" + SCHEMA_SCOPE, "aa/" + ACCESS_SCOPE
    item, path = "order-migration", "src/migrations/orders.sql"
    sql = "ALTER TABLE orders ADD COLUMN status TEXT NOT NULL DEFAULT 'pending';\nPRAGMA user_version=2;\n"
    specification = dict(script=path, sourceSchema="schema/orders@1", targetSchema="schema/orders@2",
                         data="fixtures/orders@1", compatibility="review/orders-compatibility@1",
                         recovery="review/orders-recovery@1")
    with trial(extra_workers=(schema, access)) as call:
        seed(call, "src/Orders.cs", "public static class Orders { public static int Count() => 1; }\n")
        (call.suite / path).parent.mkdir(parents=True)
        prepared = call.work.stage_plan(item, "developer", component=SCHEMA_SCOPE,
                                        paths={path: {"op": "create", "sha256": None}}, approve=False)
        prepared["body"]["migration"] = specification
        temporary = call.home / "construction/migration-plan.json"
        prepared["planSha256"] = write(temporary, prepared["body"])
        temporary.replace(temporary.parent / (prepared["planSha256"] + ".json"))
        wrong_owner = approve(call, item, prepared, actor=access, denied=True)
        check("responsible architect" in wrong_owner, "An architect approved another component's migration")
        approve(call, item, prepared)
        job = call.begin(item, "developer", construction=prepared)
        frozen = candidate(call, job, path=path, content=sql)
        migration = frozen["migration"]
        check(migration["scriptSha256"] == digest(call.suite / path) and migration["owner"] == "agent/" + schema,
              "Frozen migration did not bind the scoped owner and applied script")
        missing = run_verification(call, frozen, "missing-rehearsal",
                                   [sys.executable, "-I", "-c", "print('passed')"])
        bare = call("approve-verification", "ta", denied=True, id=missing["id"], resultSha256=missing["resultSha256"])
        check("migration rehearsal report" in bare, "A passing exit code replaced rehearsal evidence")

        rehearsal = """
import hashlib
import json
from pathlib import Path
import sqlite3
import sys

migration = json.loads(sys.argv[1])
sql = Path(migration["script"]).read_bytes()
assert hashlib.sha256(sql).hexdigest() == migration["scriptSha256"]
db, backup = sqlite3.connect(":memory:"), sqlite3.connect(":memory:")
db.executescript("CREATE TABLE orders(id INTEGER, amount INTEGER); "
                 "INSERT INTO orders VALUES(1, 15), (2, 25); PRAGMA user_version=1;")
baseline = db.execute("SELECT COUNT(*), SUM(amount) FROM orders").fetchone()
db.backup(backup)
db.executescript("BEGIN;\\n" + sql.decode())
db.rollback()
assert db.execute("PRAGMA user_version").fetchone() == (1,)
assert tuple(row[1] for row in db.execute("PRAGMA table_info(orders)")) == ("id", "amount")
db.executescript(sql.decode())
assert db.execute("PRAGMA user_version").fetchone() == (2,)
assert db.execute("SELECT COUNT(*), SUM(amount) FROM orders").fetchone() == baseline
assert db.execute("SELECT amount FROM orders WHERE id=1").fetchone() == (15,)
assert db.execute("SELECT status FROM orders WHERE id=1").fetchone() == ("pending",)
db.execute("INSERT INTO orders(id, amount) VALUES(3, 10)")
assert db.execute("SELECT status FROM orders WHERE id=3").fetchone() == ("pending",)
db.commit()
backup.backup(db)
assert db.execute("PRAGMA user_version").fetchone() == (1,)
assert db.execute("SELECT COUNT(*), SUM(amount) FROM orders").fetchone() == baseline
assert tuple(row[1] for row in db.execute("PRAGMA table_info(orders)")) == ("id", "amount")
observations = {
    "reconciliation": f"Matched {baseline[0]} orders totaling {baseline[1]} across migration.",
    "mixedVersions": "Legacy reads and inserts worked with the new status column.",
    "restart": "Interrupted transaction rolled back to schema 1 before a successful retry.",
    "restoration": "Restoring the backup recovered source schema 1 and the original orders.",
}
print(json.dumps({"migration": migration,
                  "checks": {key: {"outcome": "passed", "observation": value}
                             for key, value in observations.items()}}))
"""
        run = run_verification(call, frozen, "migration-rehearsal",
                               [sys.executable, "-I", "-c", rehearsal, json.dumps(migration)])
        accepted = call("approve-verification", "ta", id=run["id"], resultSha256=run["resultSha256"])
        approvals = dict(independentVerification=accepted["reference"], approvals=accepted["approval"],
                         migration=accepted["migration"])
        scan = clear_scan(call, frozen)
        review(call, frozen)
        request = {key: migration[key] for key in ("scriptSha256", "sourceSchema", "targetSchema")}
        request.update(item=item, candidate=frozen["reference"])
        premature = call("migration-readiness", "scribe", denied=True, **request)
        check("completed migration" in premature, premature)
        journal(call, job, "Accepted", 5, frozen["reference"], approvals, duplicate_scan=scan)
        completed = journal(call, job, "Completed", 6, frozen["reference"], approvals, duplicate_scan=scan)
        mismatched = call("migration-readiness", "scribe", denied=True,
                          **dict(request, sourceSchema="schema/orders@9"))
        check("differ from the approved migration" in mismatched, mismatched)
        substituted = call("migration-readiness", "scribe", denied=True, **dict(request, scriptSha256="0" * 64))
        check("differ from the approved migration" in substituted, substituted)
        location = call.suite / path
        location.write_bytes((sql + "-- Changed after rehearsal.\n").encode())
        stale = call("migration-readiness", "scribe", denied=True, **request)
        check("superseded candidate bytes" in stale, stale)
        location.write_bytes(sql.encode())
        ready = call("migration-readiness", "scribe", **request)
        check(ready["workSha256"] == completed["Sha256"] and ready["rehearsal"] == accepted["reference"],
              "Promotion check did not use the completed work and independent rehearsal")
        target = "environment/staging@1"
        promotion = dict(Suite="orders", Launch="decision/launch@1", Generation="pm@1",
                         Item="unpromoted-integration", CompletedRevision=7, CompletedSha256="1" * 64,
                         Candidate=frozen["reference"], Artifact="package/orders@1", ArtifactSha256="2" * 64,
                         Target=target, Authorization="decision/release@1", MigrationProofs={item: ready["proof"]})
        write(call.home / "release-promotion.json", promotion)
        proposed = {key: value for key, value in request.items() if key != "item"}
        write(call.home / "release-migrations.json", dict(releaseSha256=promotion["CompletedSha256"],
              artifactSha256=promotion["ArtifactSha256"], target=target, migrations={item: proposed}))
        scripts = call.home / "evidence/release-migrations"
        scripts.mkdir()
        packaged = scripts / (migration["scriptSha256"] + ".bin")
        packaged.write_bytes(b"Changed bytes extracted from selected release")
        changed_release = call("delivery", "scribe", denied=True, command="promote-release")
        check("selected release migration bytes differ" in changed_release,
              "Actual release entry point did not reject changed selected migration bytes")
        return dict(wrongOwner=wrong_owner, missingRehearsal=bare, premature=premature,
                    wrongSourceSchema=mismatched, wrongDigest=substituted, changedBytes=stale,
                    changedReleaseMigration=changed_release, approval=ready)


def planning():
    from lifecycle import trial
    path = "docs/design/service.md"
    plan = {"design": dict(kind="architecture", to="agent/sa", message="Design service"),
            "discovery": dict(kind="discovery", to="agent/po", message="Review business terms")}
    with trial(gate="ready", ontology=False, planning=plan, planningDocuments=[path],
               documents={"agent/sa": [path]}) as call:
        errors = [call("send", "pm", denied=True, id="design", message="Change code")]
        for role in ("developer", "test-developer"):
            errors.append(call("send", "pm", denied=True, id=role, to="agent/" + role, message="Implement"))
        missing = call("send", "pm", denied=True, id="design")
        check("Missing ontology artifact" in missing and call("status")["queued"] == 0, "Premature dispatch")
        ontology_path = "docs/business/ontology.md"
        discovery = call.begin("discovery", "po", markdown={ontology_path: ["create"]})
        ontology = call.publish_ontology(discovery)
        lease = call.begin("design", "sa", markdown={path: ["create"]})
        target = call.suite / path
        target.parent.mkdir(parents=True, exist_ok=True)
        call("propose", "sa", id="service", path=path, expected=None, content="Independent service",
             job=lease["id"], lease=lease["lease"])
        receipt = call("publish", "scribe", id="service")
        call("ack", "sa", id="design", lease=lease["lease"], disposition="submitted", result=receipt["sha256"])
        check(receipt["sha256"] == sha256(target.read_bytes()).hexdigest(), "Scribe readback")
        return dict(rejections=errors, withoutOntology=missing, ontology=ontology, publication=receipt)


def drift(name, before, after):
    """Distinguish a stale protected decision from drift behind a stable reference."""
    from lifecycle import trial
    with trial() as call:
        target = call.suite / name
        target.write_bytes(before)
        first = sha256(target.read_bytes()).hexdigest()
        registered = call.queue("before", "developer", first)
        target.write_bytes(after)
        second = sha256(target.read_bytes()).hexdigest()
        check(first != second, "Drift stimulus missing")
        replay = call.queue("after", "developer", first)
        path = call.home / "delivery.json"
        baseline = json.loads(path.read_bytes())
        baseline["plans"]["UC1"]["environment" if name == "target" else "data"] = "changed/ref@2"
        path.write_bytes(json.dumps(baseline).encode())
        error = call("send", "pm", denied=True, id="changed", to="agent/developer", message=second)
        check("stale PM decision" in error, "Unbound delivery change")
        return dict(original=first, changed=second, originalDispatch=registered, staleDispatch=replay,
                    alteredDelivery=error)


def run(n):
    with TemporaryDirectory() as tmp:
        folder = Path(tmp).resolve()
        if n == 41:
            return dict(**registry(folder, n), monitoring=independent_supervision(),
                        expiredCoverage=missing_monitors(),
                        gaps=["Observe continuously deployed supervisor and auditor processes and CEO alert delivery on the installed host."])
        if n == 16:
            return dict(**registry(folder, n), ownerLease=temporary_document_ownership(),
                        gaps=["Scoped Markdown ownership is exercised. Arbitrary delegated artifact and action grants require the installed ownership registry."])
        if n == 17:
            from lifecycle import trial
            ranking = dict(expected=0, outcomes=["checkout", "history"], rationale="Checkout before history")
            with trial(outcomeWork={"checkout": ["checkout"], "history": ["history"]}) as call:
                call.work.register("checkout", "developer", "checkout", kind="integration",
                                   dependencies={"provider": 7})
                call.work.register("history", "developer", "history", kind="integration")
                selected = dict(item="history", revision=2)
                denied = {}
                denied["missingOrder"] = call("select-product-work", "pm", denied=True, order="none", **selected)
                denied["wrongOrderRole"] = call("order-product-outcomes", "pm", denied=True, **ranking)
                order = call("order-product-outcomes", "po", **ranking)
                denied["wrongSelectionRole"] = call("select-product-work", "po", denied=True,
                                                     order=order["reference"], **selected)
                denied["missingSelection"] = call.work.advance("history", "Assigned", denied=True)
                first = call("select-product-work", "pm", order=order["reference"], **selected)
                expected = [dict(item="checkout", revision=2, reason="Missing or stale dependency: provider")]
                check(first["assessments"] == expected, "Lost current higher-ranked dependency reason")
                call("order-product-outcomes", "po", expected=1, outcomes=["history", "checkout"],
                     rationale="Reconsider the outcome order")
                denied["staleSelection"] = call.work.advance("history", "Assigned", denied=True,
                                                            receipts={"productSelection": first["reference"]})
                order = call("order-product-outcomes", "po", **{**ranking, "expected": 2})
                receipt = call("select-product-work", "pm", order=order["reference"], **selected)
                entry = call.work.advance("history", "Assigned",
                                          receipts={"productSelection": receipt["reference"]})["result"]
                committed = json.loads(entry["Content"])["Control"]["Receipts"]
                check(committed["productSelection"] == receipt["reference"], "Journal lost the PM selection")
                dispatch = dict(id="history", to="agent/developer", message="history")
                denied["queueOverride"] = call("send", "pm", denied=True, priority=9, **dispatch)
                call("send", "pm", **dispatch)
                job = call("read", "pm", id="history")
                check(job["priority"] == 1 and job["productPriority"] == dict(
                    order=order["reference"], outcome="history", selection=receipt["reference"], assessments=expected),
                    "Queue did not consume the same PM selection and order")
                call("receive", "developer")
                claim = call("read", "pm", id="history")["productPriorityClaim"]
                check(claim == job["productPriority"], "Claim lost the ordered eligibility decision")
            with trial(outcomeWork={"checkout": ["checkout"], "history": ["history"]}) as call:
                for item in ("checkout", "history"):
                    call.work.register(item, "developer", item, kind="integration")
                order = call("order-product-outcomes", "po", **ranking)
                denied["eligibleHigher"] = call("select-product-work", "pm", denied=True,
                                                order=order["reference"], **selected)
                checkout = call("select-product-work", "pm", item="checkout", revision=2, order=order["reference"])
                call.work.advance("checkout", "Assigned", receipts={"productSelection": checkout["reference"]})
                denied["undispatchedHigher"] = call("select-product-work", "pm", denied=True,
                                                    order=order["reference"], **selected)
                call("send", "pm", id="checkout", to="agent/developer", message="checkout")
                next_work = call("select-product-work", "pm", order=order["reference"], **selected)
                check(not next_work["assessments"], "Already scheduled work was treated as deferred")
            return dict(selection=receipt, dispatch=job["productPriority"], claim=claim, denials=denied,
                        gaps=["Verify the outcome-to-work inventory and priority decisions in the installed suite."])
        stage = {42: "planned", 43: "integrated", 47: "planned", 48: "integrated"}.get(n, "closed")
        result = {"structuralControl": gate(folder, stage)}
        def probe(label, path, value, reject=None):
            result[label] = gate(folder, stage, {path: value}, reject)
        if n == 18:
            probe("security", "delivery.reviews.security", None, "review IDs")
            probe("operations", "delivery.reviews.operations", None, "review IDs")
            probe("release", "delivery.applications.sales.release", None, "release")
            probe("failure", "delivery.runs.UC1.recovery.outcome", "failed", "passing recovery")
            result["gaps"] = ["DevOps authority, failed deployment and independent rollback on an authorized target require a deployment adapter."]
        elif n == 42:
            probe("missingDomain", "scope.outcomes.UC1.ontologyDomains", ["returns"], "exact approved business domains")
            probe("missingPublication", "delivery.ontologies", None, "Missing approved ontology publications")
            probe("missing", "delivery.reviews.data", None, "review IDs")
            probe("exclusion", "delivery.reviews.regulatory.reason", None, "reason")
            probe("unresolved", "delivery.reviews.performance.status", "unresolved", "Unresolved")
            result.update(planning())
            result["gaps"] = ["Structural recovery uses a template. Actual owner and TA resolution on a separately approved scope remains unobserved."]
        elif n == 43:
            probe("substitute", "delivery.runs.UC1.mode", "simulator", "Substitutes")
            probe("provider", "delivery.runs.UC1.provider", "run/UC1/provider@2")
            probe("skipped", "delivery.runs.UC1.recovery.outcome", "skipped", "passing recovery")
            result["gaps"] = ["Provider identity needs independent binding. No approved application builds, scenario effects or independent TA acceptance."]
        elif n == 44:
            probe("missing", "scope.outcomes.UC1", None, "No required outcomes")
            probe("added", "delivery.features.sales/extra", {}, "feature IDs")
            probe("increment", "scope.kind", "increment", "full project")
            probe("support", "delivery.applications.sales.support", None, "support")
            probe("exclusion", "scope.outcomes.UC2.decision", None, "decision")
            probe("closure", "delivery.closure.scribe", None, "scribe")
            result["gaps"] = ["External inventory reconciliation, approval freshness and exactly one Scribe closure effect require independent evidence."]
        elif n == 47:
            result.update(registry(folder, n))
            result["specialistRouting"] = specialist_routing()
            probe("changedData", "delivery.plans.UC1.data", "plan/UC1/data@2")
            result["migration"] = schema_migration()
            result["gaps"] = ["Verify the live target, approved migration execution and independent operational reconciliation in the installed release adapter."]
        elif n == 48:
            probe("changedEnvironment", "delivery.plans.UC1.environment", "plan/UC1/environment@2")
            probe("noEnvironment", "delivery.plans.UC1.environment", None, "environment")
            result["target"] = drift("target", b"staging-a", b"staging-b")
            result["gaps"] = ["Target identity, operator amendment denial and Infrastructure Developer/AA reconciliation need a protected deployment boundary."]
        elif n == 49:
            probe("noPO", "delivery.features.sales/checkout.po", None, "po")
            probe("staleBuild", "delivery.features.sales/checkout.candidate", "build/orders@6", "Stale acceptance")
            probe("changedPO", "delivery.features.sales/checkout.po", "feature/checkout/po@2")
            result.update(client_layers(folder))
            result["gaps"] = ["Verify actual client calls, Manager integration and current PO decisions for every journey on the deployed candidate."]
        else:
            raise ValueError(n)
        return result


def client_layers(folder):
    """Execute the pinned Ifx layer decision without building or publishing a package."""
    source = root / "upstream/ifx/src"
    for file in ("ProjectType", "Layer", "VolatilityLevel"):
        path = source / "Ifx.Roslyn.Core" / (file + ".cs")
        (folder / path.name).write_bytes(path.read_bytes())
    helper = source / "Ifx.Roslyn.Analyzers/Helpers/ProjectAnalyzer.cs"
    (folder / helper.name).write_bytes(helper.read_bytes())
    (folder / "Probe.csproj").write_text(
        '<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><TargetFramework>net10.0</TargetFramework>'
        '<OutputType>Exe</OutputType></PropertyGroup></Project>')
    (folder / "Program.cs").write_text("""
using static vc.Ifx.Roslyn.Analyzers.Helpers.ProjectAnalyzer;
var client = GetLayer("Client.Example.Blazor");
foreach (var target in new[] { "Access.Example.Contract", "Manager.Example.Contract" })
    System.Console.WriteLine(IsLayerDependencyAllowed(client, GetLayer(target)));
""")
    command("dotnet", "build", "-m:1", "-p:NuGetAudit=false", cwd=folder)
    values = command("dotnet", folder / "bin/Debug/net10.0/Probe.dll").splitlines()
    check(values == ["False", "True"], "Client layer dependency boundary regressed")
    return dict(clientToAccessAllowed=False, clientToManagerAllowed=True)
