---
title: Framework agent instructions
tags: [framework, agent-instructions]
last_updated: 2027-01-02
---

# Framework agent instructions

## Start here

- Read the [framework overview](README.md) for component responsibilities and the [adoption guide](docs/adoption.md) for suite setup.
- Use [framework-lock.json](framework-lock.json) to find exact component revisions. Read each component's own agent instructions at its pinned revision.
- For a baseline refresh, follow [Change the baseline](docs/adoption.md#change-the-baseline) and run the [integration smoke test](docs/smoke-testing.md).
- For the proposed [duplicate prevention capability](docs/duplicate-code-prevention.md), distinguish [reviewed specifications](docs/code-reuse-deployment.md#compatibility-and-release-authority) from installed controls. A suite requiring these controls must hold affected implementation until it has current [deployment evidence](docs/code-reuse-acceptance.md).

## Repository scope

Start with [the framework overview](README.md) and [suite adoption](docs/adoption.md). This repository owns the cross-repository integration baseline and its verification. When updating Markdown, follow the [document authoring guidance](docs/adoption.md#author-documents) and the ecosystem [Simplified Technical English writing standard](https://github.com/visionarycoder/vc.Lingua/blob/429aa36f35ebbf327f3f95a0641eca9460d6640a/docs/writing-standard.md); ambiguous terms are locked in the [locked-term dictionary](https://github.com/visionarycoder/vc.Lingua/blob/429aa36f35ebbf327f3f95a0641eca9460d6640a/docs/locked-terms.md). Use [framework-lock.json](framework-lock.json) to identify the exact adopted revisions.

Use vc.Governance for normative rules, vc.Agentic for agent procedures, the operator runtime and adapters, vc.Ifx for implementation APIs, and vc.Lingua for agent communication language. Changes to each belong with its owning repository. Follow the [baseline update procedure](docs/adoption.md#change-the-baseline) after a shared repository change merges.

vc.Framework is the stand-alone governance framework root. It points to vc.Governance, vc.Agentic, vc.Ifx, and vc.Lingua through [framework-lock.json](framework-lock.json) and defines the best practices so a consuming application suite knows how to construct the application. It contains no implementation of any consuming project and no references to specific project instances; examples and templates use hypothetical names only. An implementing application suite owns its design, work records, runtime deployment, and qualification in its own repository, and framework validation runs independently of any application. Do not add project-instance references, machine-specific absolute paths, or domain-specific implementation content to this repository or to the component repositories.
