"""Exercise the construction gates on disposable work records and .NET projects."""
from hashlib import sha256
import json
from pathlib import Path
from xml.sax.saxutils import quoteattr
from tempfile import TemporaryDirectory

from common import check, command, delivery, root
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


def plans():
    from plan_gate import exercise

    return dict(planGate=exercise(), assignmentIntent=confirm_preserved_behavior(),
                gaps=["Verify the production identity and direct operating system write boundary on the installed host."])


def debt(j):
    from host_controls import debt as protected_closure

    p0 = j.advance("P0", 0, "Requested", held=True, reject="Blocking hold")
    j.progress("P1", 1)
    dep = dict(dependencies={"P1": 1})
    j.progress("dependent", 2, **dep)
    p1 = j.advance("dependent", 2, "Assigned", reject="Incomplete dependency", **dep)
    j.progress("P2", 1)
    p3 = j.progress("P3", 1)
    return dict(hold=p0, dependency=p1, backlog=p3["Revision"], **protected_closure())


def service_dependency_policy(folder):
    """Compile the adopted opt-in VC3700 rule in a fixture analyzer."""
    folder.mkdir()
    sources = root / "upstream/ifx/src"
    adopted = {
        "Ifx.Roslyn.Core": ("Layer", "ProjectType", "VolatilityLevel", "DiagnosticIds"),
        "Ifx.Roslyn.Analyzers/Helpers": ("ProjectAnalyzer", "TypeDependencies"),
        "Ifx.Roslyn.Analyzers/Rules": ("ServiceToServiceDependencyRule",),
    }
    for source, names in adopted.items():
        for name in names:
            name += ".cs"
            (folder / name).write_bytes((sources / source / name).read_bytes())
    (folder / "ServiceDependencyAnalyzer.cs").write_text("""\
using System.Collections.Immutable;
using Microsoft.CodeAnalysis;
using Microsoft.CodeAnalysis.Diagnostics;
using vc.Ifx.Roslyn.Analyzers.Rules;

[DiagnosticAnalyzer(LanguageNames.CSharp)]
public sealed class ServiceDependencyAnalyzer : DiagnosticAnalyzer
{
    public override ImmutableArray<DiagnosticDescriptor> SupportedDiagnostics =>
        [ServiceToServiceDependencyRule.Rule];

    public override void Initialize(AnalysisContext context) =>
        ServiceToServiceDependencyRule.Initialize(context);
}
""", encoding="utf-8")
    project = folder / "ServiceDependencyAnalyzer.csproj"
    project.write_text("""\
<Project Sdk="Microsoft.NET.Sdk">
  <PropertyGroup><TargetFramework>net10.0</TargetFramework></PropertyGroup>
  <ItemGroup>
    <Reference Include="Microsoft.CodeAnalysis"
               HintPath="$(MSBuildToolsPath)/Roslyn/bincore/Microsoft.CodeAnalysis.dll"
               Private="false" />
  </ItemGroup>
</Project>
""", encoding="utf-8")
    command("dotnet", "build", project, "-m:1", "--disable-build-servers",
            "-p:UseSharedCompilation=false", "-p:NuGetAudit=false", cwd=folder)
    return folder / "bin/Debug/net10.0/ServiceDependencyAnalyzer.dll"


