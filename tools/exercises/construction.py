"""Exercise the construction gates on disposable work records and .NET projects."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from common import check, command, delivery
from journal import Journal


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
    return dict(effects=effects, gaps=["A generic plan receipt admits work without checking Surface Area, "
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
    for name in ("access", "manager"):
        j.progress(name, 7)
    missing = j.advance("provider", 2, "Assigned", omit="publication", reject="publication", **dep)
    j.advance("provider", 2, "Assigned", **dep)
    j.progress("consumer", 3, kind="service", dependencies={"manager": 7, "access": 7})
    root = j.db.parent

    def build(name, code, *references, executable=False):
        folder = root / name
        folder.mkdir()
        (folder / "Source.cs").write_text(code)
        refs = "".join(f'<ProjectReference Include="../{ref}/{ref}.csproj"/>' for ref in references)
        project = folder / (name + ".csproj")
        output = "Exe" if executable else "Library"
        project.write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><TargetFramework>net10.0'
                           f'</TargetFramework><OutputType>{output}</OutputType>'
                           f'</PropertyGroup><ItemGroup>{refs}</ItemGroup></Project>')
        command("dotnet", "build", project, "-m:1", "-p:NuGetAudit=false", cwd=root)
        assembly = folder / "bin/Debug/net10.0" / (name + ".dll")
        return command("dotnet", assembly, cwd=root).strip() if executable else sha256(assembly.read_bytes()).hexdigest()

    access = "Access.Store.Contract"
    manager = "Manager.Orders.Contract"
    build(access, "public interface IStore { int Read(); }")
    build(manager, "public interface IOrders { int Get(); }")
    consumer = build("Manager.Orders.Service", "public class Orders(IStore store) : IOrders { "
                     "public int Get() => store.Read(); }", manager, access)
    provider = build("Access.Store.Service", "public class Store : IStore { public int Read() => 1; }", access)
    result = build("Interaction", "System.Console.Write(new Orders(new Store()).Get());",
                   "Manager.Orders.Service", "Access.Store.Service", executable=True)
    check(result == "1", "Manager did not return the Access result")
    run = j.evidence / "delivery.json"
    data = json.loads(run.read_bytes())
    data["runs"]["UC1"]["mode"] = "substitute"
    run.write_text(json.dumps(data))
    command("dotnet", delivery, "gate", "integrated", j.evidence / "scope.json", run, ok=False)
    return dict(early=early, publication=missing, managerBeforeProvider=consumer, provider=provider, result=result,
                substituteRejected=True, gaps=["Published receipt provenance, forbidden Service references "
                "and independent verification of the two deployed services remain unproven."])


def rebind(j):
    j.progress("access", 7)
    dep = dict(kind="service", dependencies={"access": 7})
    j.progress("service", 3, **dep)
    j.advance("access", 7, "Blocked")
    stale = j.advance("service", 3, "In Progress", worker=True, reject="stale dependency", **dep)
    j.advance("service", 3, "Blocked", **dep)
    j.progress("replacement", 7, candidate="build@2")
    new = dict(kind="service", dependencies={"replacement": 7})
    j.advance("service", 4, "Defined", **new)
    j.advance("service", 5, "Assigned", execution="run2", **new)
    work = j.advance("service", 6, "In Progress", execution="run2", worker=True, **new)
    other = j.progress("unrelated", 4)
    return dict(stale=stale, rebound=work["Revision"], unrelated=other["Revision"],
                gaps=["Reassignment accepted the original publication@1 receipt for the replacement. "
                      "Compatibility decisions and continued service for supported revisions are unverified."])


def run(n):
    with TemporaryDirectory() as folder:
        return {26: plans, 27: scan, 28: rollout, 29: debt, 31: contracts, 32: rebind}[n](Journal(Path(folder)))
