---
title: Installing and packaging vc.Framework
tags: [framework, distribution]
---

# Installing and packaging vc.Framework

## Install a tested build

Download the `.nupkg` and `SHA256SUMS` assets from the [GitHub release](https://github.com/visionarycoder/vc.Framework/releases) matching the Framework revision in your suite workflow. Put both files in a dedicated, empty folder. Verify the tag, commit and successful [integration workflow](../.github/workflows/smoke.yml) before trusting the package. The checksum detects corruption. It cannot establish who produced the package.

On PowerShell, with the .NET 10 SDK, .NET 8 runtime for the validator, Git and Python 3.10 or later available, run the following in that folder.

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
| Provisioning and supervised dispatch | `agentic/runtime/service.md` |
| Qualification procedure | `agentic/runtime/qualification.md` |
| Source commit and component revisions | `revision.txt` and `framework-lock.json` |

Compare the revision printed by `doctor` with the tagged commit before initialization. Follow [suite adoption](adoption.md). A tool installation does not grant authority or qualify a host. For upgrades, retain the previous package and evidence, stage the replacement separately, review the suite upgrade plan, obtain the authorized decision and repeat qualification before dispatch.

## Build a candidate

Use fresh checkouts at the [locked revisions](../framework-lock.json) with the [smoke test prerequisites](smoke-testing.md). Run these commands from the Framework checkout.

~~~sh
python tools/smoke.py --checkouts upstream
python tools/bundle.py --checkouts upstream --output artifacts
~~~

The packaging step rechecks each upstream checkout, stages tracked resources and Release outputs, then verifies the staged bytes inside the NuGet tool package. The output directory receives the versioned package and SHA256SUMS. Use an empty artifact directory for each candidate. The integration workflow exercises both source and installed commands on Windows and Linux. This process does not publish to a public package feed.

## Publish a version

Set the three-part `Version` in [Vc.csproj](../src/Vc/Vc.csproj) before merging a release. Pull requests produce candidate artifacts for review. After a push to `main` or a manual run on `main`, the release job waits for the integration build and both installed CLI tests. It verifies the exact package checksum, embedded commit and current branch tip, then publishes that tested package and checksum under `v<Version>`. Only the release job has write access. Suites still require local qualification.

If no run starts after a merge, select **Actions → Framework integration smoke test → Run workflow** on `main`. A published version is preserved. Bump the version to publish different bytes. A tag left by an interrupted job can be reused only at the same commit. Reconcile any incomplete draft with its owner before retrying.