def contracts(j):
    dep = dict(kind="service", dependencies={"access": 7})
    j.progress("provider", 2, **dep)
    early = j.advance("provider", 2, "Assigned", reject="stale dependency", **dep)
    fixture = j.db.parent
    policy = service_dependency_policy(fixture / "analyzer")

    def build(name, code, *references, executable=False, check_service=False, reject=False,
              directory=None, project_references=()):
        folder = fixture / (directory or name)
        folder.mkdir()
        (folder / "Source.cs").write_text(code, encoding="utf-8")
        refs = "".join(f'<Reference Include="{ref.stem}">'
                       f'<HintPath>../{ref.relative_to(fixture).as_posix()}</HintPath>'
                       '</Reference>' for ref in references)
        if check_service:
            refs += f'<Analyzer Include="../{policy.relative_to(fixture).as_posix()}" />'
        metadata = ""
        if project_references:
            targets = root / "upstream/ifx/src/Ifx.Roslyn.Analyzers/buildTransitive/vc.Ifx.Roslyn.Analyzers.targets"
            metadata = f"<Import Project={quoteattr(targets.as_posix())} />"
            refs += "".join(f"<ProjectReference Include={quoteattr(project.as_posix())} />"
                            for project in project_references)
        project = folder / (name + ".csproj")
        output = "Exe" if executable else "Library"
        project.write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><TargetFramework>net10.0'
                           f'</TargetFramework><OutputType>{output}</OutputType>'
                           f'</PropertyGroup>{metadata}<ItemGroup>{refs}</ItemGroup></Project>', encoding="utf-8")
        result = command("dotnet", "build", project, "-m:1", "--disable-build-servers",
                         "-p:UseSharedCompilation=false", "-p:NuGetAudit=false", "-warnaserror:VC3700",
                         cwd=fixture, ok=not reject)
        assembly = folder / "bin/Debug/net10.0" / (name + ".dll")
        if reject:
            check("error VC3700:" in result and not assembly.exists(),
                  "The adopted service-dependency policy did not deny the build: " + result)
            return result
        return command("dotnet", assembly, cwd=fixture).strip() if executable else assembly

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
    feed = fixture / "approved-feed"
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
                     "public int Get() => store.Read(); }", manager_dll, access_dll, check_service=True)
    approved_consumer = sha256(consumer.read_bytes()).hexdigest()
    j.advance("provider", 3, "In Progress", worker=True, **provider_scope)
    provider = build("Access.Store.Service", "public class Store : IStore { public int Read() => 1; }", access_dll)
    violation = build("Manager.Orders.Service", "public class Orders(Store store) : IOrders { "
                      "public int Get() => store.Read(); }", manager_dll, access_dll, provider,
                      check_service=True, reject=True, directory="forbidden-consumer")
    provider_project = fixture / "Access.Store.Service/Access.Store.Service.csproj"
    direct = build("Manager.Orders.Service", "public class UnusedProjectReference {}",
                   check_service=True, reject=True, directory="forbidden-project",
                   project_references=(provider_project,))
    forbidden = "'Manager.Orders.Service' should not depend on Service project 'Access.Store.Service'"
    check(forbidden in violation and forbidden in direct, "Wrong forbidden dependency")
    check(sha256(consumer.read_bytes()).hexdigest() == approved_consumer, "The denied build changed the approved caller")
    result = build("Interaction", "System.Console.Write(new Orders(new Store()).Get());",
                   consumer, provider, manager_dll, access_dll, executable=True)
    check(result == "1", "Manager did not return the Access result")
    run = j.evidence / "delivery.json"
    data = json.loads(run.read_bytes())
    data["runs"]["UC1"]["mode"] = "substitute"
    run.write_text(json.dumps(data))
    command("dotnet", delivery, "gate", "integrated", j.evidence / "scope.json", run, ok=False)
    return dict(early=early, publication=missing, unpublished=unpublished, published=consumer_scope["publications"],
                managerBeforeProvider=approved_consumer, forbiddenReference="VC3700", forbiddenProjectReference="VC3700",
                provider=sha256(provider.read_bytes()).hexdigest(), result=result, substituteRejected=True,
                gaps=["Uses an isolated publication fixture and opts into VC3700 for declared and direct Service dependencies. "
                      "Verify the deployed dependency gate and both services independently."])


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
    if n == 26:
        return plans()
    if n == 27:
        from clone_review import exercise

        return exercise()
    if n == 28:
        from ifx_rollout import exercise

        return exercise()
    with TemporaryDirectory() as folder:
        return {29: debt, 31: contracts, 32: rebind}[n](Journal(Path(folder)))
