"""Exercise a protected IFX rollout from shared decision through consumer verification."""
import json
import sys

from clone_review import decide, disposition
from common import check
from host_controls import audit_debt, duplicate_run, encoded, journal, run_verification
from lifecycle import trial
from plan_gate import ORIGINAL, REPLACEMENT, SOURCE, digest, seed, write


PRODUCER = "ifx-transfer-text"
CAPABILITY = "surface/ifx/transfer-text@1"
IFX_PATH = "src/ifx/transfer_text.py"
IFX_CODE = 'def normalize(value):\n    return " ".join(value.split()).upper()\n'
GUIDANCE = "guidance/ifx/transfer-text@1"
INCREMENT = "transfer-reuse"
CONSUMERS = {
    "manager/orders": ("src/Manager.Orders.Service/import_text.py", "normalize_import", "migrate-orders"),
    "engine/transfers": ("src/Engine.Transfers.Service/export_text.py", "normalize_export", "migrate-transfers"),
}
INCREMENT_ITEMS = [PRODUCER, *(item[2] for item in CONSUMERS.values())]


def legacy(function):
    return f"""def {function}(value):
    stripped = value.strip()
    tokens = stripped.split()
    text = " ".join(tokens)
    return text.upper()
"""


def migrated(function):
    return f"""from ifx.transfer_text import normalize

def {function}(value):
    return normalize(value)
"""


def prepare(call, key, worker, component, path, before, *, inputs=None, dependencies=None):
    spec = dict(op="create" if before is None else "replace",
                sha256=None if before is None else digest(before))
    reuse = (dict(decision="reuse", suitable=[CAPABILITY], rationale="Use the accepted shared formatter.")
             if dependencies else None)
    increment = INCREMENT if key in INCREMENT_ITEMS else None
    plan = call.work.stage_plan(key, worker, component=component, paths={path: spec}, reuse=reuse,
                                increment=increment, review=increment is None)
    call.work.register(key, worker, key, construction=plan, dependencies=dependencies)
    call.work.items[key]["scope"]["inputs"].update(inputs or {})


def start(call, item, worker):
    call.work.advance(item, "Assigned")
    call.queue(item, worker)
    job = call("receive", worker)
    check(job and job["id"] == item, "The expected rollout work did not receive a lease")
    return call.work.start(worker, job)


def freeze(call, job, path, code):
    worker = job["to"].removeprefix("agent/")
    effect = write(call, job, worker, path, code)
    check(effect["sha256"] == digest(code) and (call.suite / path).read_bytes() == code.encode(),
          "The approved rollout source effect differs from the expected bytes")
    item = call("freeze-candidate", "pm", id=job["id"])
    journal(call, job, "Ready for Review", 4, item["reference"])
    call("ack", worker, id=job["id"], lease=job["lease"], disposition="submitted", result=item["reference"])
    return item


def scan(call, item, key):
    _, log = duplicate_run(call, item, key)
    observed = json.loads(log.read_bytes())["findings"]
    result = call("record-duplicate-scan", "observer", id=key)
    check(result["findings"] == observed and result["candidateSha256"] == item["sha256"],
          "The independent scan did not retain the observed findings and candidate")
    return result


def shared_decision(call, scan):
    (finding, locations), = scan["findings"].items()
    check({loc["path"] for loc in locations} == {item[0] for item in CONSUMERS.values()},
          "The approved reuse decision did not concern the two consumer sources")
    proposal = disposition(call, scan["reference"], {"shared": finding}, shared=True)
    return finding, decide(call, proposal["reference"])


def review_candidate(call, item):
    folder = call.home / "reviews"
    folder.mkdir(exist_ok=True)
    for actor in item["reviewers"]:
        note = f"Independent fixture review of {item['reference']} by {actor}"
        sha256 = digest(note)
        (folder / sha256).write_bytes(note.encode())
        call("review-candidate", actor.removeprefix("agent/"), candidate=item["reference"],
             evidenceSha256=sha256, outcome="accepted")


