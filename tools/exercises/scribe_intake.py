"""Exercise Scribe's retained transition inbox through the deployed source entry point."""
import json

from common import ag, check
from lifecycle import trial
from test_harness_qualification import digest, write


def inbox(call, request_id, target, expected, generation):
    """Create one protected Scribe request in the disposable host's normal input paths."""
    home = call.home
    grant = json.loads((home / "grant.json").read_bytes())
    item, kind = "retained-status", "contract"
    request = dict(Item=item, Kind=kind, Target=target, Expected=expected,
                   RequestId=request_id, Actor="agent/pm", Execution="retained-run",
                   Generation=f"pm@{generation}", Dependencies={})
    receipts = dict(observation="observation@1", request="request@1", scope="scope@1",
                    criteria="criteria@1", owners="owners@1", generation=request["Generation"])
    digests = {}
    for name in ("scope.json", "delivery.json"):
        path = call.work.evidence / name
        path.write_bytes((home / name).read_bytes())
        digests[name] = digest(path)
    request_hash = write(home / "request.json", request)
    control = dict(Suite=grant["suiteId"], Launch=grant["launch"], Generation=request["Generation"],
                   Manager="agent/pm", Item=item, Kind=kind, Worker="agent/developer",
                   Execution=request["Execution"], RequestHash=request_hash,
                   Held=False, Receipts=receipts, Digests=digests)
    write(home / "control.json", control)
    return request, control


def interrupt_apply(call, receipt):
    """Stop the disposable host after the real C# commit and before runtime acknowledgement."""
    relay = call.home / "interrupt-apply.py"
    relay.write_text("host = " + repr(str(ag / "runtime/host.py")) + "\n" + r'''
import subprocess
import sys

hold_reply = r"""
from pathlib import Path
import runpy
import subprocess
import sys

host, *args = sys.argv[1:]
run = subprocess.run

def interrupt(arguments, *args, **kwargs):
    result = run(arguments, *args, **kwargs)
    if len(arguments) > 2 and arguments[0] == "dotnet" and arguments[2] == "advance" and result.returncode == 0:
        print("journal committed", file=sys.stderr, flush=True)
        sys.stdin.buffer.read(1)
    return result

subprocess.run = interrupt
sys.argv = [host, *args]
sys.path.insert(0, str(Path(host).parent))
runpy.run_path(host, run_name="__main__")
"""
with subprocess.Popen([sys.executable, "-E", "-s", "-c", hold_reply, host, *sys.argv[1:]],
                      stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as child:
    try:
        marker = child.stderr.readline().strip()
    finally:
        child.kill()
    output, errors = child.communicate(timeout=5)
    if marker != b"journal committed" or output or child.returncode == 0:
        raise RuntimeError(f"Host journal commit was not interrupted: {marker!r} {errors!r}")
''', encoding="utf-8")
    call("delivery", "scribe", command="apply-transition", receipt=receipt,
         tool=str(relay.with_suffix("")), lose_reply=True)


