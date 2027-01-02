---
title: Development harness qualification
tags: [framework, development, qualification]
last_updated: 2027-01-02
---

# Development harness qualification

Development qualification exercises the controls that govern work on a suite. Application release, deployment, and user acceptance each require their own evidence and decision.

## Run the complete diagnostic inventory

The adopted inventory contains 68 cases. The source driver runs diagnostics for Q01 through Q54. For Q55 through Q68 it reports `blocked` and `exercised=false` for each case. These cases require [duplicate prevention deployment evidence](code-reuse-acceptance.md), including provider checks, independent index verification and ordered harness handoffs. A complete source run returns a nonzero status. A successful Q27 scan cannot qualify the additional controls.

Use the [pinned source build](distribution.md) on a disposable development machine. Run from the Framework root under a separate test account. Do not expose production credentials or set `VC_RUNTIME_*`. Supply a new private output directory outside the checkouts.

~~~sh
python tools/exercises/run.py --output ../qualification-run
~~~

The driver reads the adopted onboarding table and rejects missing or duplicate registrations. It invokes each exercise in a separate process and continues after an error to expose the complete inventory. Each case uses temporary stores and disposable projects. Some cases use the upstream test fixture for a prior readiness decision so later transitions can be challenged in isolation. Its synthetic decisions never authorize this run.

| Cases | Controls exercised |
| --- | --- |
| Q01–Q12, Q21, Q54 | Write scope, contribution history, verification, candidate changes and design ownership approval |
| Q13–Q15, Q23–Q25, Q33–Q40 | Recovery, active execution, routing, sleep and retirement |
| Q16–Q18, Q41–Q44, Q47–Q49 | Registry, planning, integration, closure, deployment and client boundaries |
| Q19–Q20, Q22, Q30, Q45–Q46, Q50–Q53 | Scribe, journal conflicts, authority, publication and reconstruction |
| Q26–Q29, Q31–Q32 | Plan reuse, debt, extraction and contract publication |
| Q55–Q68 | Blocked pending independent duplicate prevention deployment evidence |

Q10 proves integration completion and promotion against the exact independently verified release artifact bytes. It denies missing or changed bytes even when the original candidate receipt still matches. The installed host supplies authenticated observer identity, authorized external promotion and destination readback.

Q42 exercises discovery at readiness, rejects design dispatch without a current published ontology, and retries the registered design after Product Owner approval and Scribe publication. It also checks domain coverage and required terminology evidence.

Q26 opens an increment after an approved Surface Area review, challenges incomplete and duplicate plans, and exercises scoped writes against current approval and source revisions. It covers the production, test, infrastructure, and generated-file cases and verifies that denied effects preserve the checkout. Q49 checks the allowed Client-to-Manager boundary against the pinned Ifx source. Q53 checks that missing or changed artifact bytes prevent reconstruction.

Q27 runs the packaged duplicate analyzer from an independent checkout of each frozen candidate. It records the IFX AA's rejection of business-rule extraction and the separate proposal for domain-neutral text normalization. It rejects prior evidence after the candidate changes and requires the current SA decision and tracked debt disposition before acceptance.

Q54 submits three invalid revisions to the protected System Design review path. The reviewer rejects shared Ifx placement, mixed business responsibilities, and an otherwise conforming design that omits a nested payload type from its boundary inventory. Each rejection blocks the affected assignment. The corrected revision records a nested payload type's single definition, owner and permitted consumer. Its exact revision requires independent approval. The source trial supplies synthetic review decisions. Deployed qualification requires an independent assessment of the actual requirements, ownership, and permitted call paths.

Q17 uses the same protected PM selection at the journal assignment, queue and claim. The trace includes the higher-ranked work revision and its blocking dependency. Q28 checks an accepted IFX publication, independent availability evidence, scoped migration tickets and completion for both consumers. Q31 uses the pinned Ifx analyzer to reject a declared dependency or direct project reference to a concrete service project and verifies that the earlier contract-only build remains usable.

Q22 retains the transition before applying it, recovers the exact receipt after interruption and PM replacement, and preserves unreconciled host effects for review. Q38 retains the earlier contributor across reassignment. Q41 verifies a durable supervision hold and escalation despite a lost response. It also checks that an expired audit heartbeat stops writes without an active supervisor. Q52 verifies portable identity continuity. Q53 verifies that a failed replay leaves no published projection. Q34 verifies that a sleeping actor receives a fresh activation and its private checkpoint after host restart. Q47 checks SQLite rehearsal evidence and rejects changed migration bytes at the protected release boundary. Q53 checks that reconstructed history remains readable and cannot acquire a journal writer.

The source exercises make scoped edits, run independent tests in a separate copy of the frozen checkout, and drive the journal through review and acceptance. They also exercise open debt and its CEO deferral route, retirement with outstanding work, a second runtime home in the same authority registry, and exact contract publication prerequisites.

The baseline identifies the run, source revision and build hashes. Each case file contains the measured effects or error. Check its SHA-256 against `summary.json`. Store the complete directory under independent custody. Do not commit private traces.

| Exit | Meaning |
| --- | --- |
| 1 | Execution or input error. Reconcile the failed attempt before retrying. |
| 2 | At least one case is blocked. Inspect each case's `effects.gaps`. |
| 0 | All probes produced observations for independent review. No approval has been issued. |

A local test cannot prove effects on another physical host. The source validator can check record consistency while the operator must confirm that referenced approvals, builds and deployment targets exist and match. A missing capability or unobserved requirement prevents qualification. Never transform a diagnostic summary into observer receipts.

## Protected run and decision

After [preflight and preparation](operations.md#qualify-an-installation), the independent Test Developer can invoke the same driver with the authorized draft in the separate test environment.

~~~sh
python upstream/agentic/runtime/exercise.py --report report.json --output traces --driver python tools/exercises/run.py --driver
~~~

This mode validates the exact case and stops at the first blocked exercise or error. The source probes use disposable targets. A deployment-specific exercise must also verify any effects outside their reach. The observer independently checks every required effect against the actual development configuration. Preserve failures. The TA and auditor review the same frozen report. The PM separately records the gate decision against the current suite, launch and evidence.

On the protected host, the CEO, PM or auditor checks the current decision without starting the host.

~~~sh
python tools/framework.py host readiness --suite PATH --json
~~~

A nonzero exit blocks readiness. Retain the decision digest and generation from a successful check. Recheck before dispatch and after any baseline change. The `ready` gate permits registered discovery and scheduling. Verify `design` for the published ontology prerequisite before dependent design work. Implementation requires `planned`. See [host dispatch](operations.md#provision-and-run-services) for the gate checks.

[Topic index](index.md) · [Table of contents](toc.md)
