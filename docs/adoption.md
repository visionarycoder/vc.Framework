# Adopt the framework in an application suite

Start with the [distribution](distribution.md) and [command guide](operations.md). Apply the [adoption and recovery contract](https://github.com/visionarycoder/vc.Governance/blob/d2505f23a04e16530eb38b8a6cb8e9309ec87384/docs/software-delivery-governance/workflows/framework-adoption.md). The framework stages drafts and supplies the local host. The suite operator controls deployment and evidence.

1. Record the [pinned framework revisions](../framework-lock.json) in the suite baseline. Apply the adopted [Governance initialization workflow](https://github.com/visionarycoder/vc.Governance/blob/d2505f23a04e16530eb38b8a6cb8e9309ec87384/docs/software-delivery-governance/workflows/project-delivery.md#initialize-the-suite) and [Agentic initialization procedure](https://github.com/visionarycoder/vc.Agentic/blob/ad5ee078905b620d1c393a2c1c4917482a474cff/.agents/skills/project-initialization/SKILL.md) from those checkouts.
2. Establish the suite's authorized runtime host and durable records using [provisioning and independent service roles](operations.md#provision-and-run-services). Record the suite ID, authority and ownership assignments, storage mapping, and independent qualification evidence. Use Ifx SQLite mechanisms through the protected host boundary.
3. Put an agent entry point in the suite's root `AGENTS.md`. Link to the adopted framework baseline, the design index, and the work-item system. Give each authoritative artifact a stable address, an owner, and a revision. Route Markdown updates through the Scribe.
4. Plan and prove one approved end-to-end use case. Register its requirements, approved design, contract versions, test environment, and expected effects. Run the [suite smoke test](smoke-testing.md) during development and retain the full verification and UAT evidence required by Governance.

## Suggested suite paths

| Path | Content |
| --- | --- |
| `AGENTS.md` | Agent entry point and links to the adopted baseline, design index, and work items |
| `docs/design/README.md` | Index of authoritative design areas, owners, and revision references |
| `docs/design/system/` | SA-owned System Design and integration pathways |
| `docs/design/components/` | AA-owned Detailed Designs with links to contract source and Surface Area records |
| `docs/design/verification/` | TA-owned verification design and evidence references |
| `docs/adr/` | Architectural decisions and technical decisions linked from affected designs |

Use the suite's approved layout if it already has one. Portable runtime records reference architectural artifacts by address, revision, and digest. Keep operational SQLite databases and private runtime context on the authorized host.

## Change the baseline

After a change merges in vc.Governance, vc.Ifx, or vc.Agentic, refresh [framework-lock.json](../framework-lock.json) to the latest merged `main` revisions of all three repositories. Record exact commit SHAs and update any links that identify the current baseline. Run the [framework smoke test](smoke-testing.md) against the complete candidate lock before merging the update.

Each consuming suite decides when to adopt the verified baseline. Follow its approved [upgrade procedure](operations.md#upgrade-a-suite) to update the suite lock and Framework workflow revision together, preserve the rollback record, and requalify the changed runtime baseline before dispatch.
