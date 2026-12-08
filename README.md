---
title: vc.Framework
tags: [framework, software-delivery]
---

# vc.Framework

[![Framework integration smoke test](https://github.com/visionarycoder/vc.Framework/actions/workflows/smoke.yml/badge.svg?branch=main)](https://github.com/visionarycoder/vc.Framework/actions/workflows/smoke.yml)

vc.Framework defines a tested combination of Governance, Agentic, and Ifx for delivering an application suite. The Framework CLI project version is **0.2.3**. The [compatibility manifest](framework-lock.json) records the exact source commits for the baseline below.

| Repository | Baseline version | Responsibility |
| --- | --- | --- |
| [vc.Governance](https://github.com/visionarycoder/vc.Governance/tree/4eb647091c7166ae51141cbfb602eb7deb0de40e) | 2.18.4 | Delivery policy, ontology and approval requirements, and the standalone Governance Validator tool |
| [vc.Agentic](https://github.com/visionarycoder/vc.Agentic/tree/dd9d8dbb7068fad30befca078d6d8b7b8219564e) | 1.10.3 | Agent procedures, the protected operator runtime, Scribe and delivery adapters, and qualification tooling |
| [vc.Ifx](https://github.com/visionarycoder/vc.Ifx/tree/d93da50fb63b1e5ffdb947583ebf1677d867eafa) | 5.0.6 | .NET runtime APIs, SQLite storage, Roslyn tooling, and ASP.NET Core and .NET MAUI exception handling |

1. [Build and verify the pinned sources](docs/distribution.md).
2. [Adopt the baseline](docs/adoption.md) and [initialize the suite and provision its host](docs/operations.md).
3. [Exercise and qualify the development harness](docs/development-qualification.md) before dispatch. Discovery can begin at readiness. Design and implementation depend on a current, published ontology for the business domains in scope.

[vc.App.Gamer](https://github.com/visionarycoder/vc.App.Gamer) is the reference application suite. It adopts and qualifies its own runtime baseline and verifies its application journeys.