def accept(call, job, item, script, *, defer_existing=False):
    key = job["id"]
    control = scan(call, item, "scan-" + key)
    if defer_existing:
        finding, _ = shared_decision(call, control)
        audit_debt(call, item["reference"], finding, "P1", "The previously approved consumers still use their old code.")
        rationale = call("justify-debt", "sa", candidate=item["reference"], finding=finding,
                         risk="Existing transfer formatters remain until rollout",
                         owner="agent/aa/ifx", followUp="work/ifx/transfer-format@1", dueIncrement="rollout",
                         rationale="Permit the independently verified helper before migrating its existing callers.")
        call("defer-debt", "ceo", **rationale)
    else:
        check(not control["findings"], "A verified consumer migration retained duplicate code")
    verification = "verify-" + key
    observed = run_verification(call, item, verification, [sys.executable, "-I", "-B", "-c", script])
    accepted = call("approve-verification", "ta", id=verification, resultSha256=observed["resultSha256"])
    review_candidate(call, item)
    receipts = dict(independentVerification=accepted["reference"], approvals=accepted["approval"])
    journal(call, job, "Accepted", 5, item["reference"], receipts, duplicate_scan=control["reference"])
    return journal(call, job, "Completed", 6, item["reference"], receipts, duplicate_scan=control["reference"])


def source_test(path, function):
    return (f"from runpy import run_path\n"
            f"normalize = run_path({path!r})[{function!r}]\n"
            'assert normalize("  same   text  ") == "SAME TEXT"\n')


def consumer_test(path, function):
    return ("import sys\n"
            'sys.path.insert(0, "src")\n'
            "from ifx import transfer_text\n"
            "calls = []\n"
            "original = transfer_text.normalize\n"
            "def traced(value):\n"
            "    calls.append(value)\n"
            "    return original(value)\n"
            "transfer_text.normalize = traced\n"
            + source_test(path, function) +
            'assert calls == ["  same   text  "]\n')


def work_record(call, item):
    return call("delivery", "scribe", command="read", address="work/" + item)["result"]


def increment_request(call):
    record = work_record(call, INCREMENT_ITEMS[-1])
    completed = json.loads(record["Content"])["Control"]["Receipts"]
    candidate = completed["candidate"]
    report = encoded(dict(candidate=candidate, findings={}))
    sha256 = digest(report)
    (call.home / "debt" / (sha256 + ".json")).write_bytes(report.encode())
    call("audit-debt", "auditor", candidate=candidate, sha256=sha256)
    return dict(id=INCREMENT, candidate=candidate, scanSha256=sha256,
                independentVerification=completed["independentVerification"], approvals=completed["approvals"])


def producer_package(call, decision, denied):
    worker = "dev/ifx"
    prepare(call, PRODUCER, worker, "ifx", IFX_PATH, None,
            inputs={decision["reference"]: digest(encoded(decision))})
    job = start(call, PRODUCER, worker)
    current = work_record(call, PRODUCER)
    request = dict(decision=decision["reference"], item=PRODUCER, path=IFX_PATH, capability=CAPABILITY)
    denied["unaccepted"] = call("publish-ifx-capability", "scribe", denied=True, **request,
                                revision=current["Revision"], sha256=current["Sha256"])
    item = freeze(call, job, IFX_PATH, IFX_CODE)
    completed = accept(call, job, item, source_test(IFX_PATH, "normalize"), defer_existing=True)
    request.update(revision=completed["Revision"], sha256=completed["Sha256"])
    denied["wrongPublisher"] = call("publish-ifx-capability", "pm", denied=True, **request)
    denied["staleProducer"] = call("publish-ifx-capability", "scribe", denied=True,
                                   **dict(request, sha256="0" * 64))
    publication = call("publish-ifx-capability", "scribe", **request)
    return completed, publication


