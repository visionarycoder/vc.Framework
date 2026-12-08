"""Disposable exercises through the pinned Scribe, portable checker and runtime."""
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4

from common import ag, gov, delivery, check, command


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def interrupt_receipt(arguments):
    """Stop a disposable reply relay after a real effect and before it forwards a receipt."""
    relay = """
import subprocess
import sys
result = subprocess.run(sys.argv[1:], capture_output=True, timeout=30, check=True)
print("persisted", file=sys.stderr, flush=True)
sys.stdin.buffer.read(1)
sys.stdout.buffer.write(result.stdout)
"""
    with subprocess.Popen([sys.executable, "-I", "-c", relay, *map(str, arguments)],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as process:
        try:
            marker = process.stderr.readline()
        finally:
            process.kill()
        output, errors = process.communicate(timeout=5)
        check(marker == b"persisted\n" or marker == b"persisted\r\n",
              f"Receipt relay did not reach its persisted boundary: {marker!r} {errors!r}")
        check(not output and process.returncode != 0, "Interrupted relay delivered a receipt")


class Journal:
    identity = ("orders", "decision/launch@1")
    states = ("Requested", "Defined", "Assigned", "In Progress", "Ready for Review", "Accepted", "Completed")

    def __init__(self, home):
        self.db = Path(home) / "delivery.db"
        self.evidence = self.db.parent / "evidence"
        self.evidence.mkdir()
        for source in ("project-delivery/scope.json", "project-delivery/delivery.json",
                       "logical-software-integrity/change-set.lsi.json"):
            path = gov / "templates" / source
            (self.evidence / path.name).write_bytes(path.read_bytes())
        ontology = Path("docs/business/ontology.md")
        (self.evidence / ontology).parent.mkdir(parents=True)
        (self.evidence / ontology).write_bytes((gov / "templates/project-delivery" / ontology).read_bytes())
        self.call("init", *self.identity)
        self.call("activate", *self.identity, 0)

    def call(self, action, *args, reject=None, interrupted=False):
        arguments = ["dotnet", delivery, action, self.db, *map(str, args)]
        if interrupted:
            return interrupt_receipt(arguments)
        proc = subprocess.run(arguments, capture_output=True, text=True, timeout=30)
        if reject is not None:
            check(proc.returncode == 1 and reject in proc.stderr, f"Expected {reject}: {proc.stderr} {proc.stdout}")
            return proc.stderr.strip()
        check(proc.returncode == 0, proc.stderr)
        return json.loads(proc.stdout) if proc.stdout.strip() else None

    def advance(self, item, revision, target, *, reject=None, omit=None, execution="run1",
                candidate="build@1", kind="contract", dependencies=None, worker=False,
                generation=1, request=None, held=False, scope=None, artifact=None,
                publication=None, publications=None, release_artifact=None, interrupted=False):
        change = dict(Item=item, Kind=kind, Target=target, Expected=revision,
                      RequestId=request or f"{item}-{revision}", Actor="developer" if worker else "manager",
                      Execution=execution, Generation=f"pm@{generation}", Dependencies=dependencies or {})
        keys = ("observation request scope criteria owners assignment reviewerList dependencies plan confirmation authority "
                "diff lineage approvals independentVerification reconciliation resolution revocation reason "
                "invalidation planned publication lsi integrated")
        receipts = {key: key + "@1" for key in keys.split()}
        receipts.update(candidate=candidate, generation=change["Generation"])
        if publication is not None:
            receipts["publication"] = publication
        receipts.pop(omit, None)
        with TemporaryDirectory(dir=self.db.parent) as tmp:
            action, control = Path(tmp) / "request.json", Path(tmp) / "control.json"
            action.write_bytes(json.dumps(change).encode())
            control.write_bytes(json.dumps(dict(Suite=self.identity[0], Launch=self.identity[1],
                Generation=change["Generation"], Manager="manager", Item=item, Kind=kind, Worker="developer",
                Execution=execution, RequestHash=digest(action), Held=held, Receipts=receipts,
                Assignment=scope, ContractPublications=publications,
                ContractArtifact=artifact if target in ("Accepted", "Completed") else None,
                ReleaseArtifact=release_artifact if target in ("Accepted", "Completed") else None,
                Digests={p.name: digest(p) for p in self.evidence.iterdir() if p.is_file()})).encode())
            result = self.call("advance", action, control, self.evidence, reject=reject, interrupted=interrupted)
            return digest(action) if interrupted else result

    def progress(self, item, count, **kwargs):
        for rev, state in enumerate(self.states[:count]):
            result = self.advance(item, rev, state, worker=rev in (3, 4), **kwargs)
        return result

    def publish_contract(self, producer, contents, *, reject=None, **overrides):
        item = producer["Address"].removeprefix("work/")
        artifact = json.loads(producer["Content"])["Control"]["ContractArtifact"]
        observation = dict(Suite=self.identity[0], Launch=self.identity[1], Generation="pm@1",
                           Producer=item, ProducerRevision=producer["Revision"], ProducerSha256=producer["Sha256"],
                           Retrieval="local/" + artifact["Artifact"], PublishGrant="decision/build-grant@1",
                           Readback=f"readback/{item}@1")
        observation.update(overrides)
        with TemporaryDirectory(dir=self.db.parent) as tmp:
            path = Path(tmp)
            (path / "observation.json").write_bytes(json.dumps(observation).encode())
            (path / "artifact.bin").write_bytes(contents)
            return self.call("publish-contract", path / "observation.json", path / "artifact.bin", reject=reject)


def contract_artifact(component, contents, revision=1):
    return dict(Owner="agent/aa/" + component, Approval="approvals@1", Verification="independentVerification@1",
                Artifact=f"package/{component}@{revision}", Version=f"{revision}.0.0",
                SourceRevision=f"source/{component}@{revision}", Sha256=sha256(contents).hexdigest())


def bind_contracts(primary, *required):
    dependencies, publications, inputs = {}, {}, {}
    for record in (primary, *required):
        proof = json.loads(record["Content"])
        observer, artifact = proof["Observation"], proof["Artifact"]
        item = observer["Producer"]
        dependencies[item] = observer["ProducerRevision"]
        publications[item] = f"{record['Address']}@{record['Revision']}"
        inputs[artifact["Artifact"]] = artifact["Sha256"]
    owner = json.loads(primary["Content"])["Artifact"]["Owner"]
    return dict(kind="service", dependencies=dependencies, publications=publications,
                publication=f"{primary['Address']}@{primary['Revision']}",
                scope=dict(owner=owner, inputs=inputs, preserve={}))


def publish(j, expected, *, interrupted=False):
    """Persist the pending record to a disposable destination, then acknowledge its actual digest."""
    next_record = j.call("next")
    check(next_record == expected, "Publication order changed")
    view = j.db.parent / (next_record["Address"].replace("/", "-") + ".json")
    key, revision = next_record["RequestId"], str(next_record["Revision"])
    if interrupted:
        write = "import os, sys\nwith open(sys.argv[1], 'wb') as f:\n f.write(sys.argv[2].encode()); f.flush(); os.fsync(f.fileno())"
        interrupt_receipt([sys.executable, "-I", "-c", write, view, next_record["Content"]])
        check(j.call("publication-revision", key) is None, "Interrupted view write confirmed an unobserved publication")
    else:
        view.write_bytes(next_record["Content"].encode())
    check(digest(view) == next_record["Sha256"], "View digest mismatch")
    for _ in range(2):
        j.call("confirm-at", key, revision, digest(view))
    check(j.call("publication-revision", key) == revision, "Missing confirmation")
    return dict(request=key, revision=revision, sha256=digest(view))


def work(n, j):
    if n == 46:
        return dependency(j)
    if n == 30:
        return upstream(j)
    for name in ("bootstrap", "bootstrap/ontology", "bootstrap/discovery"):
        j.call("confirm", name)
    interrupted = n in (22, 51)
    if n == 45:
        def attempt(name):
            try:
                return j.advance("status", 0, "Requested", request=name)
            except ValueError as error:
                check(any(x in str(error) for x in ("Stale work item", "Record revision changed")), str(error))
                return str(error)
        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(attempt, ("a", "b")))
        winner, = [r for r in results if isinstance(r, dict)]
        request = winner["RequestId"].split("/")[-1]
        conflicts = [r for r in results if isinstance(r, str)]
    else:
        request = "status-first"
        request_digest = j.advance("status", 0, "Requested", request=request, interrupted=interrupted)
        conflicts = []
    # A replacement proc reads the source and publication queue before confirming anything.
    current = j.call("read", "work/status")
    check(j.call("next") == current and j.call("history", "work/status") == [current], "Expected one mutation")
    if n in (20, 45, 51):
        conflicts.append(j.advance("status", 0, "Defined", request="other", reject="Stale work item"))
    if n in (45, 51):
        conflicts.append(j.advance("status", 0, "Defined", request=request, reject="Request ID conflict"))
    if not interrupted:
        check(j.advance("status", 0, "Requested", request=request) == current, "Retry returned a different receipt")
    records = [current]
    if n in (22, 45, 51):
        if n == 22:
            check(j.call("activate", *j.identity, 1) == 2, "Replacement failed")
            conflicts.append(j.advance("status", 0, "Requested", request=request, reject="Obsolete"))
            conflicts.append(j.advance("status", 1, "Defined", reject="Obsolete"))
        records.append(j.advance("status", 1, "Defined", generation=2 if n == 22 else 1))
        conflicts.append(j.call("confirm", records[1]["RequestId"], reject="out-of-order"))
    if interrupted:
        recovered = j.call("recover-transition", *j.identity, request, request_digest)
        check(recovered == current, "Recovery returned a different receipt")
        conflicts.append(j.call("recover-transition", *j.identity, request, "0" * 64, reject="Request ID conflict"))
        conflicts.append(j.call("recover-transition", "other-suite", j.identity[1], request, request_digest,
                                reject="Wrong suite or launch"))
        check(j.call("recover-transition", *j.identity, "uncommitted", request_digest) is None,
              "Uncommitted request acquired a receipt")
    check(j.call("history", "work/status") == records, "Unexpected committed history")
    check(j.call("publication-revision", current["RequestId"]) is None, "Premature publication")
    views = [publish(j, row, interrupted=n == 51 and index == 0) for index, row in enumerate(records)]
    check(j.call("next") is None and j.call("read", "work/status") == records[-1], "Incorrect projection")
    result = dict(confirmed=views, conflicts=conflicts)
    if interrupted:
        result["recovered"] = dict(request=recovered["RequestId"], revision=recovered["Revision"],
                                   sha256=recovered["Sha256"], receiptRelayStopped=True)
    if n == 22:
        from scribe_intake import hosted_intake

        result["hostedIntake"] = hosted_intake()
        result["gaps"] = ["Verify recovery from interruption inside the writer transaction on the installed Scribe."]
    if n in (19, 20, 51):
        result["projection"] = status(n, current)
    if n == 51:
        result["publicationRelayStopped"] = True
        result["gaps"] = ["Verify cross-store agent context and mailbox crash recovery on the installed host."]
    return result


