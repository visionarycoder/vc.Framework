---
title: Build vc.Framework from pinned sources
tags: [framework, distribution]
---

# Build vc.Framework from pinned sources

Use a clean Framework checkout at the revision in the suite workflow. CI builds from source and tests the source CLI on Windows and Linux. It does not create or publish tool packages. Previous releases remain available for suites pinned to those revisions.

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
python tests/test_framework.py
python tools/framework.py doctor --json
~~~

The smoke command builds Ifx directly and supplies its assembly to the delivery adapter. Normal .NET restore still downloads third-party dependencies. No private Ifx feed or tool installation is required. Reuse an existing clean checkout only after verifying its revision.

## Protected deployment

Use absolute paths under the operator-controlled Framework checkout for these launch fields.

| Field | Path |
| --- | --- |
| governance | `upstream/governance` |
| validator | `upstream/governance/tools/governance-validator/bin/Release/net8.0/GovernanceValidator.dll` |
| delivery | `upstream/agentic/samples/delivery/bin/Release/net10.0/Delivery.dll` |

Record the source revisions, build hashes and configuration outside worker control. Follow [suite adoption](adoption.md) and [operations](operations.md). Use `python tools/framework.py` in place of `vc framework` and specify `--suite` when working outside the suite. Preserve the previous checkout and evidence during upgrades. Repeat qualification after changes and obtain independent decisions before dispatch.
