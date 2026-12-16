---
title: vc.Framework
tags: [framework, software-delivery]
last_updated: 2026-12-15
---

# vc.Framework

[![Framework integration smoke test](https://github.com/visionarycoder/vc.Framework/actions/workflows/smoke.yml/badge.svg?branch=main)](https://github.com/visionarycoder/vc.Framework/actions/workflows/smoke.yml)

vc.Framework defines a tested combination of Governance, Agentic, Ifx, and Lingua for delivering an application suite. The Framework CLI project version is **0.8.0**. The [compatibility manifest](framework-lock.json) records the exact source commits for the baseline below. The table shows the versions declared at those pinned commits. Upstream development versions can advance independently of this baseline.

| Repository | Baseline version | Responsibility |
| --- | --- | --- |
| [vc.Governance](https://github.com/visionarycoder/vc.Governance/tree/024bd6c2f710461f9ba65e034b7ef446d1148c1d) | 0.8.0 | Delivery policy, ontology and approval requirements, and the standalone Governance Validator tool |
| [vc.Agentic](https://github.com/visionarycoder/vc.Agentic/tree/a7b86d8d5bf29918f37375e4e96601db6396196f) | 0.4.0 | Agent procedures, the protected operator runtime, Scribe and delivery adapters, and qualification tooling |
| [vc.Ifx](https://github.com/visionarycoder/vc.Ifx/tree/42d1edbc804731d0b8e5c7636a3e7181f3072fed) | 0.6.0 | .NET runtime APIs, SQLite storage, Roslyn tooling, and ASP.NET Core and .NET MAUI exception handling |
| [vc.Lingua](https://github.com/visionarycoder/vc.Lingua/tree/51caa0acbfa542409e54b0a93730c2655e96437b) | 0.10.0 | Deterministic agent communication language: the Lingua v1 specification, grammar, Software and industry ontologies, and Human and Wire lexicons |

1. [Build and verify the pinned sources](docs/distribution.md).
2. [Adopt the baseline](docs/adoption.md) and [initialize the suite and provision its host](docs/operations.md).
3. [Exercise and qualify the development harness](docs/development-qualification.md) before dispatch. Discovery can begin at readiness. Design and implementation depend on a current, published ontology for the business domains in scope.

## Agent startup

Open the Framework repository or a pinned component checkout as the harness workspace. Startup guidance points to the repository's `AGENTS.md`, and component instructions apply at the revision in the lock.

| Harness | Framework entry point |
| --- | --- |
| Codex | [Startup hook](.codex/hooks.json) and [AGENTS.md](AGENTS.md) |
| Claude Code | [Startup hook](.claude/settings.json) and [CLAUDE.md](CLAUDE.md) |
| Gemini CLI | [Startup hook](.gemini/settings.json) and [GEMINI.md](GEMINI.md) |
| GitHub Copilot | [Startup hook](.github/hooks/entry.json) and [Copilot instructions](.github/copilot-instructions.md) |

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