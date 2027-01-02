---
title: Framework table of contents
tags: [framework, index, navigation]
last_updated: 2027-01-02
---

# Framework table of contents

[Topic index](index.md) · [Repository overview](../README.md)

## Framework

- [vc.Framework](../README.md)
  - [Proposed duplicate prevention](../README.md#proposed-duplicate-prevention)
  - [Agent startup](../README.md#agent-startup)
  - [Stand-alone governance framework](../README.md#stand-alone-governance-framework)

- [Framework documentation](index.md)
  - [Adopt the framework](index.md#adopt-the-framework)
  - [Design and verify a suite](index.md#design-and-verify-a-suite)
  - [Review proposed duplicate prevention](index.md#review-proposed-duplicate-prevention)
  - [Start an agent](index.md#start-an-agent)

## Installation and operation

- [Build vc.Framework from pinned sources](distribution.md)
  - [Selective distributions](distribution.md#selective-distributions)
  - [Governance Validator for developers](distribution.md#governance-validator-for-developers)
  - [Protected deployment](distribution.md#protected-deployment)

- [Selective framework distributions](bundles.md)
  - [Distributions](bundles.md#distributions)
  - [Building distributions](bundles.md#building-distributions)
  - [Bundle manifest](bundles.md#bundle-manifest)
  - [Verification contract](bundles.md#verification-contract)
  - [Installed-artifact tests](bundles.md#installed-artifact-tests)

- [Adopt the framework in an application suite](adoption.md)
  - [Suggested suite paths](adoption.md#suggested-suite-paths)
  - [Client project layout](adoption.md#client-project-layout)
  - [Materialize adopted sources](adoption.md#materialize-adopted-sources)
  - [Gate-artifact hooks](adoption.md#gate-artifact-hooks)
  - [Author documents](adoption.md#author-documents)
  - [Resolve the two Ifx layers](adoption.md#resolve-the-two-ifx-layers)
  - [Change the baseline](adoption.md#change-the-baseline)

- [Suite commands and evidence](operations.md)
  - [Stage an application repository](operations.md#stage-an-application-repository)
  - [Adopt selected capabilities](operations.md#adopt-selected-capabilities)
  - [Operate the host](operations.md#operate-the-host)
  - [Provision and run services](operations.md#provision-and-run-services)
  - [Review progress and decisions](operations.md#review-progress-and-decisions)
  - [Qualify an installation](operations.md#qualify-an-installation)
  - [Detect baseline drift](operations.md#detect-baseline-drift)
  - [Re-validate on a cadence](operations.md#re-validate-on-a-cadence)
  - [Upgrade a suite](operations.md#upgrade-a-suite)
  - [Uninstall a suite](operations.md#uninstall-a-suite)

## Design and verification

- [Cross-cutting concerns in system design](cross-cutting-concerns.md)
  - [Identify what changes](cross-cutting-concerns.md#identify-what-changes)
  - [Example of independent escalation](cross-cutting-concerns.md#example-of-independent-escalation)
  - [Review before approval](cross-cutting-concerns.md#review-before-approval)

- [Smoke testing](smoke-testing.md)
  - [Framework integration](smoke-testing.md#framework-integration)
  - [Coordinated compatibility](smoke-testing.md#coordinated-compatibility)
  - [Application suite smoke test](smoke-testing.md#application-suite-smoke-test)

- [Development harness qualification](development-qualification.md)
  - [Run the complete diagnostic inventory](development-qualification.md#run-the-complete-diagnostic-inventory)
  - [Protected run and decision](development-qualification.md#protected-run-and-decision)

## Proposed duplicate prevention

- [Shared duplicate code prevention](duplicate-code-prevention.md)
  - [Scope and terms](duplicate-code-prevention.md#scope-and-terms)
  - [Index the existing codebase](duplicate-code-prevention.md#index-the-existing-codebase)
  - [Method embeddings and source lookup](duplicate-code-prevention.md#method-embeddings-and-source-lookup)
  - [Dual embeddings and token budget](duplicate-code-prevention.md#dual-embeddings-and-token-budget)
  - [Resolve a finding](duplicate-code-prevention.md#resolve-a-finding)
  - [Install and initialize the shared capability](duplicate-code-prevention.md#install-and-initialize-the-shared-capability)
  - [Initialize and maintain the vector tables](duplicate-code-prevention.md#initialize-and-maintain-the-vector-tables)
  - [Before any source change](duplicate-code-prevention.md#before-any-source-change)
  - [At the write boundary and afterward](duplicate-code-prevention.md#at-the-write-boundary-and-afterward)
  - [Independent harness sessions](duplicate-code-prevention.md#independent-harness-sessions)
  - [Acceptance and qualification](duplicate-code-prevention.md#acceptance-and-qualification)
  - [Adoption sequence](duplicate-code-prevention.md#adoption-sequence)

- [Install and upgrade managed duplicate prevention](code-reuse-deployment.md)
  - [Compatibility and release authority](code-reuse-deployment.md#compatibility-and-release-authority)
  - [Provision the stopped deployment](code-reuse-deployment.md#provision-the-stopped-deployment)
  - [Build and qualify the first generation](code-reuse-deployment.md#build-and-qualify-the-first-generation)
  - [Maintain, upgrade and retire](code-reuse-deployment.md#maintain-upgrade-and-retire)

- [Managed duplicate prevention deployment acceptance](code-reuse-acceptance.md)
  - [Evidence required for a decision](code-reuse-acceptance.md#evidence-required-for-a-decision)
  - [Controlled inputs](code-reuse-acceptance.md#controlled-inputs)
  - [Distribution and provisioning](code-reuse-acceptance.md#distribution-and-provisioning)
  - [Initial capture and operation](code-reuse-acceptance.md#initial-capture-and-operation)
  - [Coordinated upgrade and recovery](code-reuse-acceptance.md#coordinated-upgrade-and-recovery)
  - [Pass rule](code-reuse-acceptance.md#pass-rule)

## Agent entry points

- [Framework agent instructions](../AGENTS.md)
  - [Start here](../AGENTS.md#start-here)
  - [Repository scope](../AGENTS.md#repository-scope)

- [Claude Code instructions](../CLAUDE.md)

- [Gemini CLI instructions](../GEMINI.md)

- [GitHub Copilot instructions](../.github/copilot-instructions.md)
