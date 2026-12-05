# Smoke testing

## Framework integration

Install Git, Python 3.10 or later, PowerShell 7, the .NET 8 runtime, and the .NET SDK pinned by vc.Ifx in its `global.json`. Create clean checkouts named `governance`, `ifx`, and `agentic` under a common directory, at the exact commits in [framework-lock.json](../framework-lock.json).

From the framework checkout:

```text
python tools/smoke.py --checkouts <common-checkout-directory>
```

The command verifies the pins, builds the Governance validator and Ifx runtime, builds the Agentic delivery adapter against those binaries, and runs Agentic's cross-repository fixture in a disposable environment. It returns nonzero on a pin mismatch, build failure, or fixture failure. The fixture exercises durable PM generation checks, work transitions, receipts, and publication behavior. A second fixture provisions an isolated host, tests the delivery validator against synthetic qualification records and dispatches a single approved planning assignment through a local HTTP test provider. It checks that implementation is refused until planned and that missing evidence blocks restart. Neither fixture qualifies a deployed suite.

GitHub Actions runs the same command. When component repositories require authentication, set the `FRAMEWORK_READ_TOKEN` repository secret to a credential with read access to the pinned repositories. Public components can be checked out with the default workflow token.

## Application suite smoke test

Run `vc framework smoke --application PATH` with the trusted test executable in a disposable suite environment. See [suite commands](operations.md).

The Test Architect specifies the cases and pass criteria. An independent Test Developer implements one repeatable command for a disposable suite environment.

1. Deploy the actual candidate and check startup and dependency readiness.
2. Run one approved critical journey through the suite's public entry point and verify its output and persisted effects.
3. Exercise one important rejection or restart boundary and verify the resulting state.
4. Capture candidate identity, configuration, cases, and observed results. Return nonzero on failure and clean up the environment.

Run this check during development before broader integration tests. Release acceptance, UAT, and deployed-harness qualification follow the adopted Governance gates. Gamer will supply its own smoke command and evidence once the application suite is implemented.