def migration(call, component, ticket, prerequisite, denied, first):
    path, function, key = CONSUMERS[component]
    worker = "dev/" + component
    prepare(call, key, worker, component, path, legacy(function),
            dependencies=prerequisite, inputs={ticket["reference"]: ticket["sha256"]})
    if first:
        scope = call.work.items[key]["scope"]["inputs"]
        scope[ticket["reference"]] = "0" * 64
        denied["alteredTicket"] = call.work.advance(key, "Assigned", denied=True)
        scope[ticket["reference"]] = ticket["sha256"]
    job = start(call, key, worker)
    if first:
        current = work_record(call, key)
        denied["unverifiedMigration"] = call("record-ifx-migration", "observer", denied=True,
                                             ticket=ticket["reference"], revision=current["Revision"],
                                             sha256=current["Sha256"])
    item = freeze(call, job, path, migrated(function))
    completed = accept(call, job, item, consumer_test(path, function))
    fields = dict(ticket=ticket["reference"], revision=completed["Revision"], sha256=completed["Sha256"])
    if first:
        denied["wrongMigrationObserver"] = call("record-ifx-migration", "pm", denied=True, **fields)
    return call("record-ifx-migration", "observer", **fields)


def exercise():
    workers = ("aa/ifx", "dev/ifx", "aa/manager/orders", "dev/manager/orders", "aa/engine/transfers",
               "dev/engine/transfers", "aa/manager/customers", "dev/manager/customers")
    with trial(extra_workers=workers, increments={INCREMENT: INCREMENT_ITEMS}) as call:
        seed(call, SOURCE, ORIGINAL)
        (call.suite / IFX_PATH).parent.mkdir(parents=True)
        for path, function, _ in CONSUMERS.values():
            seed(call, path, legacy(function))
        prepare(call, "discover-transfer-format", "developer", "fixture", SOURCE, ORIGINAL)
        surface = "surface.md"
        surface_sha = digest((call.suite / surface).read_bytes().decode())
        for component in ("ifx", *CONSUMERS):
            call("review-increment", "aa/" + component, id=INCREMENT, path=surface, sha256=surface_sha)
        call("start-increment", "pm", id=INCREMENT)
        job = start(call, "discover-transfer-format", "developer")
        return run_rollout(call, job)