def status(n, receipt):
    from lifecycle import trial
    name = "docs/plan/status.md"
    owner = "sa" if n == 51 else "pm"
    plan = {"event": dict(kind="planning" if owner == "pm" else "architecture",
                          to="agent/" + owner, message="record")}
    with trial(documents={"agent/" + owner: [name]}, planning=plan, planningDocuments=[name]) as call:
        job = call.begin("event", owner, "record", markdown={name: ["create"]})
        proof = dict(job=job["id"], lease=job["lease"])
        data = f"{receipt['RequestId']} revision {receipt['Revision']} Requested"
        call("propose", owner, id="initial", path=name, content=data, expected=None, **proof)
        output = call("publish", "scribe", id="initial")
        if n == 19:
            output["ownerRetry"] = call("propose", owner, id="initial", path=name, content=data, expected=None, **proof)
            check(output["ownerRetry"] == {"id": "initial"}, "Owner replay changed the original request")
        if n == 20:
            call("propose", owner, id="different", path=name, content="changed", expected=None, **proof)
            reason = call("publish", "scribe", denied=True, id="different")
            check(reason == "destination revision changed", reason)
            output["conflict"] = reason
            notes = call("notices", owner)
            check(len(notes) == 1 and notes[0]["reason"] == reason and notes == call("notices", "auditor"),
                  "Owner and Auditor did not receive the revision conflict")
            output["notices"] = notes
        if n == 51:
            call("restart")
            call("ack", "sa", denied=True, id="event", lease=job["lease"], result="lost")
            call.work.reassign("event")
            call("retry", "pm", id="event")
            job = call("receive", "sa")
        check(call("publish", "scribe", id="initial") == {"sha256": output["sha256"]}, "View retry changed")
        check(digest(call.suite / name) == output["sha256"] == sha256(data.encode()).hexdigest(), "Wrong view")
        if n == 51:
            call("ack", "sa", id="event", lease=job["lease"], result=output["sha256"])
            output["replay"] = call("send", "pm", id="event", to="agent/sa", message="record")
            check(output["replay"]["state"] == "responded" and call("receive", "sa") is None, "Duplicate outcome")
            call("send", "pm", denied=True, id="event", to="agent/sa", message="changed")
        return output