def hosted_intake():
    with trial(ontology=False) as call:
        def scribe(command, **options):
            return call("delivery", "scribe", command=command, **options)

        published = call.home / "published"
        published.mkdir()

        def confirm(record):
            raw = record["Content"].encode()
            path = published / record["Sha256"]
            path.write_bytes(raw)
            check(digest(path) == record["Sha256"], "Hosted outbox readback digest mismatch")
            reference = f"discardable/hosted@{record['Revision']}"
            write(call.home / "publication.json", dict(requestId=record["RequestId"],
                                                       destinationRevision=reference, sha256=record["Sha256"]))
            scribe("confirm-at")
            check(scribe("publication-revision", requestId=record["RequestId"])["result"] == reference,
                  "Hosted outbox acknowledgement changed")

        for request_id in ("bootstrap", "bootstrap/ontology", "bootstrap/discovery"):
            record = scribe("next")["result"]
            check(record["RequestId"] == request_id, "Unexpected bootstrap outbox order")
            confirm(record)
        check(scribe("next")["result"] is None, "Unexpected initial hosted outbox")

        generation = scribe("generation")["result"]
        request, control = inbox(call, "retained-request", "Requested", 0, generation)
        scribe("stage-transition", lose_reply=True)
        retained, = scribe("pending-transitions")
        check(retained["requestId"] == request["RequestId"] and retained["requestSha256"] == control["RequestHash"]
              and retained["status"] == "pending" and retained["generation"] == generation,
              "Staged request or generation changed after the reply was lost")
        check(scribe("stage-transition") == retained, "Exact stage retry returned a different receipt")
        address = "work/" + request["Item"]
        check(scribe("read", address=address)["result"] is None and scribe("next")["result"] is None,
              "Staging applied the request")

        bypass = scribe("advance", denied=True)
        check("apply the retained staged transition" in bypass, bypass)
        changed_receipts = dict(control["Receipts"], observation="observation@2")
        write(call.home / "control.json", dict(control, Receipts=changed_receipts))
        conflict = scribe("stage-transition", denied=True)
        check("staged transition ID reused with different inputs" in conflict, conflict)
        check(scribe("pending-transitions") == [retained], "Denied restaging replaced the retained input")

        inbox(call, "retained-uncommitted", "Defined", 1, generation)
        queued = scribe("stage-transition")
        check(queued["status"] == "pending" and queued["receipt"] != retained["receipt"]
              and scribe("pending-transitions") == [retained, queued],
              "The queued request did not acquire its own ordered receipt")

        (call.home / "request.json").write_bytes(b"{}")
        (call.home / "control.json").unlink()
        (call.work.evidence / "scope.json").unlink()
        (call.work.evidence / "delivery.json").unlink()
        interrupt_apply(call, retained["receipt"])
        outcome = scribe("read", address=address)["result"]
        observed = json.loads(outcome["Content"])
        check(observed["Change"] == request and
              all(observed["Control"][key] == value for key, value in control.items()),
              "Applied transition differs from the retained protected input")
        check(outcome["Revision"] == 1 and scribe("history", address=address)["result"] == [outcome]
              and scribe("next")["result"] == outcome and scribe("pending-transitions") == [retained, queued],
              "Expected one C# revision and two unacknowledged receipts after the host stopped")
        replacement = call("restart")["generation"]
        check(replacement > generation and scribe("generation")["result"] == replacement,
              "Replacement did not advance the writer fence")
        first, stale = scribe("pending-transitions")
        check(first == dict(retained, status="stale") and stale == dict(queued, status="stale"),
              "Prior-generation receipts were not retained for reconciliation")
        obsolete = scribe("apply-transition", receipt=queued["receipt"], denied=True)
        check("obsolete staged transition generation" in obsolete, obsolete)
        recovered = scribe("apply-transition", receipt=retained["receipt"])
        check(recovered == dict(result=outcome, requiresReconciliation=True),
              "Replacement did not identify the exact committed effect for reconciliation")
        check(scribe("apply-transition", receipt=retained["receipt"]) == recovered
              and scribe("history", address=address)["result"] == [outcome]
              and scribe("next")["result"] == outcome
              and scribe("pending-transitions") == [dict(retained, status="reconcile"), stale],
              "Replacement changed the outcome, outbox, or outstanding reconciliation")
        confirm(outcome)
        check(scribe("next")["result"] is None, "Replay introduced another publication")

        return dict(retained=retained, stale=stale, replacementGeneration=replacement, applyReplyInterrupted=True,
                    requiresReconciliation=recovered["requiresReconciliation"],
                    outcome=dict(request=outcome["RequestId"], revision=outcome["Revision"], sha256=outcome["Sha256"]),
                    denied=dict(bypass=bypass, conflict=conflict, stale=obsolete))
