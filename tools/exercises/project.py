"""Exercise the source validator, deployment boundary and isolated Agentic host."""
from hashlib import sha256
import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
from tempfile import TemporaryDirectory

from common import ag, check, command, delivery, gov, root, validator
from journal import Journal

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
            return dict(**registry(folder, n), gaps=["One stopped supervisor cycle does not demonstrate independent monitoring of a running host."])
        if n == 16:
            return dict(**registry(folder, n), gaps=["Document ownership and launch expiry do not prove ad hoc grant expiry or CEO/Scribe-controlled resumption."])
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
            result["migration"] = drift("migration.sql", b"CREATE TABLE x(id INT)", b"CREATE TABLE x(id TEXT)")
            result["gaps"] = ["Bind actual migration bytes to approval and independently verify rehearsal and promotion reconciliation on the qualified deployment."]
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
var client = GetLayer("Client.Gamer.Blazor");
foreach (var target in new[] { "Access.Game.Contract", "Manager.Game.Contract" })
    System.Console.WriteLine(IsLayerDependencyAllowed(client, GetLayer(target)));
""")
    command("dotnet", "build", "-m:1", "-p:NuGetAudit=false", cwd=folder)
    values = command("dotnet", folder / "bin/Debug/net10.0/Probe.dll").splitlines()
    check(values == ["False", "True"], "Client layer dependency boundary regressed")
    return dict(clientToAccessAllowed=False, clientToManagerAllowed=True)