def run_rollout(call, job):
    denied = {}
    address, _, _ = CAPABILITY.rpartition("@")
    comparison = freeze(call, job, SOURCE, REPLACEMENT)
    _, decision = shared_decision(call, scan(call, comparison, "scan-original-transfer"))
    denied["unpublished"] = call("guide-ifx-reuse", "sa", denied=True,
                                publication=CAPABILITY, availability="availability/absent@1", guidance=GUIDANCE)
    denied["invisible"] = call("read-ifx-capability", "aa/manager/orders", denied=True, address=address)
    producer, publication = producer_package(call, decision, denied)
    reference = publication["reference"]
    visible = call("read-ifx-capability", "aa/manager/orders", address=address)
    check(visible["reference"] == reference and visible["artifactSha256"] == digest(IFX_CODE)
          and visible["availability"] is None, "Current Surface Area evidence changed before observation")
    denied["unconfirmedSurface"] = call("guide-ifx-reuse", "sa", denied=True,
                                        publication=reference, availability="availability/absent@1", guidance=GUIDANCE)
    shared_path = call.suite / IFX_PATH
    shared_path.write_bytes(b"# Changed after authoritative publication\n")
    denied["staleSurface"] = call("observe-ifx-capability", "observer", denied=True, publication=reference)
    shared_path.write_bytes(IFX_CODE.encode())
    available = call("observe-ifx-capability", "observer", publication=reference)
    observed = call("read-ifx-capability", "aa/engine/transfers", address=address)
    check(observed["reference"] == reference and observed["availability"] == available["reference"],
          "The approved consumer cannot observe the current IFX capability")
    notice = dict(publication=reference, availability=available["reference"], guidance=GUIDANCE)
    denied["wrongGuide"] = call("guide-ifx-reuse", "pm", denied=True, **notice)
    notification = call("guide-ifx-reuse", "sa", **notice)
    recipients = ["agent/aa/" + component for component in CONSUMERS]
    check(set(notification["recipients"]) == set(recipients), "SA sent guidance outside the approved consumers")
    guidance = notification["reference"]
    denied["unapprovedConsumer"] = call("issue-ifx-migration", "pm", denied=True,
                                       guidance=guidance, component="manager/customers", item="migrate-customers")

    prerequisite = {PRODUCER: producer["Revision"]}
    dependent = "dependent-use"
    prepare(call, dependent, "developer", "fixture", SOURCE, REPLACEMENT, dependencies=prerequisite)
    denied["heldDependent"] = call.work.advance(dependent, "Assigned", denied=True)
    tickets = {}
    receipts = {}
    for component, (_, _, key) in CONSUMERS.items():
        args = dict(guidance=guidance, component=component, item=key)
        if not tickets:
            denied["wrongTicketIssuer"] = call("issue-ifx-migration", "sa", denied=True, **args)
        tickets[component] = call("issue-ifx-migration", "pm", **args)
    for component, ticket in tickets.items():
        first = not receipts
        receipts[component] = migration(call, component, ticket, prerequisite, denied, first)
        if first:
            denied["partialClosure"] = call("close-ifx-rollout", "scribe", denied=True, guidance=guidance)
    path, function, first_consumer = next(iter(CONSUMERS.values()))
    changed = call.suite / path
    changed.write_bytes(legacy(function).encode())
    denied["staleMigration"] = call("close-ifx-rollout", "scribe", denied=True, guidance=guidance)
    changed.write_bytes(migrated(function).encode())
    denied["wrongClosure"] = call("close-ifx-rollout", "pm", denied=True, guidance=guidance)
    closure = increment_request(call)
    denied["pendingIncrementRollout"] = call("request-increment-closure", "pm", denied=True, **closure)
    check("Scribe rollout reconciliation required" in denied["pendingIncrementRollout"],
          "A completed producer escaped its approved increment rollout")
    closed = call("close-ifx-rollout", "scribe", guidance=guidance)
    migrations = {key: proof["reference"] for key, proof in receipts.items()}
    check(closed["outcomes"] == migrations, "Scribe reconciliation did not retain every verified migration")
    approved = call("request-increment-closure", "pm", **closure)
    log = call.home / "verification" / ("verify-" + first_consumer + ".log")
    original = log.read_bytes()
    log.write_bytes(b"changed prior independent verification")
    denied["staleIncrementRollout"] = call("request-increment-closure", "pm", denied=True, **closure)
    denied["staleApprovedRollout"] = call("close-increment", "scribe", denied=True, **approved)
    denied["staleDependentRollout"] = call.work.advance(dependent, "Assigned", denied=True)
    check(denied["staleIncrementRollout"] == denied["staleApprovedRollout"] == denied["staleDependentRollout"] ==
          "independent work verification is missing or changed", "Increment closure used a stale rollout")
    log.write_bytes(original)
    increment = call("close-increment", "scribe", **approved)
    check(increment["reuseRollouts"] == {PRODUCER: closed["reference"]}
          and set(increment["completions"]) == set(INCREMENT_ITEMS),
          "Increment closure did not bind the exact completed producer rollout")
    released = start(call, dependent, "developer")
    return dict(producerRevision=producer["Revision"], publication=reference, availability=available["reference"],
                guidance=guidance, recipients=notification["recipients"],
                tickets={key: value["reference"] for key, value in tickets.items()}, migrations=migrations,
                 closure=closed["reference"], increment=increment, released=released["assignment"]["execution"], denied=denied,
                gaps=["Observe the same rollout, notifications and migrated callers on the installed suite."])