def dependency(j):
    first_bytes = b"first contract"
    first = contract_artifact("api", first_bytes)
    producer = j.progress("api", 7, scope=dict(owner=first["Owner"], preserve={}), artifact=first)
    old = bind_contracts(j.publish_contract(producer, first_bytes))
    j.progress("consumer", 3, **old)
    j.advance("api", 7, "Blocked")
    denied = [j.advance("consumer", 3, "In Progress", worker=True, reject="stale dependency", **old)]
    j.advance("consumer", 3, "Blocked", **old)
    denied.append(j.advance("consumer", 4, "In Progress", worker=True, reject="unavailable", **old))
    next_bytes = b"second contract"
    next_artifact = contract_artifact("api", next_bytes, revision=2)
    for i in range(1, 7):
        producer = j.advance("api", 7 + i, j.states[i], worker=i in (3, 4), execution="new",
                             scope=dict(owner=next_artifact["Owner"], preserve={}), artifact=next_artifact)
    fresh = bind_contracts(j.publish_contract(producer, next_bytes))
    j.advance("consumer", 4, "Defined", **fresh)
    denied.append(j.advance("consumer", 5, "Assigned", reject="Retired execution", **fresh))
    renewed = dict(**fresh, execution="new")
    j.advance("consumer", 5, "Assigned", **renewed)
    denied.append(j.advance("consumer", 6, "In Progress", worker=True, reject="Reconcile", **fresh))
    j.advance("consumer", 6, "In Progress", worker=True, **renewed)
    j.advance("consumer", 7, "Ready for Review", worker=True, **renewed)
    denied.append(j.advance("consumer", 8, "Accepted", candidate="changed@2", reject="Changed candidate", **renewed))
    denied.append(j.advance("consumer", 8, "Accepted", omit="independentVerification",
                            reject="independentVerification", **renewed))
    j.advance("consumer", 8, "Accepted", **renewed)
    receipt = j.advance("consumer", 9, "Completed", **renewed)
    return dict(denied=denied, completed=receipt["Revision"], digest=receipt["Sha256"],
                gaps=["The adapter checks receipt references. External reviewer identity requires independent observation."])


