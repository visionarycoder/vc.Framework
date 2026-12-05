# Agent instructions

Start with [the framework overview](README.md) and [suite adoption](docs/adoption.md). This repository owns the cross-repository integration baseline and its verification. Use [framework-lock.json](framework-lock.json) to identify the exact adopted revisions.

Use vc.Governance for normative rules, vc.Agentic for agent procedures, the operator runtime and adapters, and vc.Ifx for implementation APIs. Changes to each belong with its owning repository. Verify a proposed combination with the [framework smoke command](docs/smoke-testing.md) before declaring it compatible.

vc.App.Gamer is the implementing application suite. Its design, work records, runtime deployment and qualification belong in its repository. Framework validation runs independently of that application.
