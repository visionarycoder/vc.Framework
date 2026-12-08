---
title: vc.Framework
tags: [framework, software-delivery]
---

# vc.Framework

[![Framework integration smoke test](https://github.com/visionarycoder/vc.Framework/actions/workflows/smoke.yml/badge.svg?branch=main)](https://github.com/visionarycoder/vc.Framework/actions/workflows/smoke.yml)

vc.Framework defines a tested combination of Governance, Agentic, and Ifx for delivering an application suite. The Framework CLI project version is **0.3.0**. The [compatibility manifest](framework-lock.json) records the exact source commits for the baseline below.

| Repository | Baseline version | Responsibility |
| --- | --- | --- |
| [vc.Governance](https://github.com/visionarycoder/vc.Governance/tree/853c77c898e0268768717812838047bea3e9d7a3) | 2.18.7 | Delivery policy, ontology and approval requirements, and the standalone Governance Validator tool |
| [vc.Agentic](https://github.com/visionarycoder/vc.Agentic/tree/e5e4aa9d526b2df274860a2903fa58672c233bfa) | 1.10.5 | Agent procedures, the protected operator runtime, Scribe and delivery adapters, and qualification tooling |
| [vc.Ifx](https://github.com/visionarycoder/vc.Ifx/tree/fa688dfa2d7d1ceec69d734b9bf127b1eabfeabe) | 5.0.6 | .NET runtime APIs, SQLite storage, Roslyn tooling, and ASP.NET Core and .NET MAUI exception handling |

1. [Build and verify the pinned sources](docs/distribution.md).
2. [Adopt the baseline](docs/adoption.md) and [initialize the suite and provision its host](docs/operations.md).
3. [Exercise and qualify the development harness](docs/development-qualification.md) before dispatch. Discovery can begin at readiness. Design and implementation depend on a current, published ontology for the business domains in scope.

[vc.App.Gamer](https://github.com/visionarycoder/vc.App.Gamer) is the reference application suite. It adopts and qualifies its own runtime baseline and verifies its application journeys.
