---
title: Build vc.Framework from pinned sources
tags: [framework, distribution]
last_updated: 2027-01-02
---

# Build vc.Framework from pinned sources

Use a clean Framework checkout at the revision recorded by the suite. CI verifies the pinned source build and tests the Framework CLI on Windows and Linux. The [CLI project](../src/Vc/Vc.csproj) declares the package version. See [GitHub Releases](https://github.com/visionarycoder/vc.Framework/releases) for published Framework packages.

Install the [smoke test prerequisites](smoke-testing.md). From the Framework root, in PowerShell 7, populate an empty `upstream` directory and verify the combination.

~~~powershell
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
python tools/framework.py hydrate --checkouts upstream --json
python tools/smoke.py --checkouts upstream
python tests/test_exercises.py
python tests/test_framework.py
python tools/framework.py doctor --json
~~~

By default, hydration fetches the exact commits from the Framework release's lock into detached checkouts and stops before fetching if the current suite lock differs. Use the suite's adopted Framework release to qualify the combination. To recover source checkouts directly from an existing suite lock, use [suite-lock hydration](adoption.md#materialize-adopted-sources) with a dedicated directory outside the suite. Hydration reuses clean checkouts at the requested commits. If one source is temporarily unavailable, retry the same command after access is restored. If a destination contains local changes, a different revision, or an unrelated directory, use a separate checkout directory.

The smoke command builds the pinned Ifx and Governance sources and supplies their assemblies to the Agentic delivery adapter. Normal .NET restore downloads third-party dependencies.

## Selective distributions

The CLI also packages selected distributions: an Agentic module distribution, a Governance check distribution, and a Lingua export distribution. Each stages only the repositories its dependency lock selects, and each records a bundle manifest with its provenance. See [the distribution contract](bundles.md) for contents, building, verification, and the installed-artifact tests.

## Governance Validator for developers

The adopted Governance release packages the `vc-governance-validator` command as the `vc.Governance.Validator` .NET tool. Obtain the `governance-validator-tool` artifact from the successful CI run for the adopted Governance commit. Extract its package to a local feed. Create a tool manifest with `dotnet new tool-manifest` if the consuming repository needs one. This example uses the Governance tool version declared at the commit in this Framework baseline. For another adopted baseline, use the tool version declared at its Governance pin.

~~~powershell
dotnet tool install vc.Governance.Validator --version 0.9.2 --add-source 'C:\Packages'
dotnet tool run vc-governance-validator -- --help
~~~

The command targets .NET 8 and validates repository documentation, Logical Software Integrity manifests, and delivery records. Follow the [Governance tool and restore instructions](https://github.com/visionarycoder/vc.Governance/blob/3fc4679d9a53392ebd49cbc0f3723aa8cca03486/tools/TOOLS.md#install-the-validator-tool) when aligning a suite with a different pinned version.

## Protected deployment

Use absolute paths under the operator-controlled Framework checkout for these launch fields.

| Field | Path |
| --- | --- |
| governance | `upstream/governance` |
| validator | `upstream/governance/tools/governance-validator/bin/Release/net8.0/GovernanceValidator.dll` |
| delivery | `upstream/agentic/samples/delivery/bin/Release/net10.0/Delivery.dll` |

Record the source revisions, build hashes and configuration outside worker control. Follow [suite adoption](adoption.md) and [operations](operations.md). Use `python tools/framework.py` in place of `vc framework` and specify `--suite` when working outside the suite. Preserve the previous checkout and evidence during upgrades. Repeat qualification after changes and obtain independent decisions before dispatch.

[Topic index](index.md) · [Table of contents](toc.md)
