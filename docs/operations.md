---
title: Suite commands and evidence
tags: [framework, adoption]
---

# Suite commands and evidence

Install the [tested distribution](distribution.md). From a checkout, substitute `python tools/framework.py` for `vc framework`. Use the exact adopted revision. Source runtime commands require the clean locked Agentic checkout at `upstream/agentic`. Prefer the installed bundle on a protected operator host.

## Stage an application repository

~~~powershell
vc framework doctor
vc framework init --suite . --name Gamer --json
vc framework validate --suite . --json
~~~

Use an authorized isolated workspace. The first interactive run can prompt for a name. With `--json` the default is the directory name. Retain output outside worker control with the authorized request ID, actor, release and launch decision. Initialization reports the before and after SHA-256 for each changed file. It preserves existing Markdown and fills missing paths on retry. Review existing documents for semantic conflicts before adoption. The private runtime exclusion is appended to existing ignore rules when absent. Empty directories can be regenerated after cloning.

The [configuration schema](../schemas/framework.json) describes the suite UUID, name and technology choices. Record the UUID in the launch inventory. The [lock manifest](../schemas/framework-lock.json) records the component revisions. The generated CI workflow pins the Framework commit. Run validation with the matching tool. Keep a consistent LF checkout for digested documents on all platforms. Validate checks structure, exact component selections, workflow, local-state exclusion and intake digests. It cannot confer readiness. The separate [Governance decisions](adoption.md) still apply.

The draft index at `docs/business/intake.json` records the exact bytes of pre-existing Markdown under `docs/business/requirements/`. A file classified as original input can itself be a proposal. Preserve the actual stakeholder statements and decisions. On any later addition, revision or removal, reconcile the PO decision and prior source through the Scribe, update the index path and SHA-256 entries in sorted path order, and retain prior revisions. Changed artifacts fail validation until reconciled.

## Operate the host

Use the [installed host guide](distribution.md) for protected paths. Set `VC_RUNTIME_HOME` to a private directory outside the suite. Supply each caller's credential through `VC_RUNTIME_TOKEN` in a protected process. Keep credentials out of command arguments and Git. Use the authorized operator account and the canonical suite path. Each command accepts `--suite PATH`. Host actions with request data accept `--input FILE`.

| Command after `vc framework` | Behavior |
| --- | --- |
| `doctor` | Report Python, Git, .NET and PowerShell locations, distribution revision and existing adoption errors. PowerShell is needed for source builds. |
| `host init` | Authenticate the CEO grant and create or reopen stopped host state. Follow the Scribe handoff in the runtime guide. |
| `qualify prepare` | Create a fresh report from the protected baseline. The TA defines exercises and independent observers supply the evidence. |
| `qualify check` | Check the complete frozen report and decisions. The PM separately supplies the approved scope, delivery and readiness records. |
| `start`, `status`, `pause`, `resume`, `restart`, `stop` | Operate the durable host state. Restart fences old activations. Reconcile uncertain effects before retrying. |
| `host ACTION` | Forward the authenticated runtime request. Use independent scheduling for supervisor tick, auditor checks, service pulses and PM dispatch. |
| `smoke --checkouts PATH` | Build and exercise the pinned repositories. |
| `smoke --application PATH` | Run an explicitly selected trusted smoke executable with the suite as working directory in a disposable test environment. Use a clean account without production credentials. |
| `upgrade` | Preview a candidate baseline without changing the suite. |

Exit 0 indicates command success. Invalid requests or failed checks return nonzero. Use `--json` for compact results. Invocation syntax errors go to standard error. Schedule requests separately from agent sessions. Starting the host changes its lifecycle state. The operator is responsible for a running scheduler and independent alert route.

## Upgrade a suite

Install the candidate side by side. Follow [adoption and recovery](adoption.md) and run `vc framework upgrade --json` with the candidate. The operator authenticates the external decision, checks compatibility, pauses dispatch, reconciles effects and retains the recovery point. Supply a protected JSON file containing the preview's exact `suiteId`, `from` and `to` fields plus `decision` such as `decision/upgrade@3`. The tool checks the binding. Authenticating the decision and verifying authority remain operator responsibilities.

~~~powershell
vc framework upgrade --apply --input C:\Protected\upgrade.json
vc framework validate
~~~

The previous lock bytes and decision reference are archived under `docs/plan/upgrades/`. The generated workflow changes first, then the lock is replaced atomically. If interrupted before replacement, rerun the same approved request. If the target lock is already present, validate and reconcile against the archive before continuing. Custom workflow changes require explicit reconciliation. Stop and rebind the protected host as required, repeat qualification and obtain new decisions before dispatch. Restore only an approved compatible checkpoint and package.