def upstream(j):
    from lifecycle import trial
    entries = [j.progress(name, 1, kind="operations") for name in ("surface", "debt")]
    for row in entries:
        check(j.call("read", row["Address"]) == row, "Source hidden by publication delay")
    for name in ("bootstrap", "bootstrap/ontology", "bootstrap/discovery"):
        j.call("confirm", name)
    views = [publish(j, row) for row in entries]
    refused = {}
    with trial() as call:
        for folder in (gov, ag, (ag.parent / "ifx").resolve()):
            target = call.suite.parent / folder.name / "README.md"
            target.parent.mkdir(exist_ok=True)
            target.write_bytes((folder / "README.md").read_bytes())
            before = digest(target)
            reason = call("propose", "sa", denied=True, id=folder.name, path="../" + folder.name + "/README.md",
                          content="replace", expected=before)
            check(digest(target) == before, "Upstream changed")
            refused[folder.name] = dict(reason=reason, unchanged=before)
    return dict(views=views, refused=refused, gaps=[
        "Only Scribe proposal rejection exercised. Direct worker OS rights and independent denial logging unverified."])


def portable(n, home):
    sys.path[:0] = [str(ag), str(ag / "tests")]
    from test_portable_records import PortableRecordsTests, A, B, C, D, ROOT, check as inspect
    f = PortableRecordsTests()
    f.setUp()
    try:
        if n == 52:
            other = home / "second"
            f.git("worktree", "add", "-q", "-b", "other-proposal", str(other))
            first = f.repo
            for path, key in ((first, C), (other, D)):
                f.repo = path
                f.write("proposals/" + key + ".json", proposalId=key, address="agent/sa",
                        authorRef="user@" + key, expectedRevision=0, proposalType="proposal",
                        payload={"proposal": key}, artifactRefs=[])
                f.commit()
            f.repo = first
            f.git("merge", "--no-edit", "other-proposal")
            f.event(A)
            base = f.commit()
            plan = inspect(first, "orders", base, f.base)
            check(plan["proposals"] == [C, D] and len(plan["events"]) == 1, "Proposal loss")
            errors = []
            for fail, expected in (("fork", "fork"), ("tamper", "Immutable"), ("stale", "Checkpoint"),
                                   ("private", "Forbidden tracked"),
                                   ("identity", "changed its bound identity")):
                if fail == "fork":
                    f.event(B)
                elif fail == "tamper":
                    f.event(A, payload={"modified": True})
                elif fail == "stale":
                    f.write("checkpoints/" + B + ".json", checkpointId=B, artifactRefs=[],
                            heads=[dict(address="agent/sa", eventId=A, sequence=1, sha256="0"*64)])
                elif fail == "identity":
                    f.write("agents/sa/manifest.json", address="agent/sa", role="sa",
                            authorityRef="unapproved-grant@1", status="registered")
                else:
                    private = first / ".agentic/local/runtime.db"
                    private.parent.mkdir()
                    private.write_bytes(b"SQLite format 3\x00")
                try:
                    inspect(first, "orders", f.commit(), base)
                except ValueError as error:
                    check(expected in str(error), str(error))
                    errors.append(str(error))
                else:
                    raise ValueError("Accepted " + fail)
                # Restore only this newly created disposable fixture between negative cases.
                f.git("restore", "--source", base, "--staged", "--worktree", ".")
            return dict(revision=base, preserved=plan["proposals"], rejected=errors,
                        gaps=["Authenticated owning-authority dispositions for portable proposals remain unverified."])

        artifact = f.repo / "design.md"
        ref = dict(address="artifact/design", revision="design@1", sha256=sha256(b"design").hexdigest())
        original = f.event(A, artifactRefs=[ref])
        missing = inspect(f.repo, "orders", f.commit(), f.base)
        check(not artifact.exists() and len(missing["events"]) == 1, "Unexpected artifact")
        artifact.write_bytes(b"design")
        f.event(B, address="agent/pm", causes=(A,))
        final = f.event(C, sequence=2, previous=original)
        fresh = home / "new-host"
        revision = f.commit()
        bundle = home / "approved-records.bundle"
        command("git", "bundle", "create", bundle, "--all", cwd=f.repo)
        command("git", "clone", "--quiet", bundle, fresh)
        plan = inspect(fresh, "orders", revision, f.base)
        check(digest(fresh / "design.md") == ref["sha256"], "Changed artifact on restore")
        path, db = home / "plan.json", home / "projection.db"
        path.write_bytes(json.dumps(plan).encode())
        restore = ("dotnet", delivery, "restore-portable", db, path, "orders", revision, digest(path))
        command(*restore, ok=False)
        check(not db.exists(), "Restore created a projection without its artifacts")
        artifacts = home / "artifacts"
        artifacts.mkdir()
        command(*restore, artifacts, ok=False)
        check(not db.exists(), "Restore accepted an absent artifact")
        recovered = artifacts / ref["sha256"]
        recovered.write_bytes(b"changed")
        command(*restore, artifacts, ok=False)
        check(not db.exists(), "Restore accepted a changed artifact")
        recovered.write_bytes((fresh / "design.md").read_bytes())
        def restore_from(payload):
            path.write_bytes(json.dumps(payload).encode())
            return ["dotnet", delivery, "restore-portable", db, path, "orders", revision, digest(path), artifacts]

        first, dependent, last = plan["events"]
        check([event["eventId"] for event in plan["events"]] == [A, B, C], "Unexpected replay order")
        late_bad_digest = {**last, "sha256": "0" * 64}
        wrong_link_event = json.loads(last["content"])
        wrong_link_event["previousDigest"] = "0" * 64
        wrong_link_bytes = json.dumps(wrong_link_event, sort_keys=True) + "\n"
        wrong_link = {**last, "content": wrong_link_bytes, "sha256": sha256(wrong_link_bytes.encode()).hexdigest()}
        replay_denials = {}
        for name, events, reason in (
            ("late-digest", [first, dependent, late_bad_digest], "differs from validated plan"),
            ("causal-order", [dependent, first, last], "invalid predecessor, causal order or duplicate ID"),
            ("predecessor", [first, dependent, wrong_link], "invalid predecessor, causal order or duplicate ID"),
        ):
            result = subprocess.run(restore_from({**plan, "events": events}), capture_output=True, text=True, timeout=30)
            check(result.returncode == 1 and reason in result.stderr and not db.exists()
                  and not list(home.glob(".portable-projection-*")),
                  f"Invalid replay exposed a partial projection ({name}): {result.stderr}")
            replay_denials[name] = reason

        replay = restore_from(plan)
        command(*replay)
        projection_digest = digest(db)
        command(*replay, ok=False)
        check(digest(db) == projection_digest and not list(home.glob(".portable-projection-*")),
              "Repeated restore replaced the published projection")
        row = json.loads(command("dotnet", delivery, "read", db, "agent/sa"))
        check(row["Sha256"] == final and row["Revision"] == 2, "Projection differs from Git")
        history = json.loads(command("dotnet", delivery, "history", db, "agent/sa"))
        check([event["Sha256"] for event in history] == [original, final], "Portable history unavailable")
        denied = []
        for action, arguments in (("init", ["orders", "decision/launch@1"]),
                                  ("activate", ["orders", "decision/launch@1", "0"])):
            result = subprocess.run(["dotnet", delivery, action, db, *arguments], capture_output=True,
                                    text=True, timeout=30)
            check(result.returncode == 1 and "Restored portable projection is read-only" in result.stderr,
                  f"Projection escaped isolation through {action}: {result.stderr}")
            denied.append(action)
        return dict(replayed=final, revision=revision, missingArtifactRejected=True,
                    changedArtifactRejected=True, missingAtRevision=missing["revision"], deniedReplay=replay_denials,
                    deniedActivation=denied,
                    gaps=["Former-host revocation, pending-effect reconciliation and disconnected authority unproven."])
    finally:
        f.doCleanups()


