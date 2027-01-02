---
title: Smoke testing
tags: [framework, smoke-testing, verification]
last_updated: 2027-01-02
---

# Smoke testing

## Framework integration

Install Git, Python 3.10 or later, PowerShell 7, the .NET 8 and .NET 10 runtimes, and the SDK selected by [vc.Ifx's global.json](https://github.com/visionarycoder/vc.Ifx/blob/7e007955499aff1fc819aee2caacaaef676f0d09/global.json). Create clean checkouts named `governance`, `ifx`, and `agentic` under a common directory, at the exact commits in [framework-lock.json](../framework-lock.json). The `lingua` pin records the vc.Lingua agent communication language specification; the manifest validation checks its revision, and the smoke run builds nothing from it.

From the framework checkout:

```text
python tools/smoke.py --checkouts <common-checkout-directory>
```

The command verifies the pins, builds the Governance Validator and Ifx runtime, and builds the Agentic delivery adapter against those binaries. The delivery fixture checks PM generation, work transitions, receipts, and publication. The runtime fixture exercises discovery before ontology publication, design after a current publication, stale assignment blocking, and implementation dispatch with planned evidence. It uses a local HTTP test provider and synthetic qualification records. The command returns nonzero on a pin mismatch, build failure, or fixture failure. Use the [protected qualification procedure](development-qualification.md#protected-run-and-decision) for the deployed suite.

GitHub Actions also runs the qualification exercise tests and verifies the Framework source CLI on Windows and Linux. When component repositories require authentication, set the `FRAMEWORK_READ_TOKEN` repository secret to a credential with read access to the pinned repositories. Public components can be checked out with the default workflow token.

## Coordinated compatibility

[Coordinated compatibility](../.github/workflows/compatibility.yml) validates the
exact candidate revisions in [compatibility-lock.json](../compatibility-lock.json).
This lock selects integration inputs before they enter a published Framework baseline.
Every job prints its selected revisions.

| Check | Selected components | Verified behavior |
| --- | --- | --- |
| Ifx instructions | Ifx and Agentic | Ifx instructions, project settings, adapters, and required Agentic skills |
| Governance references | Agentic and Governance | Agentic document and section links, and Governance role skill references |
| Language conformance | Agentic and Lingua | Software export, validated message corpus, and rejection of a mismatched manifest digest |
| Language mapping | Governance and Lingua | Committed Task states resolve in the selected Wire and Human lexicons. An unavailable state fails. |
| Managed smoke | Governance, Agentic, and Ifx | Delivery fixture and runtime boundaries at the candidate revisions |

A pair job checks out only its two listed components. Component repositories retain
their local checks. A candidate must pass the applicable coordinated checks before
its revisions are selected for a Framework release.

Run a pair with clean checkouts at the selected revisions. The language checks
require PyYAML 6.0.3. The Ifx instructions check requires Node.js.

```
python tools/check_compatibility.py --check governance-references --checkouts <common-checkout-directory>
```

## Application suite smoke test

Run `vc framework smoke --application PATH` with the trusted test executable in a disposable suite environment. See [suite commands](operations.md).

The Test Architect specifies the cases and pass criteria. An independent Test Developer implements one repeatable command for a disposable suite environment.

1. Deploy the actual candidate and check startup and dependency readiness.
2. Run one approved critical journey through the suite's public entry point and verify its output and persisted effects.
3. Exercise one important rejection or restart boundary and verify the resulting state.
4. Capture candidate identity, configuration, cases, and observed results. Return nonzero on failure and clean up the environment.

Run this check during development before broader integration tests. Release acceptance, UAT, and deployed-harness qualification follow the adopted Governance gates. Each implementing application suite supplies its own smoke command and evidence.

[Topic index](index.md) · [Table of contents](toc.md)
