---
title: Framework and application smoke testing
tags: [framework, smoke-testing, verification]
last_updated: 2026-12-14
---

# Smoke testing

## Framework integration

Install Git, Python 3.10 or later, PowerShell 7, the .NET 8 and .NET 10 runtimes, and the SDK selected by [vc.Ifx's global.json](https://github.com/visionarycoder/vc.Ifx/blob/9aab3567082367c04168e1718934f73a6dc0cb31/global.json). Create clean checkouts named `governance`, `ifx`, and `agentic` under a common directory, at the exact commits in [framework-lock.json](../framework-lock.json). The `lingua` pin records the vc.Lingua agent communication language specification; the manifest validation checks its revision, and the smoke run builds nothing from it.

From the framework checkout:

```text
python tools/smoke.py --checkouts <common-checkout-directory>
```

The command verifies the pins, builds the Governance Validator and Ifx runtime, and builds the Agentic delivery adapter against those binaries. The delivery fixture checks PM generation, work transitions, receipts, and publication. The runtime fixture exercises discovery before ontology publication, design after a current publication, stale assignment blocking, and implementation dispatch with planned evidence. It uses a local HTTP test provider and synthetic qualification records. The command returns nonzero on a pin mismatch, build failure, or fixture failure. Use the [protected qualification procedure](development-qualification.md#protected-run-and-decision) for the deployed suite.

GitHub Actions also runs the qualification exercise tests and verifies the Framework source CLI on Windows and Linux. When component repositories require authentication, set the `FRAMEWORK_READ_TOKEN` repository secret to a credential with read access to the pinned repositories. Public components can be checked out with the default workflow token.

## Application suite smoke test

Run `vc framework smoke --application PATH` with the trusted test executable in a disposable suite environment. See [suite commands](operations.md).

The Test Architect specifies the cases and pass criteria. An independent Test Developer implements one repeatable command for a disposable suite environment.

1. Deploy the actual candidate and check startup and dependency readiness.
2. Run one approved critical journey through the suite's public entry point and verify its output and persisted effects.
3. Exercise one important rejection or restart boundary and verify the resulting state.
4. Capture candidate identity, configuration, cases, and observed results. Return nonzero on failure and clean up the environment.

Run this check during development before broader integration tests. Release acceptance, UAT, and deployed-harness qualification follow the adopted Governance gates. Each implementing application suite supplies its own smoke command and evidence.
