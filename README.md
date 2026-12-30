---
title: vc.Framework
tags: [framework, software-delivery]
last_updated: 2026-12-29
---

# vc.Framework

[![Framework integration smoke test](https://github.com/visionarycoder/vc.Framework/actions/workflows/smoke.yml/badge.svg?branch=main)](https://github.com/visionarycoder/vc.Framework/actions/workflows/smoke.yml)

vc.Framework defines a tested combination of Governance, Agentic, Ifx, and Lingua for delivering an application suite. The Framework CLI project version is **0.9.1**. The [baseline lock](framework-lock.json) records the exact source commits for the baseline below. The table shows the versions declared at those pinned commits. Upstream development versions can advance independently of this baseline. The CLI packages the full managed combination and selected single-capability distributions; see [the distribution contract](docs/bundles.md).

| Repository | Baseline version | Responsibility |
| --- | --- | --- |
| [vc.Governance](https://github.com/visionarycoder/vc.Governance/tree/8722592d312dd57800b22d1d330e33aa46bd36ef) | 0.8.1 | Delivery policy, ontology and approval requirements, and the standalone Governance Validator tool |
| [vc.Agentic](https://github.com/visionarycoder/vc.Agentic/tree/0a7f2bab2ad65f67d3d42360030773776cba8256) | 0.4.0 | Agent procedures, the protected operator runtime, Scribe and delivery adapters, and qualification tooling |
| [vc.Ifx](https://github.com/visionarycoder/vc.Ifx/tree/dfd745826fdb50d0517a3e0303e6d6746451577e) | 0.6.0 | .NET runtime APIs, SQLite storage, Roslyn tooling, and ASP.NET Core and .NET MAUI exception handling |
| [vc.Lingua](https://github.com/visionarycoder/vc.Lingua/tree/da92fc6d61bc7704bce825f5b57d81700f065326) | 0.10.0 | Deterministic agent communication language: the Lingua v1 specification, grammar, Software and industry ontologies, and Human and Wire lexicons |

Framework 0.9.1 takes the Governance 0.8.1 maintenance fix for [GHSA-r5w3-c3gf-w53h](https://github.com/advisories/GHSA-r5w3-c3gf-w53h). The bundled validator uses YamlDotNet 18.1.2 and retains the existing 54-case qualification baseline.

1. [Build and verify the pinned sources](docs/distribution.md).
2. [Adopt the baseline](docs/adoption.md) and [initialize the suite and provision its host](docs/operations.md).
3. [Exercise and qualify the development harness](docs/development-qualification.md) before dispatch. Discovery can begin at readiness. Design and implementation depend on a current, published ontology for the business domains in scope.

## Proposed duplicate prevention

The [shared requirements](docs/duplicate-code-prevention.md) describe how agents discover existing behavior before drafting and how the protected host checks each proposed change before writing it. The [deployment requirements](docs/code-reuse-deployment.md) cover managed distribution, vector storage, maintenance agents, baseline indexing and coordinated upgrades. The [acceptance criteria](docs/code-reuse-acceptance.md) define the evidence required for adoption across Codex, Hermes Agent, GitHub Copilot, Claude Code and OpenCode.

The published baseline above does not provide these controls. The proposed specifications leave the current locks, CLI and suite installations unchanged.

## Agent startup

Open the Framework repository or a pinned component checkout as the harness workspace. Startup guidance points to the repository's `AGENTS.md`, and component instructions apply at the revision in the lock.

| Harness | Framework entry point |
| --- | --- |
| Codex | [Startup hook](.codex/hooks.json) and [AGENTS.md](AGENTS.md) |
| Claude Code | [Startup hook](.claude/settings.json) and [CLAUDE.md](CLAUDE.md) |
| Gemini CLI | [Startup hook](.gemini/settings.json) and [GEMINI.md](GEMINI.md) |
| GitHub Copilot | [Startup hook](.github/hooks/entry.json) and [Copilot instructions](.github/copilot-instructions.md) |
| OpenCode | [AGENTS.md](AGENTS.md), loaded by OpenCode |

Startup commands require `python` on the path, or `python3` for Copilot on Unix. The Codex hook uses Git to find the checkout. If startup hooks are disabled, open [AGENTS.md](AGENTS.md).

## Stand-alone governance framework

vc.Framework is the root repository of the vc governance framework. It points to the four component repositories — vc.Governance (normative rules), vc.Agentic (agent procedures and runtime), vc.Ifx (implementation APIs), and vc.Lingua (agent communication language) — through the pinned baseline in [framework-lock.json](framework-lock.json). The framework is a stand-alone governance framework: it contains no implementation of any consuming project and no references to specific project instances. Together the libraries define the best practices — how to construct an application. Examples and templates use hypothetical names only. Consuming application suites own their implementation, work records, and deployment; the framework remains valid for any suite.

```mermaid
flowchart TD
    F["vc.Framework — root repository"] -->|pins baseline| G["vc.Governance — normative rules"]
    F -->|pins baseline| A["vc.Agentic — agent procedures and runtime"]
    F -->|pins baseline| I["vc.Ifx — implementation APIs"]
    F -->|pins baseline| L["vc.Lingua — agent communication language"]
    S["Consuming application suite"] -->|adopts and qualifies| F
```

Each suite adopts the pinned baseline, qualifies its own runtime, and verifies its application journeys in its own repository.