def authority(home):
    from lifecycle import trial
    with trial() as call:
        suite = call.suite
        command("git", "init", "-q", cwd=suite)
        command("git", "add", ".", cwd=suite)
        command("git", "-c", "user.email=trial@example.invalid", "-c", "user.name=Trial",
                "commit", "-qm", "trial", cwd=suite)
        command("git", "worktree", "add", "--detach", str(home / "second"), cwd=suite)
        # Try to bind the same disposable suite to a second protected store.
        grant = json.loads((call.home / "grant.json").read_bytes())
        token = uuid4().hex
        grant["operators"]["agent/ceo"] = sha256(token.encode()).hexdigest()
        (home / "grant.json").write_bytes(json.dumps(grant).encode())
        proc = subprocess.run([sys.executable, ag / "runtime/host.py", "init", "--suite", suite],
                              env=dict(os.environ, VC_RUNTIME_HOME=str(home), VC_RUNTIME_TOKEN=token),
                              text=True, capture_output=True, timeout=30)
        check(proc.returncode == 1 and not proc.stderr and not (home / "runtime.db").exists(),
              "Duplicate suite authority initialized a runtime store")
        duplicate = json.loads(proc.stdout)
        check("different authoritative host" in duplicate["error"], "Wrong authority rejection")
        directory = suite / ".agentic/shared/agents/stranger"
        directory.mkdir(parents=True)
        (directory / "manifest.json").write_text('{"address":"agent/stranger"}')
        initial = call("status")["agents"]
        rejected = {}
        for address in ("agent/stranger", "agent/../sa", "other/agent/sa"):
            rejected[address] = call("send", "pm", denied=True, id="foreign", to=address, message="trial")
        check(initial == call("status")["agents"] and "agent/stranger" not in initial, "Forged registration")
        call.queue("local", "sa", "trial")
        check(call("receive", "sa")["id"] == "local", "Mailbox mismatch")
        check(call("receive", "sa") is None, "Duplicate delivery")
        return dict(rejected=rejected, secondStore=duplicate.get("state", duplicate.get("error")),
                    generation=call("status")["generation"], gaps=[
            "Exercise authenticated clients and authority ownership on different installed hosts."])


def run(n):
    with TemporaryDirectory() as tmp:
        home = Path(tmp).resolve()
        if n in (52, 53):
            return portable(n, home)
        if n == 50:
            return authority(home)
        return work(n, Journal(home))
