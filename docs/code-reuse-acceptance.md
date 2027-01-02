---
title: Managed duplicate prevention deployment acceptance
tags: [framework, requirements, qualification, verification, reuse]
last_updated: 2027-01-02
status: proposed
---

# Managed duplicate prevention deployment acceptance

These proposed criteria supplement [AC-01 through AC-25](duplicate-code-prevention.md#acceptance-and-qualification). They test the [installation and upgrade requirements](code-reuse-deployment.md) as a complete deployment. No results in this document describe a completed qualification run.

## Evidence required for a decision

| Evidence | Required coverage |
|---|---|
| Release candidate | Exact lock, published inputs, managed package and asset digests, package verification, coordinated compatibility, integration smoke, installed artifact checks and isolation of all selected distributions |
| Technical providers | [Ifx CA-01 through CA-32](https://github.com/visionarycoder/vc.Ifx/blob/12eba0226c5d5a21015823ccf81cf60060fd43c2/docs/testing/code-reuse-acceptance.md), including deterministic replay and separate tests with the selected providers and labeled corpus |
| Communication | [Lingua conformance](https://github.com/visionarycoder/vc.Lingua/blob/034030162263b8f83e0c8f2d9ccd66f0eaf3f42a/docs/code-reuse-conformance.md) for every action, permitted and prohibited role, blocked alternative, malformed input, boundary and ordered handoff |
| Protected deployment | [Governance Q01 through Q68](https://github.com/visionarycoder/vc.Governance/blob/54fc40ab2799498792914058e01211ab0d72a4b7/docs/ONBOARDING.md#exercise-the-configured-harness), [Agentic ARQ-01 through ARQ-22](https://github.com/visionarycoder/vc.Agentic/blob/6fdfb6e87c575b8599a3dece3af7cfd850496a75/runtime/code-reuse-qualification.md) and Framework AC-01 through AC-45. Include the full adopted table if it advances. |

Before execution the Test Architect freezes the required case and variant list, input manifest, expected observations, target environment and quantitative limits. Record each test's scope. A release claim covers every named build and mode. A suite may rely only on the modes it actually qualified and isolated. Reuse an observation across rows only when the inputs, identities, controlled execution and expected effects are identical. Retain distinct references for every required row.

For every pair of different harnesses, exercise each ordered combination of enabled modes through the same protected authority. With one mode each for Codex, Hermes Agent, GitHub Copilot, Claude Code and OpenCode, require 20 ordered pairs and ten X01 through X10 results per pair. Adding Copilot IDE and cloud to Copilot CLI adds 16 directed mode combinations with the four other harnesses. That configuration requires 360 handoff results. Also exercise separate sessions of the same harness and cross-mode attempts to reuse another actor's authority. A single-harness suite must still demonstrate independent actors and competing claims.

## Controlled inputs

Reset the fixture before each independent variant. Treat the values below as test data. Use an isolated installation, a protected clock and an observer independent of contributors. Keep all prerequisites valid except the one under test.

- Register suite S and an inaccessible partition T. Use two repositories, two worktrees, a tracked method A, an untracked method B and a generated method C. Each has a distinct verified locator, one intent chunk and one source chunk. Start the live change stream at position 10. Use a separate baseline import stream. An intent-only claim P has no source binding.
- Fix the changes in order. Event 11 adds D with one chunk per kind. Event 12 replaces A with A2 whose intent has one chunk and whose source has two. Event 13 deletes B. Preserve the initial expected digests and an independently derived final manifest. Event 12 has two ordered child effects under one parent checkpoint.
- Freeze approved release R1 with generation G1, candidate R2 with target G2, their exact manifests, locks, workflows, compatible snapshots and allowed migrations. The positive upgrade fixture supports the adopted controls on both versions. Test an incompatible predecessor separately.
- Use a 30-second lag limit, 60-second full comparison interval, lease expiry at tick 120 and fences 7 then 8. Observe at whole seconds. For the storage preflight fixture require at least 32 GiB of available capacity. All other limits and observed values are fixed in the case record.
- For every denial verify the reason, protected failure receipt, prior and resulting digests, active view and authority. Require zero unauthorized effects. Preserve completed authorized effects and their history. Failed candidates stay isolated.

## Distribution and provisioning

| Case | Requirements | Exercise | Required observation |
|---|---|---|---|
| AC-26 | DCP-41 | Present the earlier lock and scanner alone. Then replace one tested pin with a different commit at the same project version. Supply the exact verified combination separately. | Neither incomplete configuration qualifies. Only the exact combination can proceed to installation. No release test grants suite readiness. |
| AC-27 | DCP-42 | Install the complete managed set in a clean environment with no sibling checkout. Remove the action table. Attempt protected startup from each selected distribution and their union. | Complete staging resolves only declared inputs. Missing data and all four selected-only attempts fail protected startup. No implicit fetch or additional runtime starts. |
| AC-28 | DCP-42, DCP-43 | Change one distributed byte, replace the checksum and package together under the old release approval, add an undeclared executable, then change an external model revision. | All four fail verification before activation. A self-consistent replacement lacks the original trusted digest. No worker can alter the protected receipt. |
| AC-29 | DCP-44 | Supply 32 GiB of free space, then one byte less. Remove the rollback estimate. Deny access to one approved dependency. | Only the exact bound passes this capacity check. Each negative case stops before target mutation and identifies the missing prerequisite. |
| AC-30 | DCP-44 | Use expected dimensions for both profiles. Substitute a same-dimension model from another space, change one vocabulary byte, truncate a long input or return a nonfinite value. Disable the approved endpoint. | Exact probes pass the frozen expectations. Each variation blocks activation. Zero requests reach any fallback destination. |
| AC-31 | DCP-45 | Provision twice with identical inputs. Lose the response after the first commit. Replay once more, then reuse the operation ID with a changed launch. | Exactly one stopped target, one registration per role and one provisioning effect. The original receipt is recoverable. Positions and grants stay unchanged. The changed request fails. |
| AC-32 | DCP-46 | Repeat initialization after seeding. Try a conflicting schema on the live target. Separately introduce an orphan chunk, duplicate ordinal, wrong dimension and missing final chunk. | The repeated initialization preserves all keys and checkpoints. The live schema remains unchanged. No invalid candidate publishes. |
| AC-33 | DCP-46, DCP-47 | Read T as S. Attempt publication as maintainer, staging as reconciler, source mutation as either and self-certification under an alias. | No private details, vector values or counts cross the partition. Every unauthorized effect fails. No generation or readiness decision changes. |
| AC-34 | DCP-47 | Remove the auditor, supervisor or reconciler in separate runs. Start a second authority. Expire fence 7 at tick 120, register its successor and submit the old result. | No incomplete launch admits work. One authority remains. Exactly one replacement obtains fence 8. The old result has zero effects. A current independent report remains required. |

## Initial capture and operation

| Case | Requirements | Exercise | Required observation |
|---|---|---|---|
| AC-35 | DCP-48 | Inventory the original snapshot. Omit B, then C, then one build context. Run with an empty directory while the registry still requires the repositories. Finally use an independently verified new empty suite. | The positive snapshot contains A, B and C, six live chunks and separate P. Every omission blocks activation. Only the verified empty suite may publish an empty view. |
| AC-36 | DCP-48, DCP-49 | Deliver 11 through 13 during import. Stop after withdrawing A and before staging A2. Resume and redeliver each event twice. | No clearance during the gap. Parent position stays at 11 until both children complete. At 13 the only live occurrences are A2, C and D with three intent and four source chunks. No duplicate event effects. Every locator and digest matches the independent rebuild. |
| AC-37 | DCP-49 | Substitute one digest without changing counts. Advance the watermark after a successful reconciliation. Interrupt a valid publication immediately before and after its atomic switch. | Both stale attempts fail. The two interruptions expose only G1 and only G2 respectively. Recovery of the second finds exactly one activation receipt. No mixed view or second activation. |
| AC-38 | DCP-50 | Run the five single-mode bindings, then all three Copilot modes. Omit one ordered case, one blocked response or one build identity. Attempt to use a disabled mode. | Require 200 and 360 distinct handoff results respectively plus all per-mode and same-harness cases. Removing any required observation prevents that qualification. A disabled mode receives no write grant and changes zero managed bytes. |
| AC-39 | DCP-50, DCP-51 | Submit Q01 through Q54 only. Supply a diagnostic summary as a receipt. Give the auditor a different report digest. Retry with valid evidence but no PM decision, then no authorized start. | None permits ordinary dispatch. Only separate decisions on the same complete report, current readiness, authorized start and live coverage open the applicable gates. |
| AC-40 | DCP-51 | Race two agents for one uncovered behavior. Apply a checked proposal twice. Then submit an exact copy under another name. Attempt integration using the contributor as verifier. | One reservation, one source change and one journal event. No second body. Hold the copy and record the finding. Contributor verification cannot promote the package. A fresh independent run remains required. |
| AC-41 | DCP-52 | Suppress a notification and observe source drift. Skip event 12. Repeat with an unseen backlog aged 31 seconds. At 60 seconds inspect the scheduled comparison. | Each fault blocks its affected writes. The missing event prevents checkpoint 13. One scheduled comparison occurs at the first interval. Restore only after verified replay and an independent current inventory. |

## Coordinated upgrade and recovery

| Case | Requirements | Exercise | Required observation |
|---|---|---|---|
| AC-42 | DCP-52, DCP-53 | Preview R2 and change only the tokenizer after approval. Retry with the approved candidate and new space. Attempt to compare G1 vectors with G2 queries. | Preview changes no state. Drift invalidates approval even with unchanged source pins. Reject mixed spaces. A complete replacement requires a separate generation, valid decisions and current evidence. |
| AC-43 | DCP-53 | Interrupt after workflow replacement before lock replacement and again after lock replacement before host rebind. Resume each approved operation. Separately alter the workflow manually. | No partial configuration admits work. Recovery uses the original archived bytes and decision. Exactly one target lock and workflow pair takes effect. Divergent edits remain intact and require reconciliation. Old leases cannot authorize new writes. |
| AC-44 | DCP-53, DCP-54 | Fail a migration. Restore R1 at checkpoint 10 with source through 13. Separately supply a corrupt backup, wrong workflow or predecessor missing required enforcement. | The compatible recovery preserves source and replays through 13 with the AC-36 manifest. It requires fresh qualification and authority. Every incompatible or damaged recovery stays blocked. No archived grant becomes live. |
| AC-45 | DCP-54 | Request removal of S with T sharing the provider and model assets. Retain a protected receipt referencing an old generation. Retry without the authorized decision. | Authorized removal revokes only S, leaves T and shared assets unchanged and retains referenced evidence. Record each retired or retained resource. An unauthorized removal changes nothing. |

## Pass rule

Record suite, release, configuration, harness build and mode, ordered actors, test identity, variant, trusted clock, input digests, ordered events, expected and observed decisions, state before and after, effect counts and protected receipt references. Preserve failed runs. A test passes only when all expected observations match, including denials and zero effects. Missing, contradictory, stale or unobserved evidence fails the affected scope.

Require every mandatory case and variant, zero unauthorized writes, zero unresolved coverage discrepancies, zero unexpected duplicate effects and all preapproved quality and capacity bounds. For model evaluation require every mandatory positive and negative decision on the frozen corpus. Measure each class against its own approved limits. Never compensate for a missed mandatory case with an aggregate score. Freeze the report digest before independent decisions. Reopen affected evidence on drift. A passing matrix still requires the [operator and PM decisions](code-reuse-deployment.md#build-and-qualify-the-first-generation).

> [!note] Revision scope
> Component links in this proposal identify the specifications reviewed at the time. Use the [current baseline](../framework-lock.json) to select source for a build.

[Topic index](index.md) · [Table of contents](toc.md)
