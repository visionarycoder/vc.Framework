---
title: vc.Framework
tags: [framework, software-delivery]
last_updated: 2026-12-14
---

# vc.Framework

[![Framework integration smoke test](https://github.com/visionarycoder/vc.Framework/actions/workflows/smoke.yml/badge.svg?branch=main)](https://github.com/visionarycoder/vc.Framework/actions/workflows/smoke.yml)

vc.Framework defines a tested combination of Governance, Agentic, Ifx, and Lingua for delivering an application suite. The Framework CLI project version is **0.8.0**. The [compatibility manifest](framework-lock.json) records the exact source commits for the baseline below. The table shows the versions declared at those pinned commits. Upstream development versions can advance independently of this baseline.

| Repository | Baseline version | Responsibility |
| --- | --- | --- |
| [vc.Governance](https://github.com/visionarycoder/vc.Governance/tree/a28c9b73ea5f9a34e0fa61096576527e8b214202) | 0.4.0 | Delivery policy, ontology and approval requirements, and the standalone Governance Validator tool |
| [vc.Agentic](https://github.com/visionarycoder/vc.Agentic/tree/164508a4a6a0c3243750af0e2ac8752c33c1c44b) | 0.2.0 | Agent procedures, the protected operator runtime, Scribe and delivery adapters, and qualification tooling |
| [vc.Ifx](https://github.com/visionarycoder/vc.Ifx/tree/df1f7d0f8f51e5c095795e94b1ab5e6876667193) | 0.6.0 | .NET runtime APIs, SQLite storage, Roslyn tooling, and ASP.NET Core and .NET MAUI exception handling |
| [vc.Lingua](https://github.com/visionarycoder/vc.Lingua/tree/94c9d367912f5ad0f85266fe2998943f938367ec) | 0.1.0 | Deterministic agent communication language: the Lingua v1 specification, grammar, software ontology, and Human and Wire lexicons |

1. [Build and verify the pinned sources](docs/distribution.md).
2. [Adopt the baseline](docs/adoption.md) and [initialize the suite and provision its host](docs/operations.md).
3. [Exercise and qualify the development harness](docs/development-qualification.md) before dispatch. Discovery can begin at readiness. Design and implementation depend on a current, published ontology for the business domains in scope.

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