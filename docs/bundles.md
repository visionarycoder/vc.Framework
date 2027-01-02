---
title: Selective framework distributions
tags: [framework, distribution]
last_updated: 2027-01-02
---

# Selective framework distributions

The Framework CLI packages one managed distribution and three selected distributions. A distribution is the CLI plus the staged assets of the repositories that its dependency lock selects. Every package carries a `bundle-manifest.json` that records its provenance: the dependency lock digest, the Framework revision, the component revisions, the package versions, and the compiled components.

## Distributions

| Distribution | Dependency lock | Staged assets | Use |
| --- | --- | --- | --- |
| Managed | baseline [framework-lock.json](../framework-lock.json), schema 1 | Governance docs and templates, Agentic runtime and role modules, Ifx license header, compiled Governance validator, delivery sample assemblies | Protected startup and the full managed workflow |
| Agentic module | selected, schema 2, `agentic.module` | Agentic runtime, role modules, module catalog, templates | Agent development without Governance, Ifx, or Lingua checkouts |
| Governance check | selected, schema 2, `governance.checks` | Governance docs and templates, compiled Governance validator | Run Governance checks with their own inputs |
| Lingua export | selected, schema 2, `lingua.export` | Lingua grammar, lexicons, ontology, export and conformance tools | Export Lingua specifications and conform messages for the selected domain |

The managed layout is unchanged for existing consumers: the same staged files, the same compiled components, and the same protected checks. Selected distributions stage only the selected repositories. Unselected repositories are never staged, fetched, or required. Lingua data and adapters appear only when Lingua is selected.

## Building distributions

Install the [smoke test prerequisites](smoke-testing.md) and build the pinned combination first; the managed and Governance distributions carry compiled assemblies.

~~~powershell
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
python tools/framework.py hydrate --checkouts upstream --json
python tools/smoke.py --checkouts upstream
python tools/bundle.py --checkouts upstream --output dist/managed
~~~

Generate a selected dependency lock for the capabilities the suite needs, then bundle from that lock. The `bundles.yml` CI workflow builds all four distributions on every pull request and every push to main, verifies them, and records the digests in the job summary.

~~~powershell
python tools/bundle.py --checkouts upstream --output dist/agentic --lock dist/locks/agentic.json --version 0.9.2-agentic.1
~~~

## Bundle manifest

Every package contains `bundle-manifest.json` at the tool root. The manifest records:

- the dependency lock: schema version, SHA-256 digest, and for selected locks the capabilities and settings;
- the Framework revision that built the package; `revision.txt` carries the same value;
- the staged repositories with their exact component revisions;
- the package versions the lock selects;
- the compiled components: the Governance validator and the delivery assemblies;
- for the Lingua distribution: the grammar file, the profile lexicons, and the resolved ontology files.

## Verification contract

`python tools/bundle.py --verify` re-checks a built distribution against its SHA256SUMS digest and, when a lock is supplied, against that lock. Verification fails when:

- the package digest differs from SHA256SUMS — digest mismatch;
- a path claimed by the manifest is absent from the package — missing selected asset;
- `revision.txt` differs from the manifest;
- an expected dependency lock was recorded and the package was built from a different lock — unrelated release.

Building fails before packing when a selected module guide or the module catalog is absent. A protected runtime starts only from the managed distribution; starting it from a selected distribution fails with the published managed-configuration error.

## Installed-artifact tests

The proposed [duplicate prevention release](code-reuse-deployment.md#compatibility-and-release-authority) requires additional assets in a future managed distribution, including the complete language binding. The current managed layout and selected distributions do not qualify for that capability. See the additional [installation checks](code-reuse-acceptance.md#distribution-and-provisioning).

`tests/test_bundles.py` runs the installed-artifact checks. Set `VC_TEST_BUNDLES` to the directory holding the built distributions: `managed`, `agentic`, `governance`, and `lingua`, each with its package, SHA256SUMS, and recorded `lock.json`. Set `VC_TEST_IFX` to an Ifx checkout for the selected-package consumption check. The tests adopt, hydrate, and verify each distribution from an empty directory, confirm that unselected siblings are unavailable, run the Governance check with its own inputs, exercise the protected startup path, export and conform a Lingua message, and restore the selected Ifx packages without the main package providers.

[Topic index](index.md) · [Table of contents](toc.md)
