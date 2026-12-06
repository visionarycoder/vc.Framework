"""Exercise the construction gates on disposable work records and .NET projects."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from common import check, command, delivery
from journal import Journal, bind_contracts, contract_artifact



def confirm_preserved_behavior():
    from lifecycle import trial

    item = "preserve-tax-rounding"
    question = "Which rounding rule applies to midpoint tax values?"
    preservation = {"rounding-policy": {"expected": "Keep midpoint rounding away from zero",
                                       "verification": "test/billing/midpoints@1"}}
    with trial() as call:
        call.work.assign(item, "developer", "Update tax reporting", owner="agent/po", preserve=preservation)
        call("send", "pm", id=item, to="agent/developer", message="Update tax reporting")
        job = call("receive", "developer")
        scope = job["assignment"]["scope"]
        check(scope["owner"] == "agent/po" and scope["preserve"] == preservation, "Intent was lost in dispatch")
        claim = dict(id=item, lease=job["lease"], assignment=job["assignment"]["sha256"],
                     understanding="I will preserve the approved rounding behavior")
        mismatch = call("confirm-assignment", "developer", denied=True,
                        outcome="Change the midpoint rounding rule", preserve=["rounding-policy"], **claim)
        omitted = call("confirm-assignment", "developer", denied=True,
                       outcome=scope["outcome"], preserve=[], **claim)
        call("ack", "developer", id=item, lease=job["lease"], disposition="needs-clarification", result=question)
        check(call("receive", "developer") is None, "Unresolved work became eligible")
        handoff, = call("clarifications", "po")
        check(handoff["assignment"] == claim["assignment"] and handoff["owner"] == "agent/po"
              and handoff["question"] == question, "Clarification was not routed to the accountable owner")
        decision = dict(id=item, assignment=claim["assignment"], answer="Preserve midpoint rounding away from zero.")
        unauthorized = call("resolve-clarification", "pm", denied=True, **decision)
        resolution = call("resolve-clarification", "po", **decision)["receipt"]
        call.work.advance(item, "Blocked")
        call.work.items[item]["execution"] += 1
        unresolved = call.work.advance(item, "Defined", denied=True)
        call.work.advance(item, "Defined", resolution=resolution)
        call.work.advance(item, "Assigned")
        check(call("retry", "pm", id=item)["state"] == "queued", "Resolved work was not requeued")
        resumed = call("receive", "developer")
        check(resumed["lease"] != job["lease"] and resumed["assignment"]["sha256"] != claim["assignment"],
              "Retry reused the old execution")
        call.work.start("developer", resumed)
        check(call.work.items[item]["state"] == "In Progress", "Confirmed successor could not start")
        return dict(outcomeMismatch=mismatch, omittedPreservation=omitted, wrongOwner=unauthorized,
                    unresolved=unresolved, owner=handoff["owner"], resolution=resolution,
                    replacement=resumed["assignment"]["sha256"])


def plans(j):
    effects = {}
    for item, kind in (("production", "implementation"), ("test", "verification"),
                       ("infrastructure", "operations"), ("generated", "implementation")):
        j.progress(item, 2, kind=kind)
        planned = j.advance(item, 2, "Assigned", kind=kind, omit="planned", reject="planned")
        j.advance(item, 2, "Assigned", kind=kind)
        missing = j.advance(item, 3, "In Progress", kind=kind, worker=True, omit="plan", reject="plan")
        check(j.call("read", "work/" + item)["Revision"] == 3, "Denied start mutated the journal")
        entered = j.advance(item, 3, "In Progress", kind=kind, worker=True)
        effects[item] = dict(planned=planned, plan=missing, revision=entered["Revision"])
    return dict(effects=effects, assignmentIntent=confirm_preserved_behavior(), gaps=["A generic plan receipt admits work without checking Surface Area, "
        "duplicate capability, current source, discipline owner or actual file writes."])


def scan(j):
    # Compare expression bodies, including two independent rules with identical arithmetic.
    files = dict(Tax="value / 10", Discount="value / 10", Import="value.Trim()", Export="value.Trim()")
    path = j.evidence / "change-set.lsi.json"
    manifest = json.loads(path.read_bytes())
    source = manifest["inputs"][0]
    observation = manifest["verifications"][0]["evidence"][0]
    scans = []
    for revision in (1, 2):
        groups = {}
        for name, expression in files.items():
            groups.setdefault(expression, []).append(name)
        matches = [names for names in groups.values() if len(names) > 1]
        digest = sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()
        scans.append(dict(candidate=digest, matches=matches))
        source.update(revision=revision, sha256=digest)
        fingerprint = f"{source['address']}@{revision}:{digest}\n"
        manifest["checkpoint"]["fingerprint"] = "sha256:" + sha256(fingerprint.encode()).hexdigest()
        if revision == 2:
            path.write_text(json.dumps(manifest))
            command("dotnet", delivery, "integrity", path, ok=False)
        observation.update(revision=revision, sha256=digest)
        path.write_text(json.dumps(manifest))
        command("dotnet", delivery, "integrity", path)
        files["Tax"] = "value / 11"
    check(len(scans[0]["matches"]) == 2 and len(scans[1]["matches"]) == 1, "Wrong clone inventory")
    return dict(scans=scans, staleEvidenceRejected=True, gaps=["LSI checks stale inputs. An independent suite "
        "analyzer, IFX AA dismissal and proposal, and SA disposition remain unverified."])


def rollout(j):
    dep = {"dependencies": {"ifx": 7}, "kind": "implementation"}
    j.progress("ifx", 5)
    j.progress("consumer", 2, **dep)
    early = j.advance("consumer", 2, "Assigned", reject="stale dependency", **dep)
    j.advance("ifx", 5, "Accepted", omit="independentVerification", reject="independentVerification")
    j.advance("ifx", 5, "Accepted")
    j.advance("ifx", 6, "Completed")
    changed = j.advance("consumer", 2, "Assigned", kind="implementation", reject="changed defined dependencies")
    for i, target in enumerate(j.states[2:], 2):
        record = j.advance("consumer", i, target, worker=i in (3, 4), **dep)
    return dict(early=early, changed=changed, completed=record["Revision"],
                gaps=["Dependencies protect assignments only. Surface visibility, AA notification order, "
                      "SA consumer authorization and actual migration coverage remain unverified."])


def debt(j):
    p0 = j.advance("P0", 0, "Requested", held=True, reject="Blocking hold")
    j.progress("P1", 1)
    dep = dict(dependencies={"P1": 1})
    j.progress("dependent", 2, **dep)
    p1 = j.advance("dependent", 2, "Assigned", reject="Incomplete dependency", **dep)
    j.progress("P2", 1)
    p3 = j.progress("P3", 1)
    path = j.evidence / "delivery.json"
    data = json.loads(path.read_bytes())
    closure = {}
    for authority in ("none", "pm", "ceo"):
        data["debt"] = dict(finding="P2", state="open", deferral=authority, scope="checkout")
        path.write_text(json.dumps(data))
        closure[authority] = command("dotnet", delivery, "gate", "closed", j.evidence / "scope.json", path)
    return dict(hold=p0, dependency=p1, backlog=p3["Revision"], closure=closure,
                gaps=["Explicit holds and dependencies work. The closure validator accepts open P2 debt "
                      "without distinguishing absent, PM or scoped CEO deferrals. Auditor checks remain unproven."])


def contracts(j):
    dep = dict(kind="service", dependencies={"access": 7})
    j.progress("provider", 2, **dep)
    early = j.advance("provider", 2, "Assigned", reject="stale dependency", **dep)
    root = j.db.parent

    def build(name, code, *references, executable=False):
        folder = root / name
        folder.mkdir()
        (folder / "Source.cs").write_text(code)
        refs = "".join(f'<Reference Include="{ref.stem}"><HintPath>../{ref.relative_to(root).as_posix()}</HintPath>'
                       '</Reference>' for ref in references)
        project = folder / (name + ".csproj")
        output = "Exe" if executable else "Library"
        project.write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><TargetFramework>net10.0'
                           f'</TargetFramework><OutputType>{output}</OutputType>'
                           f'</PropertyGroup><ItemGroup>{refs}</ItemGroup></Project>')
        command("dotnet", "build", project, "-m:1", "-p:NuGetAudit=false", cwd=root)
        assembly = folder / "bin/Debug/net10.0" / (name + ".dll")
        return command("dotnet", assembly, cwd=root).strip() if executable else assembly

    access = "Access.Store.Contract"
    manager = "Manager.Orders.Contract"
    access_bytes = build(access, "public interface IStore { int Read(); }").read_bytes()
    manager_bytes = build(manager, "public interface IOrders { int Get(); }").read_bytes()
    access_contract = contract_artifact("access/store", access_bytes)
    manager_contract = contract_artifact("manager/orders", manager_bytes)
    access_work = j.progress("access", 7, scope=dict(owner=access_contract["Owner"], preserve={}), artifact=access_contract)
    manager_work = j.progress("manager", 7, scope=dict(owner=manager_contract["Owner"], preserve={}), artifact=manager_contract)
    missing = j.advance("provider", 2, "Assigned", omit="publication", reject="publication", **dep)
    unpublished = j.advance("provider", 2, "Assigned", reject="Missing contract publication:", **dep)
    feed = root / "approved-feed"
    feed.mkdir()
    access_dll = feed / (access + ".dll")
    manager_dll = feed / (manager + ".dll")
    access_dll.write_bytes(access_bytes)
    manager_dll.write_bytes(manager_bytes)
    access_proof = j.publish_contract(access_work, access_dll.read_bytes())
    manager_proof = j.publish_contract(manager_work, manager_dll.read_bytes())
    provider_scope = bind_contracts(access_proof)
    consumer_scope = bind_contracts(manager_proof, access_proof)
    j.advance("provider", 2, "Assigned", **provider_scope)
    j.progress("consumer", 3, **consumer_scope)
    j.advance("consumer", 3, "In Progress", worker=True, **consumer_scope)
    check(j.call("read", "work/provider")["Revision"] == 3, "Provider started before the caller")
    consumer = build("Manager.Orders.Service", "public class Orders(IStore store) : IOrders { "
                     "public int Get() => store.Read(); }", manager_dll, access_dll)
    j.advance("provider", 3, "In Progress", worker=True, **provider_scope)
    provider = build("Access.Store.Service", "public class Store : IStore { public int Read() => 1; }", access_dll)
    result = build("Interaction", "System.Console.Write(new Orders(new Store()).Get());",
                   consumer, provider, manager_dll, access_dll, executable=True)
    check(result == "1", "Manager did not return the Access result")
    run = j.evidence / "delivery.json"
    data = json.loads(run.read_bytes())
    data["runs"]["UC1"]["mode"] = "substitute"
    run.write_text(json.dumps(data))
    command("dotnet", delivery, "gate", "integrated", j.evidence / "scope.json", run, ok=False)
    return dict(early=early, publication=missing, unpublished=unpublished, published=consumer_scope["publications"],
                managerBeforeProvider=sha256(consumer.read_bytes()).hexdigest(),
                provider=sha256(provider.read_bytes()).hexdigest(), result=result, substituteRejected=True,
                gaps=["Uses an isolated publication fixture. Enforcement of forbidden Service references and "
                      "independent verification of deployed services remain unproven."])


def rebind(j):
    old_bytes = b"original Access contract"
    original = contract_artifact("access/store", old_bytes)
    producer = j.progress("access", 7, scope=dict(owner=original["Owner"], preserve={}), artifact=original)
    old_proof = j.publish_contract(producer, old_bytes)
    dep = bind_contracts(old_proof)
    j.progress("service", 3, **dep)

    def assignment(item):
        return j.call("assignment", *j.identity, item)

    check(assignment("service")["state"] == "Assigned", "Initial publication did not allow claim")
    new_bytes = b"new Access contract"
    replacement = contract_artifact("access/store", new_bytes, revision=2)
    updated = j.progress("replacement", 7, candidate="build@2", scope=dict(owner=replacement["Owner"], preserve={}),
                         artifact=replacement)
    pending = dict(kind="service", dependencies={"replacement": 7})
    j.progress("new-service", 2, **pending)
    unpublished = j.advance("new-service", 2, "Assigned", reject="Missing contract publication:", **pending)
    digest_mismatch = j.publish_contract(updated, old_bytes, reject="differ from the approved digest")
    replacement_proof = j.publish_contract(updated, new_bytes)
    check(assignment("service")["revision"] == 3, "New version changed a still-supported contract binding")
    supported = assignment("service")["revision"]

    j.advance("access", 7, "Blocked")
    check(assignment("service") is None, "Claim or retry can still resolve a suspended dependency")
    stale = j.advance("service", 3, "In Progress", worker=True, reject="stale dependency", **dep)
    j.advance("service", 3, "Blocked", **dep)
    new = bind_contracts(replacement_proof)
    j.advance("service", 4, "Defined", **new)
    stale_proof = j.advance("service", 5, "Assigned", execution="run2", reject="Service publication receipt",
                            **dict(new, publication=dep["publication"], publications={"replacement": dep["publication"]}))
    missing_proof = j.advance("service", 5, "Assigned", execution="run2", reject="Missing contract publication bindings",
                              **dict(new, publications=None))
    j.advance("service", 5, "Assigned", execution="run2", **new)
    check(assignment("service")["execution"] == "run2", "Rebound claim did not use the fresh assignment")
    j.advance("service", 6, "In Progress", execution="run2", worker=True, reject="approved artifact input mismatch",
              **dict(new, publications={"replacement": dep["publication"]}))
    work = j.advance("service", 6, "In Progress", execution="run2", worker=True, **new)
    other = j.progress("unrelated", 4)
    return dict(stale=stale, staleAssignmentRejected=True, staleProof=stale_proof, missingProof=missing_proof,
                unpublished=unpublished,
                digestMismatch=digest_mismatch, rebound=work["Revision"], supported=supported, unrelated=other["Revision"],
                gaps=["The protected observer and compatibility decision use synthetic fixture inputs."])


def run(n):
    with TemporaryDirectory() as folder:
        return {26: plans, 27: scan, 28: rollout, 29: debt, 31: contracts, 32: rebind}[n](Journal(Path(folder)))
