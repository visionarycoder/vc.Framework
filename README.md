---
title: vc.Framework
tags: [framework, software-delivery]
---

# vc.Framework

[![Framework integration smoke test](https://github.com/visionarycoder/vc.Framework/actions/workflows/smoke.yml/badge.svg?branch=main)](https://github.com/visionarycoder/vc.Framework/actions/workflows/smoke.yml)

vc.Framework defines a tested combination of Governance, Agentic, and Ifx for delivering an application suite. The Framework CLI project version is **0.2.3**. The [compatibility manifest](framework-lock.json) records the exact source commits for the baseline below.

| Repository | Baseline version | Responsibility |
| --- | --- | --- |
| [vc.Governance](https://github.com/visionarycoder/vc.Governance/tree/63d0d8d4574f15144e2d197c95bb67adf1202c7c) | 2.18.4 | Delivery policy, ontology and approval requirements, and the standalone Governance Validator tool |
| [vc.Agentic](https://github.com/visionarycoder/vc.Agentic/tree/a9ae44ed971a4f133235a95079de346b1e7e1a9b) | 1.10.3 | Agent procedures, the protected operator runtime, Scribe and delivery adapters, and qualification tooling |
| [vc.Ifx](https://github.com/visionarycoder/vc.Ifx/tree/115bce5faaf726868769639fb2fce254610ecd41) | 5.0.5 | .NET runtime APIs, SQLite storage, Roslyn tooling, and ASP.NET Core and .NET MAUI exception handling |

1. [Build and verify the pinned sources](docs/distribution.md).
2. [Adopt the baseline](docs/adoption.md) and [initialize the suite and provision its host](docs/operations.md).
3. [Exercise and qualify the development harness](docs/development-qualification.md) before dispatch. Discovery can begin at readiness. Design and implementation depend on a current, published ontology for the business domains in scope.

[vc.App.Gamer](https://github.com/visionarycoder/vc.App.Gamer) is the reference application suite. It adopts and qualifies its own runtime baseline and verifies its application journeys.
