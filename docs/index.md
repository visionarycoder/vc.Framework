---
title: Framework documentation
tags: [framework, index]
last_updated: 2027-01-02
---

# Framework documentation

[Overview](../README.md) · [Table of contents](toc.md) · [Baseline revisions](../framework-lock.json)

## Adopt the framework

1. [Build from source](distribution.md) and [verify the pinned combination](smoke-testing.md).
2. Choose [managed or selective distributions](bundles.md). Follow the [adoption guide](adoption.md) for the suite layout and contract boundaries.
3. [Stage and operate a suite](operations.md). Use the [upgrade procedure](operations.md#upgrade-a-suite) for an existing installation.

## Design and verify a suite

- [Cross-cutting concerns](cross-cutting-concerns.md) explains when a utility needs its own change boundary.
- [Development qualification](development-qualification.md) separates diagnostic results from the evidence required to qualify a deployment.

## Review proposed duplicate prevention

> [!note] Proposal status
> The reviewed specifications describe the intended controls. The baseline lock identifies the components delivered today.

Read the [requirements](duplicate-code-prevention.md), [deployment proposal](code-reuse-deployment.md) and [acceptance criteria](code-reuse-acceptance.md) in order.

## Start an agent

Follow the [repository instructions](../AGENTS.md) and the [harness startup guide](../README.md#agent-startup). The [table of contents](toc.md#agent-entry-points) includes the individual entry points.
