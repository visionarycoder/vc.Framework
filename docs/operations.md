---
title: Suite commands and evidence
tags: [framework, adoption]
last_updated: 2027-01-02
---

# Suite commands and evidence

[Build from source](distribution.md). From a checkout, substitute `python tools/framework.py` for `vc framework`. Use the exact adopted revision. Source runtime commands require the clean locked Agentic checkout at `upstream/agentic`. Keep the source and build outputs under operator control.

## Stage an application repository

~~~powershell
vc framework doctor
vc framework init --suite . --name example-suite --json
vc framework validate --suite . --json
~~~

Use an authorized isolated workspace. The first interactive run can prompt for a name. With `--json` the default is the directory name. Retain output outside worker control with the authorized request ID, actor, release and launch decision. Initialization reports the before and after SHA-256 for each changed file. It preserves existing Markdown and fills missing paths on retry. Review existing documents for semantic conflicts before adoption. The private runtime exclusion is appended to existing ignore rules when absent. Empty directories can be regenerated after cloning.

The [configuration schema](../schemas/framework.json) describes the suite UUID, name and technology choices. Record the UUID in the launch inventory. The [lock manifest](../schemas/framework-lock.json) records the component revisions. The generated CI workflow pins the Framework commit. Run validation with the matching tool. Keep a consistent LF checkout for digested documents on all platforms. Validate checks structure, exact component selections, workflow, local-state exclusion and intake digests. It cannot confer readiness. The separate [Governance decisions](adoption.md) still apply.

The draft index at `docs/business/intake.json` records the exact bytes of pre-existing Markdown under `docs/business/requirements/`. A file classified as original input can itself be a proposal. Preserve the actual stakeholder statements and decisions. On any later addition, revision or removal, reconcile the PO decision and prior source through the Scribe, update the index path and SHA-256 entries in sorted path order, and retain prior revisions. Changed artifacts fail validation until reconciled.

## Adopt selected capabilities

Run this in an existing project to record what the project uses:

~~~text
vc framework init --suite . --select agentic.module --module developer
vc framework hydrate --suite . --checkouts <dedicated-directory>
vc framework validate --suite . --checkouts <dedicated-directory>
~~~

The command writes the project configuration and its lock. It preserves
existing instructions, workflows, hooks, sources, and evidence. The selected
lock records each repository revision and Ifx package version. Hydration
fetches only the selected repositories. Validation with the checkout directory
checks the exact revisions, clean trees, and selected source assets.

| Capability | Selects |
| --- | --- |
| agentic.module | The Agentic module catalog and the module IDs supplied with --module |
| governance.checks | The standalone Governance checks |
| ifx.archiving | ZIP, TAR, and GZip |
| ifx.archiving.sevenzip | The 7-Zip provider and its base archive dependency |
| ifx.runtime | The full Ifx runtime and both archive packages |
| ifx.roslyn | The Roslyn contracts, analyzers, generators, and code fixes. Select only one with ifx.roslyn.core, ifx.roslyn.analyzers, ifx.roslyn.generators, or ifx.roslyn.code-fixes. |
| lingua.export | The ontology IDs and Human or Wire profiles supplied with --ontology and --profile |
| managed | The full protected configuration. This is also the default. |

Repeat --select and its setting options to select multiple compatible
capabilities. The managed selection is exclusive. A selective project uses
its existing authority and delivery process. The protected commands require a
managed configuration.

Use drift --json to inspect available selected pins and the unselected
repositories. A newer available selection does not invalidate the installed
lock. Upgrade previews the old and new lock hashes. An authorized apply
requires the bound external decision and preserves the previous lock in
docs/plan/upgrades. Retry an interrupted initialization with the same
configuration.

## Operate the host

Use the [source build guide](distribution.md) for protected paths. Set `VC_RUNTIME_HOME` to a private directory outside the suite. Supply each caller's credential through `VC_RUNTIME_TOKEN` in a protected process. Keep credentials out of command arguments and Git. Use the authorized operator account and the canonical suite path. Each command accepts `--suite PATH`. Host actions with request data accept `--input FILE`.

