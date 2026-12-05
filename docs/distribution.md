---
title: Installing and packaging vc.Framework
tags: [framework, distribution]
---

# Installing and packaging vc.Framework

## Install a tested build

Use the `vc-framework` artifact from the approved [integration workflow](../.github/workflows/smoke.yml). Verify the workflow identity, source commit and successful CLI jobs before trusting the artifact. Extract to a dedicated, empty folder. Check the package against SHA256SUMS in that folder. The checksum detects corruption. It cannot establish who produced the package.

On PowerShell, with the .NET 10 SDK, .NET 8 runtime for the validator, Git and Python 3.10 or later available, run the following in the extracted folder.

~~~powershell
$hash, $name = (Get-Content SHA256SUMS) -split '  '
if ((Get-FileHash $name -Algorithm SHA256).Hash -ne $hash) { throw 'Package digest mismatch' }
dotnet tool install --global vc.Framework --source .
vc framework doctor --json
~~~

On Linux use `sha256sum -c SHA256SUMS` for the checksum step and the same installation and diagnostic commands. The launcher expects `python` on Windows and `python3` elsewhere. For side-by-side evaluation install into an empty protected directory with `--tool-path <directory>` in place of `--global`. Invoke that directory's executable explicitly.

Use the `bundle` path from `doctor` to locate the following installed resources. Keep the installation outside worker control and supply absolute paths in the operator grant.

| Grant field or resource | Relative to the bundle |
| --- | --- |
| governance | `governance/` |
| validator | `governance/validator/GovernanceValidator.dll` |
| delivery | `agentic/delivery/Delivery.dll` |
| Host installation and provider instructions | `agentic/runtime/README.md` and `agentic/runtime/providers.md` |
| Qualification procedure | `agentic/runtime/qualification.md` |
| Source commit and component revisions | `revision.txt` and `framework-lock.json` |

Follow [suite adoption](adoption.md). A tool installation does not grant authority or qualify a host. For upgrades, retain the previous package and evidence, stage the replacement separately, review the suite upgrade plan, obtain the authorized decision and repeat qualification before dispatch.

## Build a candidate

Use fresh checkouts at the [locked revisions](../framework-lock.json) with the [smoke test prerequisites](smoke-testing.md). Run these commands from the Framework checkout.

~~~sh
python tools/smoke.py --checkouts upstream
python tools/bundle.py --checkouts upstream --output artifacts
~~~

The packaging step rechecks each upstream checkout, stages tracked resources and Release outputs, then verifies the staged bytes inside the NuGet tool package. The output directory receives the versioned package and SHA256SUMS. Use an empty artifact directory for each candidate. The integration workflow exercises both source and installed commands on Windows and Linux. This process does not publish to a public package feed.
