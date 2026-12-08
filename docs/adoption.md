---
title: Adopt vc.Framework in an application suite
tags: [framework, adoption]
---

# Adopt the framework in an application suite

Start with the [distribution](distribution.md) and [command guide](operations.md). Apply the [adoption and recovery contract](https://github.com/visionarycoder/vc.Governance/blob/853c77c898e0268768717812838047bea3e9d7a3/docs/software-delivery-governance/workflows/framework-adoption.md). The framework stages drafts and supplies the local host. The suite operator controls deployment and evidence.

1. Record the [pinned framework revisions](../framework-lock.json) in the suite baseline. Apply the adopted [Governance initialization workflow](https://github.com/visionarycoder/vc.Governance/blob/853c77c898e0268768717812838047bea3e9d7a3/docs/software-delivery-governance/workflows/project-delivery.md#initialize-the-suite) and [Agentic initialization procedure](https://github.com/visionarycoder/vc.Agentic/blob/e5e4aa9d526b2df274860a2903fa58672c233bfa/.agents/skills/project-initialization/SKILL.md) from those checkouts.
2. Establish the suite's authorized runtime host and durable records using [provisioning and independent service roles](operations.md#provision-and-run-services). Record the suite ID, authority and ownership assignments, storage mapping, and independent qualification evidence. Use Ifx SQLite mechanisms through the protected host boundary.
3. Put an agent entry point in the suite's root `AGENTS.md`. Link to the adopted framework baseline, the design index, and the work-item system. Give each authoritative artifact a stable address, an owner, and a revision. Route Markdown updates through the Scribe.
4. After readiness, dispatch requirements discovery and ontology work. The Product Owner approves a [standalone ontology](https://github.com/visionarycoder/vc.Governance/blob/853c77c898e0268768717812838047bea3e9d7a3/docs/the-method/ontology.md) and the Scribe publishes it. Before design dispatch, verify the current publication for every business domain in the approved scope. Cite the approved entry addresses, revisions, and digests in System Design and Detailed Design.
5. Before System Design approval, record the owning component for each business responsibility and public contract. Keep suite-local Ifx limited to reusable technical capabilities. A consumer uses a provider's published contract through an approved interaction. Apply the adopted [decomposition](https://github.com/visionarycoder/vc.Governance/blob/853c77c898e0268768717812838047bea3e9d7a3/docs/the-method/system-design/decomposition.md) and [contract ownership rules](https://github.com/visionarycoder/vc.Governance/blob/853c77c898e0268768717812838047bea3e9d7a3/docs/implementation-standards/architecture/contracts-and-public-surface.md). Route any conflicting assumptions in requirements or ontology to the accountable owners for resolution before approving affected design.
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

Use the suite's approved layout if it already has one. Portable runtime records reference architectural artifacts by address, revision, and digest. Keep operational SQLite databases and private runtime context on the authorized host.

## Resolve the two Ifx layers

The suite baseline pins the source revision of the upstream `vc.Ifx` library. Record its approved artifact version, source revision, and digest under the adopted [package and dependency standard](https://github.com/visionarycoder/vc.Governance/blob/853c77c898e0268768717812838047bea3e9d7a3/docs/implementation-standards/verification-and-delivery/package-and-dependency-management.md) and EA technology decision. The suite-local Ifx Application Architect owns the suite's domain-neutral technical capabilities. Record which capabilities the suite adds and where consumers obtain the approved artifact for each capability. Apply the [IFX reuse workflow](https://github.com/visionarycoder/vc.Governance/blob/853c77c898e0268768717812838047bea3e9d7a3/docs/software-delivery-governance/workflows/ifx-reuse-escalation.md) when a capability moves across component boundaries.

## Change the baseline

After a change merges in vc.Governance, vc.Ifx, or vc.Agentic, refresh [framework-lock.json](../framework-lock.json) to the latest merged `main` revisions of all three repositories. Record exact commit SHAs, refresh the baseline versions in the [README](../README.md), and update any links that identify the current baseline. Run the [framework smoke test](smoke-testing.md) against the complete candidate lock before merging the update.

Each consuming suite decides when to adopt the verified baseline. Follow its approved [upgrade procedure](operations.md#upgrade-a-suite) to update the suite lock and Framework workflow revision together, preserve the rollback record, and requalify the changed runtime baseline before dispatch.

During an upgrade, check existing suite-local Ifx and shared contract projects against the adopted boundaries. Record affected owners, consumers, and contract versions for any ownership or placement conflict. Route the change through the adopted design approval and contract publication procedures before resuming affected implementation.