| Command after `vc framework` | Behavior |
| --- | --- |
| `doctor` | Report Python, Git, .NET and PowerShell locations, distribution revision and existing adoption errors. PowerShell is needed for source builds. |
| `validate` | Check suite scaffold, baseline pins, intake and workflow. Reports design approval and readiness as unchecked. |
| `provision` | Generate the grant from authorized launch roles and initialize a stopped host. |
| `serve --role pm` | Schedule eligible work. Use separate auditor and supervisor processes. |
| `ceo` | Show progress, holds and decisions. Use `--json` for automation. |
| `host init` | Authenticate the CEO grant and create or reopen stopped host state. Follow the Scribe handoff in the runtime guide. |
| `qualify prepare` | Create a fresh report from the protected baseline. The TA defines exercises and independent observers supply the evidence. |
| `qualify check` | Check the complete frozen report and decisions. The PM separately supplies the approved scope, delivery and readiness records. |
| `host readiness` | Check the current development decision, grant and holds as CEO, PM or auditor. This does not start dispatch or approve an application. |
| `start`, `status`, `pause`, `resume`, `restart`, `stop` | Operate the durable host state. Restart fences old activations. Reconcile uncertain effects before retrying. |
| `host ACTION` | Forward the authenticated runtime request. Use independent scheduling for supervisor tick, auditor checks, service pulses and PM dispatch. |
| `smoke --checkouts PATH` | Build and exercise the pinned repositories. |
| `smoke --application PATH` | Run an explicitly selected trusted smoke executable with the suite as working directory in a disposable test environment. Use a clean account without production credentials. |
| `hydrate --checkouts PATH` | Materialize the release's exact upstream commits in a dedicated directory. Reuse clean matching checkouts. |
| `hydrate --suite-lock --suite PATH --checkouts PATH` | Fetch the exact upstream commits from the suite's adopted lock into a dedicated directory outside the suite. Preserve the suite and its lock. |
| `upgrade` | Preview a candidate baseline without changing the suite. |
| `uninstall` | Remove the Framework footprint from an initialized suite under an authorized decision and archive the removed bytes. Suite content and evidence are preserved. |

Exit 0 indicates command success. Invalid requests or failed checks return nonzero. Use `--json` for compact results. Invocation syntax errors go to standard error. Starting the host changes its lifecycle state. The operator runs each service independently and protects the direct alert route.

## Provision and run services

