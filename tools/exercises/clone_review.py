"""Exercise independent duplicate analysis and scoped reuse decisions."""
import json

from common import check
from host_controls import audit_debt, candidate, construction, duplicate_run, journal, review, verified
from plan_gate import digest


TAX = "src/Manager.Orders.Service/TaxRule.cs"
DISCOUNT = "src/Engine.Pricing.Service/DiscountRule.cs"
IMPORT = "src/Manager.Orders.Service/ImportFormatter.cs"
EXPORT = "src/Engine.Transfers.Service/ExportFormatter.cs"
REVISION = "src/Manager.Orders.Service/RevisionMarker.cs"
PRIOR = "internal static class RevisionMarker { internal const int Revision = 1; }\n"
UPDATED = "internal static class RevisionMarker { internal const int Revision = 2; }\n"
PROPOSED_COMPONENTS = ["engine/transfers", "manager/orders"]


def method_source(type_name, signature, body):
    return f"internal static class {type_name}\n{{\n    {signature}\n    {{\n{body}    }}\n}}\n"


def fixture_sources():
    amount = """        if (value < 0m) throw new System.ArgumentOutOfRangeException(nameof(value));
        var rounded = decimal.Round(value, 2, System.MidpointRounding.AwayFromZero);
        var adjusted = rounded / 10m;
        return adjusted < 0m ? 0m : adjusted;
"""
    formatting = """        System.ArgumentNullException.ThrowIfNull(value);
        var trimmed = value.Trim();
        var collapsed = string.Join(" ", trimmed.Split(' ', System.StringSplitOptions.RemoveEmptyEntries));
        return collapsed.ToUpperInvariant();
"""
    return {
        TAX: method_source("TaxRule", "internal static decimal CalculateTax(decimal value)", amount),
        DISCOUNT: method_source("DiscountRule", "internal static decimal CalculateDiscount(decimal value)", amount),
        IMPORT: method_source("ImportFormatter", "internal static string NormalizeImport(string value)", formatting),
        EXPORT: method_source("ExportFormatter", "internal static string NormalizeExport(string value)", formatting),
        REVISION: PRIOR,
        "src/Manager.Orders.Service/Generated/Fixture.g.cs": "internal class GeneratedFixture {}\n",
        "infra/orders/fixture.yml": "resource: orders-clone-test\n",
    }


def findings(log, expected_files):
    report = json.loads(log.read_bytes())
    groups = {frozenset(location["path"] for location in places): key
              for key, places in report["findings"].items()}
    independent, shared = frozenset((TAX, DISCOUNT)), frozenset((IMPORT, EXPORT))
    check(report["complete"] and set(report["coverage"]) == {"production", "tests", "infrastructure", "generated"}
          and report["scannedFiles"] == expected_files and not report["skippedFiles"]
          and len(report["findings"]) == 2 and groups.keys() == {independent, shared},
          "The independent scanner missed or conflated the two clone groups")
    return dict(independent=groups[independent], shared=groups[shared])


def disposition(call, scan, findings, *, actor="aa/ifx", denied=False, shared=False):
    fields = dict(scan=scan, finding=findings["shared" if shared else "independent"])
    if shared:
        fields.update(outcome="proposed", rationale="Both formatters implement the same domain-neutral text normalization.",
                      components=PROPOSED_COMPONENTS)
    else:
        fields.update(outcome="dismissed", rationale="Reject IFX extraction. Tax and discount rules and "
                      "their contracts belong to components with independent business reasons to change.")
    return call("review-duplicate", actor, denied=denied, **fields)


def decide(call, proposal, *, actor="sa", denied=False, components=PROPOSED_COMPONENTS):
    return call("decide-duplicate-proposal", actor, denied=denied, proposal=proposal, outcome="approved",
                rationale="Share the transfer format without coupling the tax and discount rules.",
                components=components, dependencies=["contract/transfers@1"],
                migration="work/ifx/transfer-format@1", design="design/ifx/transfer-format@1")


def revised_candidate(call):
    key = "orders-revised"
    plan = call.work.stage_plan(key, "developer", paths={REVISION: dict(op="replace", sha256=digest(PRIOR))})
    job = call.begin(key, "developer", construction=plan)
    return job, candidate(call, job, path=REVISION, content=UPDATED)


