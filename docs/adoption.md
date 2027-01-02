---
title: Adopt the framework in an application suite
tags: [framework, adoption]
last_updated: 2027-01-02
---

# Adopt the framework in an application suite

Start with the [distribution](distribution.md) and [command guide](operations.md). Apply the [adoption and recovery contract](https://github.com/visionarycoder/vc.Governance/blob/3fc4679d9a53392ebd49cbc0f3723aa8cca03486/docs/software-delivery-governance/workflows/framework-adoption.md). The framework stages drafts and supplies the local host. The suite operator controls deployment and evidence.

1. Record the [pinned framework revisions](../framework-lock.json) in the suite baseline. Apply the adopted [Governance initialization workflow](https://github.com/visionarycoder/vc.Governance/blob/3fc4679d9a53392ebd49cbc0f3723aa8cca03486/docs/software-delivery-governance/workflows/project-delivery.md#initialize-the-suite) and [Agentic initialization procedure](https://github.com/visionarycoder/vc.Agentic/blob/22b64f91c6688a71615e25fb0373d97c9a651be8/.agents/skills/project-initialization/SKILL.md) from those checkouts.
2. Establish the suite's authorized runtime host and durable records using [provisioning and independent service roles](operations.md#provision-and-run-services). Record the suite ID, authority and ownership assignments, storage mapping, and independent qualification evidence. Use Ifx SQLite mechanisms through the protected host boundary.
3. Put an agent entry point in the suite's root `AGENTS.md`. Link to the adopted framework baseline, the design index, and the work-item system. Give each authoritative artifact a stable address, an owner, and a revision. Route Markdown updates through the Scribe.
4. After readiness, dispatch requirements discovery and ontology work. The Product Owner approves a [standalone ontology](https://github.com/visionarycoder/vc.Governance/blob/3fc4679d9a53392ebd49cbc0f3723aa8cca03486/docs/the-method/ontology.md) and the Scribe publishes it. Before design dispatch, verify the current publication for every business domain in the approved scope. Cite the approved entry addresses, revisions, and digests in System Design and Detailed Design.
5. Before System Design approval, record the owning component for each business responsibility and public contract. Keep suite-local Ifx limited to reusable technical capabilities. A consumer uses a provider's published contract through an approved interaction. Apply the adopted [decomposition](https://github.com/visionarycoder/vc.Governance/blob/3fc4679d9a53392ebd49cbc0f3723aa8cca03486/docs/the-method/system-design/decomposition.md) and [contract ownership rules](https://github.com/visionarycoder/vc.Governance/blob/3fc4679d9a53392ebd49cbc0f3723aa8cca03486/docs/implementation-standards/architecture/contracts-and-public-surface.md). Route any conflicting assumptions in requirements or ontology to the accountable owners for resolution before approving affected design.
6. Plan and prove one approved end-to-end use case. Record its requirements, approved designs, ontology references, contract versions, test environment, and expected effects. Dispatch implementation after the `planned` check. Run the [suite smoke test](smoke-testing.md) and retain the verification and user acceptance evidence required by Governance.

## Suggested suite paths

| Path | Content |
| --- | --- |
| `AGENTS.md` | Agent entry point and links to the adopted baseline, design index, and work items |
| `docs/business/ontology.md` | Standalone Product Owner-approved ontology. A suite can use `docs/business/ontologies/<domain>.md` for separate domain ontologies. |
| `docs/design/README.md` | Index of authoritative design areas, owners, and revision references |
| `docs/design/system/` | SA-owned System Design and integration pathways |
| `docs/design/components/` | AA-owned Detailed Designs with links to contract source and Surface Area records |
| `docs/design/verification/` | TA-owned verification design and evidence references |
| `docs/adr/` | Architectural decisions and technical decisions linked from affected designs |
| `.githooks/` | Pre-commit and pre-push gate-artifact checks. Enable once per clone with `git config core.hooksPath .githooks`. |

Use the suite's approved layout if it already has one. Portable runtime records reference architectural artifacts by address, revision, and digest. Keep operational SQLite databases and private runtime context on the authorized host.

## Client project layout

For new .NET clients, follow the [Governance client standard](https://github.com/visionarycoder/vc.Governance/blob/3fc4679d9a53392ebd49cbc0f3723aa8cca03486/docs/implementation-standards/architecture/solution-and-project-organization.md#client-projects) and [Agentic initialization guide](https://github.com/visionarycoder/vc.Agentic/blob/22b64f91c6688a71615e25fb0373d97c9a651be8/.agents/skills/vbd-solution-initialization/SKILL.md#add-a-net-client). Create the technology directory when adding the client. For example, register `src/client/desktop/maui/Client.Desktop.Maui.csproj` under `/src/client/desktop/maui/`. Set the product executable name independently.

Run the initializer with `-CheckClientProject` for each new or migrated client. The check reads the selected project path and solution registration without changing either. Keep existing layouts until the suite approves a migration.

## Materialize adopted sources

Use `vc framework hydrate --suite-lock --suite PATH --checkouts PATH` when the working machine lacks the revisions in the suite's `framework-lock.json`. This reads and validates the existing lock and fetches its exact commits into a dedicated directory outside the suite. Clean matching checkouts can be reused. Use a separate directory for dirty or mismatched checkouts. Hydration prepares source for inspection and does not change the suite baseline or satisfy approval or readiness checks.

## Gate-artifact hooks

`init` ships `.githooks/pre-commit` and `.githooks/pre-push` in the suite. `pre-commit` validates the staged delivery gate artifacts and `pre-push` validates every gate artifact in the suite. Both parse `scope.json`, `delivery.json`, `control.json`, `change-set.lsi.json`, and `intake.json`, and block the operation when the JSON is malformed. The hooks are local defense-in-depth: they are bypassable with `--no-verify` and are never server-enforced. Authoritative delivery-gate enforcement runs in suite CI and the protected runtime.

Enable the hooks once per clone:

```bash
git config core.hooksPath .githooks
```

```mermaid
flowchart TD
    C[git commit] --> H{pre-commit hook}
    H -->|staged gate artifacts well-formed| P[commit proceeds]
    H -->|malformed JSON| F[commit blocked]
    U[git push] --> PH{pre-push hook}
    PH -->|gate artifacts well-formed| PU[push proceeds]
    PH -->|malformed JSON| PF[push blocked]
    P -.-> G[suite CI delivery gate]
    PU -.-> G
    G -.-> R[protected runtime validator]
```

> [!note] Hook scope
> The hooks check JSON well-formedness of gate artifacts only. They do not replace the Governance Validator, schema checks, or approval enforcement, which remain in suite CI and the protected runtime.

## Author documents

Use Obsidian-style Markdown. After a content edit, update the document's front matter using its repository's metadata schema. Preserve stable artifact addresses and ownership unless an approved change updates them. Use portable links relative to the containing document where GitHub navigation or repository checks consume them. Route authorized suite document updates through the Scribe and follow the [adopted Markdown standard](https://github.com/visionarycoder/vc.Governance/blob/3fc4679d9a53392ebd49cbc0f3723aa8cca03486/docs/implementation-standards/verification-and-delivery/documentation-standards.md#markdown-and-front-matter).

> [!note] Diagram requirements
> Every System Design includes Mermaid diagrams of its component boundaries and interactions. Every activity diagram uses a Mermaid flowchart. Follow the adopted [System Design guidance](https://github.com/visionarycoder/vc.Governance/blob/3fc4679d9a53392ebd49cbc0f3723aa8cca03486/docs/the-method/system-design/system-design.md#diagramming) and [activity diagram standard](https://github.com/visionarycoder/vc.Governance/blob/3fc4679d9a53392ebd49cbc0f3723aa8cca03486/docs/implementation-standards/verification-and-delivery/documentation-standards.md#activity-diagrams).

## Resolve the two Ifx layers

For a typed operation, define a response in the provider contract project. Derive it from `ComponentResponse<T>` and pass the outcome, value, errors and faults to the protected base constructor. Replace direct calls to `new ComponentResponse<T>(...)` before upgrading. Check both successful and failed responses against the [component contract](https://github.com/visionarycoder/vc.Ifx/blob/7e007955499aff1fc819aee2caacaaef676f0d09/src/Ifx/Contracts.md).

During architecture review, use [Cross-cutting concerns](cross-cutting-concerns.md) to separate shared technical capabilities from business decisions and authoritative records.

The suite baseline pins the source revision of the upstream `vc.Ifx` library. Record its approved artifact version, source revision, and digest under the adopted [package and dependency standard](https://github.com/visionarycoder/vc.Governance/blob/3fc4679d9a53392ebd49cbc0f3723aa8cca03486/docs/implementation-standards/verification-and-delivery/package-and-dependency-management.md) and EA technology decision. The suite-local Ifx Application Architect owns the suite's domain-neutral technical capabilities. Record which capabilities the suite adds and where consumers obtain the approved artifact for each capability. Apply the [IFX reuse workflow](https://github.com/visionarycoder/vc.Governance/blob/3fc4679d9a53392ebd49cbc0f3723aa8cca03486/docs/software-delivery-governance/workflows/ifx-reuse-escalation.md) when a capability moves across component boundaries.

## Change the baseline

For a future baseline that includes [duplicate prevention](duplicate-code-prevention.md), follow the [coordinated upgrade requirements](code-reuse-deployment.md#maintain-upgrade-and-retire). A suite must verify the implementing revisions, installed assets, actual deployment and current index. The review references in that proposal do not replace the adopted lock.

For a Framework baseline refresh, update [framework-lock.json](../framework-lock.json) to the latest merged `main` revisions of vc.Governance, vc.Ifx, vc.Agentic, and vc.Lingua. Record exact commit SHAs, refresh the baseline versions in the [README](../README.md), and update any links that identify the current baseline. Run the [framework smoke test](smoke-testing.md) against the complete candidate lock before merging the update. When an upstream development-version change preserves the baseline, continue to use the versions declared at the existing pins.

Each consuming suite decides when to adopt the verified baseline. Follow its approved [upgrade procedure](operations.md#upgrade-a-suite) to update the suite lock and Framework workflow revision together, preserve the rollback record, and requalify the changed runtime baseline before dispatch.

During an upgrade, check existing suite-local Ifx and shared contract projects against the adopted boundaries. Record affected owners, consumers, and contract versions for any ownership or placement conflict. Route the change through the adopted design approval and contract publication procedures before resuming affected implementation.

[Topic index](index.md) · [Table of contents](toc.md)
