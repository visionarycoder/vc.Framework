# vc.Framework

[![Framework integration smoke test](https://github.com/visionarycoder/vc.Framework/actions/workflows/smoke.yml/badge.svg?branch=main)](https://github.com/visionarycoder/vc.Framework/actions/workflows/smoke.yml)

vc.Framework integrates three independently maintained repositories into one approach to delivering an application suite. Start here to choose a tested combination, adopt the delivery method, and verify the integration.

| Repository | Responsibility |
| --- | --- |
| [vc.Governance](https://github.com/visionarycoder/vc.Governance) | Delivery rules, authority, architectural artifacts, and acceptance criteria |
| [vc.Ifx](https://github.com/visionarycoder/vc.Ifx) | Reusable .NET runtime mechanisms, storage, and compiler tooling |
| [vc.Agentic](https://github.com/visionarycoder/vc.Agentic) | Agent skills, local operator runtime, provider adapters and evidence tools |
| [vc.App.Gamer](https://github.com/visionarycoder/vc.App.Gamer) | Implementing application suite that will demonstrate the method, artifacts, and delivery evidence |

[Download the release](https://github.com/visionarycoder/vc.Framework/releases) and follow the [installation guide](docs/distribution.md). Version 0.2.0 supports authorized planning before implementation, independent service processes, a [CEO console](docs/operations.md#review-progress-and-decisions) and [qualification evidence collection](docs/operations.md#qualify-an-installation).

1. Read the [suite adoption guide](docs/adoption.md) and select the exact revisions in the [compatibility manifest](framework-lock.json).
2. Check the release workflow and package digest. When building from source, run the [framework smoke test](docs/smoke-testing.md).
3. [Install the checked package](docs/distribution.md), then use the [suite commands](docs/operations.md) to initialize and validate the repository. Adopt the same revisions in the suite. Keep suite design, operational records, and qualification evidence with the suite.

Each upstream repository releases independently. This repository pins and tests a combination of upstream commits. Advance the pins in a pull request and run the same integration check against the candidate combination. A passing framework fixture establishes interoperability for the scenarios it exercises. Each deployed suite qualifies its own runtime and validates its own application journeys.

Gamer is the designated implementing suite. Application design and implementation begin after the framework baseline is established.
