---
title: vc.Framework
tags: [framework, software-delivery]
last_updated: 2026-12-11
---

# vc.Framework

[![Framework integration smoke test](https://github.com/visionarycoder/vc.Framework/actions/workflows/smoke.yml/badge.svg?branch=main)](https://github.com/visionarycoder/vc.Framework/actions/workflows/smoke.yml)

vc.Framework defines a tested combination of Governance, Agentic, and Ifx for delivering an application suite. The Framework CLI project version is **0.5.1**. The [compatibility manifest](framework-lock.json) records the exact source commits for the baseline below. The table shows the versions declared at those pinned commits. Upstream development versions can advance independently of this baseline.

| Repository | Baseline version | Responsibility |
| --- | --- | --- |
| [vc.Governance](https://github.com/visionarycoder/vc.Governance/tree/9b17787b9c03bac6471691f831d6932005a01863) | 0.2.18 | Delivery policy, ontology and approval requirements, and the standalone Governance Validator tool |
| [vc.Agentic](https://github.com/visionarycoder/vc.Agentic/tree/1b63e2a8297404f55be35390daf8d613ef344a72) | 0.1.10 | Agent procedures, the protected operator runtime, Scribe and delivery adapters, and qualification tooling |
| [vc.Ifx](https://github.com/visionarycoder/vc.Ifx/tree/3bd2b502c48e9bab7114d5b6491984e7349da542) | 0.5.1 | .NET runtime APIs, SQLite storage, Roslyn tooling, and ASP.NET Core and .NET MAUI exception handling |

1. [Build and verify the pinned sources](docs/distribution.md).
2. [Adopt the baseline](docs/adoption.md) and [initialize the suite and provision its host](docs/operations.md).
3. [Exercise and qualify the development harness](docs/development-qualification.md) before dispatch. Discovery can begin at readiness. Design and implementation depend on a current, published ontology for the business domains in scope.

[vc.App.Gamer](https://github.com/visionarycoder/vc.App.Gamer) is the reference application suite. It adopts and qualifies its own runtime baseline and verifies its application journeys.