The commands below describe the current host. A future release with mandatory duplicate prevention must also [provision the index and maintenance assignments](code-reuse-deployment.md#provision-the-stopped-deployment) and [verify coverage before development](code-reuse-deployment.md#build-and-qualify-the-first-generation). Successful provisioning alone cannot authorize a managed source change.

Use `upstream/agentic/runtime/service.md` for the launch format. Keep the launch and credentials outside every checkout. The CEO invokes `vc framework provision` against the approved `launch.json`. Inspect the stopped host, reconcile the Scribe handoff and register the discovery work before qualification. Provisioning can be repeated with identical inputs. A changed grant requires a controlled handoff.

The CEO can issue `vc framework start` before development qualification. Check `vc framework host readiness` separately. Dispatch still requires current qualification and PM readiness. Start the three loops in separate protected processes, each with **its own** operator credential. Run the supervisor and auditor independently of the PM so they can detect a stalled dispatcher.

~~~powershell
vc framework serve --role supervisor
vc framework serve --role auditor
vc framework serve --role pm
~~~

Use `--once` for a single diagnostic cycle. The scheduler selects registered work authorized by the launch and current evidence. A change to the message or recipient requires a new binding.

| Required check | Eligible work |
| --- | --- |
| `ready` | Registered discovery and scheduling |
| `design` | Architecture and verification design after current Product Owner approval and Scribe publication of the required domain ontologies |
| `planned` | Contract development, executable tests, and application implementation for the approved scope |

Record each approved work assignment through the Scribe before dispatch. The runtime checks its exact journal revision, assigned actor, plan and prerequisites when queueing, claiming or retrying. Application Architects use their full registered component addresses. For manual work, the worker confirms the assignment digest, approved outcome and preservation criteria before the Scribe advances it to In Progress. The designated owner resolves material questions and the PM records the resolution before a fresh assignment and execution. Before construction, each affected Application Architect records a current Surface Area review for their component. The PM records increment start after those reviews. The architect responsible for the work discipline approves the exact plan, and the PM dispatches the approved assignment. The runtime checks input revisions and file scope again before each source effect. Service work requires the current producer work revisions, publication proofs and approved artifact digests for each contract input. For integration acceptance, completion and release promotion, follow the [protected artifact verification procedure](https://github.com/visionarycoder/vc.Agentic/blob/22b64f91c6688a71615e25fb0373d97c9a651be8/samples/delivery/README.md#release-artifact-verification). Superseded ontology evidence blocks affected work. For protected design journal transitions, supply the registered planning purpose and the current design receipt. Reconcile the affected assignments before retry. See the [protected runtime dispatch procedure](https://github.com/visionarycoder/vc.Agentic/blob/22b64f91c6688a71615e25fb0373d97c9a651be8/runtime/README.md#assign-work-at-the-correct-gate).

## Review progress and decisions

From the canonical suite directory run `vc framework ceo`. The CEO and PM can see the generation, queue counts, work in progress, blockers, holds and questions. The overview excludes worker prompts, results, leases and credentials. Treat question text as untrusted input. Use `vc framework ceo --json` for the full structured view.

A PM, auditor or supervisor submits an escalation with `vc framework ceo escalate --input question.json`. Supply a stable ID and question, for example `{"id":"platform-01","question":"Which desktop target should be evaluated first?"}`. As CEO, use `vc framework ceo decide --input answer.json` with `{"id":"platform-01","answer":"Evaluate Windows first."}`. Store both requests outside the checkout. An ID cannot be reused for a different question or answer. A decision records guidance and cannot remove an audit hold or grant readiness.

Use `vc framework ceo pause`, `resume`, `restart`, `stop` or `start` with the same CEO credentials. Restart invalidates previous activations. Inspect the overview, reconcile uncertain effects against the authoritative receipts, and preserve confirmed intake, decisions and effects. For a development reset, follow the [authorized reset procedure](https://github.com/visionarycoder/vc.Governance/blob/3fc4679d9a53392ebd49cbc0f3723aa8cca03486/docs/software-delivery-governance/workflows/framework-adoption.md#authorized-development-reset). The PM records the affected scope and recovery point, preserves approved intake and confirmed receipts, and holds affected work until its earliest invalidated prerequisite is re-established.

For a planned reboot, inspect the intake digest with `vc framework ceo requirements-status`. Submit it as `requirementsSha256` with a unique `id` to `vc framework ceo plan-reboot --input plan.json`. This pauses delivery. Include the returned `reference` as `rebootPlan` in the next CEO activation request. If the requirements changed, reconcile the intake with the Product Owner and include the new `requirementsSha256` in that request. The host checks the actual requirements files before activating and blocks queued work for reassessment after a requirements change.

## Qualify an installation

Run the [source exercises](development-qualification.md) first. A rehearsal can reveal blockers before a protected run. Keep its output separate from approved evidence.

Use `upstream/agentic/runtime/qualification.md` and the adopted onboarding table. Retain the verified build digests, Framework revision, component lock and installation configuration with the protected baseline. Requalify after an enforcement or baseline change.

1. Run `vc framework qualify preflight` against the registered, stopped deployment. Review the case count and missing evidence.
2. The CEO or TA runs `vc framework qualify prepare`. The Test Developer runs `python upstream/agentic/runtime/exercise.py --report report.json --output traces` with a copy of the draft in a separate isolated account. Supply a TA-approved driver for automation or follow the guided actions. The independent observer records actual effects against the candidate revision.
3. The observer follows the [trace review procedure](https://github.com/visionarycoder/vc.Agentic/blob/22b64f91c6688a71615e25fb0373d97c9a651be8/runtime/qualification.md#observer-handoff) and runs `vc framework qualify observe` for the batch or adds `--input PATH` for one review. External receipt workflows can use `vc framework qualify capture --input PATH` for each protected incoming receipt and its sibling evidence file. Keep failed observations for reconciliation.
4. The TA runs `vc framework qualify freeze` after all observations are available. Obtain distinct TA and auditor decisions against the same digest.
5. Run `vc framework qualify check`. The PM separately verifies scope, delivery records, active grants, and holds before recording readiness. Apply the published ontology prerequisite before design and validate the current evidence again before implementation. Use independent observations from the deployed configuration for live decisions.

## Detect baseline drift

Each suite pins the baseline component revisions in its `framework-lock.json`. When the framework baseline advances, a suite that has not been upgraded falls behind, and `validate` then fails with `Pin mismatch. Review upgrade first`. The `drift` command surfaces that state proactively, before anyone runs `validate`, by comparing the suite lock against the current framework baseline.

~~~powershell
vc framework drift --suite <suite-root>
vc framework drift --suite <suite-root> --json
~~~

The result reports `drifted`, the `behind` pins, and the `current` baseline pins. The command exits non-zero when the pins differ. It is read-only and deterministic: detection and reporting only, never an automatic upgrade. The [drift workflow](../.github/workflows/drift.yml) runs this check on a schedule against each registered suite, so a superseded baseline is visible without waiting for a validate run. The framework repository names no suites: the workflow reads the registered suites from the `DRIFT_SUITES` repository variable (a JSON array of repository, optional ref, and path objects), so registration lives in repository settings rather than tracked content.

```mermaid
flowchart LR
    A[Framework baseline advances] --> B{drift check}
    B -->|lock matches| C[drifted false, exit 0]
    B -->|lock behind| D[drifted true, exit 1]
    D --> E[Scheduled drift workflow surfaces the delta]
    E --> F[Review and apply the upgrade]
```

## Re-validate on a cadence

The scheduled drift check limits how long a superseded baseline persists undetected. The cadence below keeps re-validation a standing obligation instead of a reaction to a failed `validate`.

| Trigger | Action | Owner |
| --- | --- | --- |
| Weekly schedule, Monday 06:00 UTC | The [drift workflow](../.github/workflows/drift.yml) checks every registered suite | The repository administrator keeps the `DRIFT_SUITES` variable current |
| On adopting a new framework baseline | Preview with `drift`, then follow [Upgrade a suite](#upgrade-a-suite) | Operator |
| After an interrupted upgrade or a pin-mismatch CI failure | Run `drift`, reconcile against the recovery archive, then resume | Operator |
| After a baseline change alters the qualified release | Full requalification per [Qualify an installation](#qualify-an-installation) | TA and auditor |

Register each adopted suite in `DRIFT_SUITES`; an unregistered suite is not covered by the schedule. `validate` pairs its pin-mismatch error with the machine-readable `drift` result, so watchers and CI can branch on it without parsing prose. A drift finding fails `validate` until the [upgrade](#upgrade-a-suite) is applied or the CEO records a different direction; that procedure pauses dispatch and preserves the recovery point. Run `validate` on demand at any time — it is read-only and deterministic. The weekly check is the detection backstop, not a substitute for the qualification obligations above.

## Upgrade a suite

For a future deployment with duplicate prevention, apply the [additional upgrade and rollback checks](code-reuse-deployment.md#maintain-upgrade-and-retire). The suite lock comparison alone cannot detect changed model weights, vector profiles or deployment permissions.

Install the candidate side by side. Follow [adoption and recovery](adoption.md) and run `vc framework upgrade --json` with the candidate. The operator authenticates the external decision, checks compatibility, pauses dispatch, reconciles effects and retains the recovery point. Supply a protected JSON file containing the preview's exact `suiteId`, `from` and `to` fields plus `decision` such as `decision/upgrade@3`. The tool checks the binding. Authenticating the decision and verifying authority remain operator responsibilities.

~~~powershell
vc framework upgrade --apply --input <protected-path>\upgrade.json
vc framework validate
~~~

The previous lock bytes and decision reference are archived under `docs/plan/upgrades/`. The generated workflow changes first, then the lock is replaced atomically. If interrupted before replacement, rerun the same approved request. If the target lock is already present, validate and reconcile against the archive before continuing. Custom workflow changes require explicit reconciliation. Stop and rebind the protected host as required, repeat qualification and obtain new decisions before dispatch. Restore only an approved compatible checkpoint and matching source revisions.

## Uninstall a suite

`vc framework uninstall --suite PATH --input <protected-path>\decision.json` removes the Framework footprint from an initialized suite under an authorized decision, following the same binding pattern as the upgrade above. The decision file lives outside the suite and carries the suite UUID, the exact framework revision that will execute the command, and a decision reference:

~~~json
{"suiteId": "<suite UUID>", "framework": "<40-character revision>", "decision": "decision/uninstall@1"}
~~~

The tool checks the binding and the reference format. A missing, internal or mismatched decision refuses and changes nothing. The archived record carries the decision reference, mirroring the upgrade archive.

When `VC_RUNTIME_HOME` names a runtime with a `runtime.db`, uninstall additionally requires the deployment host to be confirmed stopped: no active state and no in-flight assignments. An unreadable state fails closed. `--force` overrides only this guard, never the decision requirement. The command then deletes the staged guidance drafts, the generated CI workflow, the gate-artifact hooks and the suite's `framework.json`, `framework-lock.json` and staging manifest, and reverts the private runtime exclusion rule it appended.

Suite-owned content — source, tests, requirements, the intake index, designs and architecture decisions — and all delivery evidence, decisions and prior archives are never removed: evidence outlives the scaffold. Before anything is removed, every removed or rewritten byte set is archived under `docs/plan/uninstall/<framework-revision>/` with a `record.json` manifest, so the operation is recoverable. Delete that archive directory to discard the recovery copies. An archive that already records different bytes or a different decision for the same revision is refused; reconcile it before continuing. Uninstall is the lifecycle counterpart to initialization: afterwards `validate` reports the suite uninitialized and a fresh `init` re-stages the scaffold. A suite that was never initialized is refused and nothing changes.

[Topic index](index.md) · [Table of contents](toc.md)
