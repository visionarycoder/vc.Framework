---
title: Build vc.Framework from pinned sources
tags: [framework, distribution]
---

# Build vc.Framework from pinned sources

Use a clean Framework checkout at the revision recorded by the suite. CI verifies the pinned source build and tests the Framework CLI on Windows and Linux. The [CLI project](../src/Vc/Vc.csproj) declares the package version. See [GitHub Releases](https://github.com/visionarycoder/vc.Framework/releases) for published Framework packages.

Install the [smoke test prerequisites](smoke-testing.md). From the Framework root, in PowerShell 7, populate an empty `upstream` directory and verify the combination.

~~~powershell
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
$repos = (Get-Content framework-lock.json -Raw | ConvertFrom-Json).repositories
foreach ($item in $repos.PSObject.Properties) {
    $path = "upstream/$($item.Name)"
    git clone --no-checkout "https://github.com/$($item.Value.repository).git" $path
    git -C $path checkout --detach $item.Value.revision
}
python tools/smoke.py --checkouts upstream
python tests/test_exercises.py
python tests/test_framework.py
python tools/framework.py doctor --json
~~~

The smoke command builds the pinned Ifx and Governance sources and supplies their assemblies to the Agentic delivery adapter. Normal .NET restore downloads third-party dependencies. Reuse an existing clean checkout only after verifying its revision.

## Governance Validator for developers

The adopted Governance release packages the `vc-governance-validator` command as the `vc.Governance.Validator` .NET tool. Obtain the `governance-validator-tool` artifact from the successful CI run for the adopted Governance commit. Extract its package to a local feed. Create a tool manifest with `dotnet new tool-manifest` if the consuming repository needs one.

~~~powershell
dotnet tool install vc.Governance.Validator --version 2.18.5 --add-source 'C:\Packages'
dotnet tool run vc-governance-validator -- --help
~~~

The command targets .NET 8 and validates repository documentation, Logical Software Integrity manifests, and delivery records. Follow the [Governance tool and restore instructions](https://github.com/visionarycoder/vc.Governance/blob/d9c4c1ac7a12150f59f92122db843df81265ac12/tools/TOOLS.md#install-the-validator-tool) when aligning a suite with a different pinned version.

## Protected deployment

Use absolute paths under the operator-controlled Framework checkout for these launch fields.

| Field | Path |
| --- | --- |
| governance | `upstream/governance` |
| validator | `upstream/governance/tools/governance-validator/bin/Release/net8.0/GovernanceValidator.dll` |
| delivery | `upstream/agentic/samples/delivery/bin/Release/net10.0/Delivery.dll` |

Record the source revisions, build hashes and configuration outside worker control. Follow [suite adoption](adoption.md) and [operations](operations.md). Use `python tools/framework.py` in place of `vc framework` and specify `--suite` when working outside the suite. Preserve the previous checkout and evidence during upgrades. Repeat qualification after changes and obtain independent decisions before dispatch.