def exercise():
    sources = fixture_sources()
    expected_files = len(sources) + 2
    with construction(extra_workers=("aa/ifx",), sources=sources) as (call, job):
        original = candidate(call, job)
        result, log = duplicate_run(call, original, "first-duplicate-scan")
        original_matches = findings(log, expected_files)
        denied = {}
        denied["contributorScan"] = call("record-duplicate-scan", "developer", id=result["id"], denied=True)
        denied["functionalSubstitution"] = call("approve-verification", "ta", id=result["id"],
                                                resultSha256=result["resultSha256"], denied=True)
        clean = log.read_bytes()
        log.write_bytes(clean + b"\n")
        denied["corruptedScan"] = call("record-duplicate-scan", "observer", id=result["id"], denied=True)
        log.write_bytes(clean)
        first_scan = call("record-duplicate-scan", "observer", id=result["id"])
        original_scan = first_scan["reference"]
        check((first_scan["observer"], first_scan["analyzer"], first_scan["candidateSha256"])
              == ("agent/observer", "agent/test-developer", original["sha256"]), "Lost the independent scan binding")
        log.write_bytes(clean + b"\n")
        denied["corruptedReview"] = disposition(call, original_scan, original_matches, denied=True)
        log.write_bytes(clean)
        denied["wrongReviewer"] = disposition(call, original_scan, original_matches, actor="sa", denied=True)
        denied["wrongFinding"] = disposition(call, original_scan, dict(original_matches, independent="0" * 64),
                                             denied=True)
        dismissed = disposition(call, original_scan, original_matches)
        proposed = disposition(call, original_scan, original_matches, shared=True)
        check(dismissed["reference"] != proposed["reference"], "Distinct clone dispositions collapsed")
        denied["wrongDecisionMaker"] = decide(call, proposed["reference"], actor="aa/ifx", denied=True)
        denied["changedScope"] = decide(call, proposed["reference"],
                                       components=["manager/orders", "engine/payment"], denied=True)
        allowed = decide(call, proposed["reference"])

        work, revised = revised_candidate(call)
        revision = revised["reference"]
        check(original["sha256"] != revised["sha256"], "The candidate did not change")
        denied["staleScan"] = call("record-duplicate-scan", "observer", id=result["id"], denied=True)
        denied["staleDisposition"] = disposition(call, original_scan, original_matches, denied=True)
        denied["staleDecision"] = decide(call, proposed["reference"], denied=True)

        decision = verified(call, revised, source=REVISION, content=UPDATED)
        approvals = dict(independentVerification=decision["reference"], approvals=decision["approval"])
        review(call, revised)
        denied["missingScan"] = journal(call, work, "Accepted", 5, revision, approvals, denied=True)
        denied["substitutedScan"] = journal(call, work, "Accepted", 5, revision, approvals,
                                            duplicate_scan=original_scan, denied=True)

        observed, fresh_log = duplicate_run(call, revised, "fresh-duplicate-scan")
        revised_matches = findings(fresh_log, expected_files)
        check(original_matches == revised_matches, "The second scan changed finding identity for unchanged code")
        fresh_scan = call("record-duplicate-scan", "observer", id=observed["id"])["reference"]
        check(original_scan != fresh_scan, "The revised candidate reused the old scan")
        denied["unreviewed"] = journal(call, work, "Accepted", 5, revision, approvals,
                                       duplicate_scan=fresh_scan, denied=True)
        new_dismissal = disposition(call, fresh_scan, revised_matches)
        new_proposal = disposition(call, fresh_scan, revised_matches, shared=True)
        denied["undecided"] = journal(call, work, "Accepted", 5, revision, approvals,
                                      duplicate_scan=fresh_scan, denied=True)
        new_decision = decide(call, new_proposal["reference"])
        denied["missingDebt"] = journal(call, work, "Accepted", 5, revision, approvals,
                                         duplicate_scan=fresh_scan, denied=True)
        shared = revised_matches["shared"]
        audit_debt(call, revision, shared, "P1", "The observed formatter clone remains in this candidate.")
        denied["openDebt"] = journal(call, work, "Accepted", 5, revision, approvals,
                                     duplicate_scan=fresh_scan, denied=True)
        deferral = call("justify-debt", "sa", candidate=revision, finding=shared, risk="Existing repeated formatting",
                        owner="agent/aa/ifx", followUp="work/ifx/transfer-format@1", dueIncrement="next",
                        rationale="Retain the existing two callers until the approved migration is scheduled.")
        call("defer-debt", "ceo", **deferral)
        accepted = journal(call, work, "Accepted", 5, revision, approvals, duplicate_scan=fresh_scan)
        completed = journal(call, work, "Completed", 6, revision, approvals, duplicate_scan=fresh_scan)
        return dict(
            candidates=[original["sha256"], revised["sha256"]],
            scans=[original_scan, fresh_scan], findings=revised_matches, denied=denied,
            dismissals=[dismissed["reference"], new_dismissal["reference"]],
            proposals=[proposed["reference"], new_proposal["reference"]],
            decisions=[allowed["reference"], new_decision["reference"]],
            components=new_decision["components"], deferred=deferral["sha256"],
            accepted=accepted["Revision"], completed=completed["Revision"],
            gaps=["Confirm independent scan execution and reuse decisions for the installed suite."],
        )
