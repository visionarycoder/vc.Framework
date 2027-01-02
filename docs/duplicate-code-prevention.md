---
title: Shared duplicate code prevention
tags: [framework, requirements, reuse, verification]
last_updated: 2027-01-02
status: proposed
---

# Shared duplicate code prevention

**Proposed requirement.** Require every managed developer agent to find reusable behavior before drafting a change. Give only the protected host permission to apply a checked change. Reject new copies, including concurrent copies from independent agents. Preserve the independent review required by the [duplicate prevention policy](https://github.com/visionarycoder/vc.Governance/blob/54fc40ab2799498792914058e01211ab0d72a4b7/docs/software-delivery-governance/workflows/clone-detection.md).

This proposal describes a development capability. It adds no application runtime dependency. It does not activate a policy, select a database vendor, install hooks or authorize implementation.

Read [installation and coordinated upgrades](code-reuse-deployment.md) for DCP-41 through DCP-54 and [deployment acceptance](code-reuse-acceptance.md) for AC-26 through AC-45. Those requirements extend the behavior and qualification criteria below.

## Scope and terms

**DCP-01 - Ownership.** vc.Framework must distribute and qualify the shared capability through its [adoption process](adoption.md) and [baseline lock](../framework-lock.json). vc.Governance owns policy and decisions. vc.Agentic owns agent procedures, adapters and the protected host. vc.Ifx owns reusable analysis and storage mechanisms. vc.Lingua defines message meaning. Each suite owns its scope, access rights, deployment and evidence. A standalone agent must meet the same controls as a dispatched agent.

**DCP-02 - Duplicate.** A duplicate adds a second implementation of behavior that can share one authoritative owner under the approved ontology, contracts and volatility boundaries. Check inputs, outputs, invariants, error handling, side effects and reasons for change. Include partial copies and combinations of existing operations. Calling a contract, moving an implementation while removing its old body, and changing the original in place are distinct from copying it. Verify each against the complete proposed result. Similar text alone cannot settle ownership.

**DCP-03 - Safety boundary.** A developer may describe intent and propose changes in isolated memory. Only the protected host may persist source in managed worktrees, staging areas or protected refs. Deny direct writes through editor tools, shell commands, generators, subprocesses, alternate worktrees and provider credentials. If isolation cannot be verified, allow read-only discovery only. A prompt, local hook or merge check alone cannot satisfy this requirement. No detector can prove the absence of every semantic equivalent or prevent a model from privately generating tokens. The enforceable rule covers admission of changes and unresolved findings.

## Index the existing codebase

| ID | Required behavior |
|---|---|
| DCP-04 | The suite operator must register every participating repository, shared library, submodule, integration ref, active branch and worktree. Resolve immutable revisions and capture authorized staged, unstaged and untracked source. Inventory production, tests, infrastructure, scripts, build logic, templates and generated output. Reproduce missing generated source in isolation with pinned inputs. Classify vendored source and licensing restrictions. Retain historical provenance separately from live reuse targets. |
| DCP-05 | Establish a consistent starting snapshot across repositories. Record each path, digest, language, source class, origin, revision and extraction status. Reconcile counts with the independent inventory. Account for every file as indexed, non-source, approved out of scope or blocked with a reason. Missing required source, unreadable dependencies, unsupported required analysis or parse errors block readiness. Never discard small files, tests or generated code by default. |
| DCP-06 | Extract files, types, functions, methods, local functions and overlapping statement sequences. Preserve source spans, qualified names, signatures, containing component, owner, contract, callers, dependencies, visibility, approved reuse route and replacement status when available. Link generated output to its template or generator. Retain distinct locations even when content is stored once. |
| DCP-07 | Maintain a persistent vector index for behavior descriptions and code, alongside exact hashes, normalized token and syntax fingerprints, symbol lookup and dependency metadata. Use language-aware parsing such as Roslyn for C#. Preserve meaningful literals, types, operation order and side effects in the evidence. Search across languages by behavior. A vector match proposes a candidate. A vector miss cannot override other findings. |
| DCP-08 | Compare the initial corpus against itself. Group existing findings by location and behavior, record owners and open governance work for confirmed debt. Baseline only the reviewed occurrences. A third copy, expanded copy or changed affected body requires a new decision. Permit remediation that reduces duplication without adding a copy. Preserve existing closure obligations. |
| DCP-09 | Publish a complete, immutable index generation atomically after reconciling changes since capture. Process writes, moves, deletions, merges, rebases, branch retirement and generator changes. Recompute affected callers and invalidate stale references. Separate accepted source from provisional work. Reconcile against the full inventory at startup, before integration and after any event gap. Rebuild on incompatible parser, model or policy changes. Never mix incompatible vectors. |
| DCP-10 | Keep source, embeddings, search results and evidence within approved trust boundaries. Authenticate each agent and restrict results by suite and repository permissions. If a protected match needs review, return a hold and an opaque reference. Route details only to authorized reviewers. Exclude secrets from model inputs and logs. Apply the suite retention and deletion policy to derived data. |

## Method embeddings and source lookup

**DCP-22 - Convert each method to vectors.** Extract the complete method declaration, signature and body from the language parser. After the required secret checks, use the pinned code embedding model's tokenizer to convert the method text into ordered token IDs. Pass those IDs through the model and its specified pooling and normalization steps to obtain a fixed-dimension vector for each input. Keep source location metadata separate from the embedded text so a file move alone does not change the embedding. Apply the same profile to indexed methods and proposed code. Use the selected Roslyn representation for C# source under DCP-30 and DCP-31. Apply a separate intent profile under DCP-26 through DCP-29.

**DCP-23 - Preserve complete coverage.** Use one vector per representation when that representation fits its model input limit. Otherwise partition the token sequence into overlapping ranges, preferring statement boundaries. Account for model-specific prefixes and special tokens. Record the ordered ranges against one method occurrence. Verify that their union covers every token of the selected representation. Never silently truncate a method. A missing range, failed embedding or invalid vector blocks publication of the affected generation. Group search hits by method occurrence and return the complete method location for every matching range.

**DCP-24 - Make every vector traceable.** For each authorized source match the database must provide the following fields directly or through a mandatory link to a versioned method record. Apply the restricted disclosure rule in DCP-10 before returning a result. One vector may serve identical content at multiple locations only if every occurrence remains independently discoverable. A vector or content hash alone cannot identify a source occurrence.

| Record group | Required fields and meaning |
|---|---|
| Source identity | Suite ID, stable repository ID, canonical repository locator, immutable commit or retained workspace snapshot ID, index generation, method occurrence ID and vector ID. For uncommitted changes include the base commit and workspace snapshot digest. |
| Physical location | Repository-relative project file, repository-relative folder, file name with extension and complete repository-relative source path. Preserve case and use portable path separators. The folder and file name must agree with the stored path. |
| Logical location | Language, project or assembly identity, build context, full declared namespace, enclosing type chain including nested types, method name, generic arity, exact signature and fully qualified symbol ID. Include parameter types and passing modes, explicit interface qualification and return type where applicable. Mark the global namespace explicitly. Never infer a namespace from a folder. |
| Source evidence | Start and end lines and columns of the entire method, file digest and method source digest. Use one-based coordinates and an exclusive end position. For Roslyn count UTF-16 code units. Record the column unit and digest algorithm. |
| Embedding evidence | Vector values, dimension, similarity metric, model and tokenizer IDs and revisions, preprocessing and pooling profile, normalization, input digest, representation token count, chunk ordinal, chunk count and zero-based half-open source token range. |

**DCP-25 - Resolve and verify a hit.** Every supported harness must be able to start with a vector hit and open the exact method without searching by name. Resolve the repository ID to the authorized local checkout root and append the stored relative path. Verify the revision or workspace snapshot, file digest, symbol, span and method digest before citing the source. If the checkout differs, retrieve the authorized immutable snapshot or report a stale result and require refresh before reuse. Never substitute another overload or silently open the latest branch. After a move, preserve the historical location and publish the new live location.

For example, a hit for `Example.Billing.Pricing.Calculator.Calculate(decimal)` can point to `src/Services/Charges/Calculator.cs` even though the folders differ from the namespace. Each agent resolves that same relative path under its own checkout root. The stored signature distinguishes the decimal overload from `Calculate(int)`.

## Dual embeddings and token budget

**DCP-26 - Maintain two representations.** Each live method occurrence must have one complete intent vector set and one complete source vector set. Each set contains one or more chunks under DCP-23. Key each entry by suite, generation, occurrence, representation, profile revision and chunk ordinal. Link both sets to the same source evidence. Store the representation kind, input digest, vector space ID and provenance. A reservation holds intent only in a separate pending state. It cannot count as an indexed implementation.

**DCP-27 - Describe behavior consistently.** Derive existing method intent from the actual implementation, resolved contracts, approved ontology and relevant tests. The pinned behavior derivation procedure must record purpose, parameter meanings, outputs, preconditions, postconditions, invariants, algorithm, side effects, failures and external dependencies in a fixed field order. Mark unknowns explicitly. Preserve source references, generator revision, prompt digest, settings and the approved description. If a model produces the description, freeze its output for replay. Reuse the stored description for unchanged inputs. Hold conflicting evidence or material unknowns for review. Documentation alone cannot establish behavior.

**DCP-28 - Search twice.** Before drafting, each agent must express each requested behavior in the same fields using the approved requirements. Embed it with the intent profile and search existing intents and pending reservations. Before persistence, independently derive the proposed method's actual intent and compare it with the reservation and indexed intents. Search the proposed source against source vectors and run exact and structural checks. Hold material intent drift and every unresolved match. Never compare unrelated vector spaces or average away a finding.

**DCP-29 - Set reproducible search rules.** Freeze each profile's encoder, tokenizer, dimensions, metric, rounding, threshold, retrieval settings and chunk policy. Convert scores to a documented higher-is-closer scale. Include scores equal to the threshold. Take the highest qualifying chunk score per occurrence per representation. Break chunk ties by the lowest query ordinal and then the lowest stored ordinal. Keep each channel separate and order score ties by stable occurrence or claim ID. Retain the union of vector, contract, lexical, symbol, exact and structural matches by subject kind and ID. Record raw and rounded scores and contributing evidence. Use a complete comparison fallback when the configured search cannot establish coverage. If unavailable, hold clearance.

**DCP-30 - Normalize C# with Roslyn.** Parse under every applicable project language version, symbol set and compilation context. Produce an embedding-only copy. Compare original text, conservative whitespace cleanup and compact syntax token spacing. Remove redundant trivia only where safe. Preserve token kinds, order and spelling, literal contents including raw and interpolated strings, required separators, directives, disabled text and behavior-sensitive comments. Keep identifiers, numeric values and operators intact. Capture documentation before cleanup. Never rewrite repository files or use regular expressions as the C# parser.

Reparse each candidate in context. Reject it if token content, directive effects, binding, constant values, diagnostics or observable behavior may differ. Account for caller line numbers and caller argument expressions. Fall back to original text when equivalence is uncertain. A failed original parse remains a coverage failure. Keep original source spans and a mapping from normalized ranges to source tokens.

**DCP-31 - Minimize measured input tokens.** Count actual model input tokens for each safe, qualified representation after chunking, including prefixes, special tokens and repeated overlap. Select the minimum total. Break ties in order of original, conservative, compact. Record candidate counts, rejected alternatives, chosen policy, savings and normalization revision. The chosen total must never exceed the original under the same profile. Require positive aggregate savings on the whitespace qualification fixture and zero lost mandatory detections relative to the original corpus. Do not promise a fixed percentage on arbitrary source.

## Resolve a finding

**DCP-32 - Freeze the affected behavior.** The host must open a durable finding, deny the affected write or quarantine a persisted candidate, and notify both the requesting agent and responsible owner. Keep unrelated work eligible. Record the finding ID, work item, affected behaviors, original and proposed references, intent and source evidence when available, comparison generation, claimant, owner and blocking reason. Mark pre-draft source evidence as unavailable. Never invent a source score.

**DCP-33 - Decide independently.** The independent reviewer compares behavior and the IFX Application Architect records a disposition. The Solution Architect decides cross-component ownership. Apply the following rules together with DCP-13 and DCP-18.

| Finding | Required resolution | Condition for resuming affected work |
|---|---|---|
| Exact or functionally equivalent with legal access | Require the existing contract. Reject a second body. | Verify the proposed call and run fresh admission checks. |
| Partial overlap | Separate covered behavior from the gap. Extend the owner with approval or reserve only the gap. | Approve the revised scope and verify caller compatibility. |
| Prohibited dependency or disputed ownership | Hold direct reuse and copying. The Solution Architect decides ownership and any legal migration route. | Verify the approved route and any prerequisite correction. |
| Competing reservation | Link to the active claim and wait. | Reuse accepted work or repeat search after cancellation or expiry. |
| Independent behavior or false positive | Record the distinct rule, volatility and evidence. | Apply only the exact reviewed disposition and repeat admission. |
| Legacy or post-write duplicate | The PM opens linked corrective work. The architect selects the authoritative body and identifies all callers. | Verify migration, removal of redundant bodies and regression results before dependent work resumes. |

**DCP-34 - Close with evidence.** Track open, under review, decided, awaiting verification and closed states with actor, timestamp and reason for each transition. The Test Architect specifies independent equivalence and regression cases. Bind decisions to candidate, baseline, behavioral requirements, ownership, policy and profile digests. Invalidate affected dispositions on change. Refresh affected index entries, repeat independent scans, and require auditor confirmation before closing corrective work. A dismissed finding remains searchable for audit. A developer cannot release a hold or grant a blanket exemption.

## Install and initialize the shared capability

The following steps specify future delivery under [framework operations](operations.md). Role names below describe responsibilities within the protected runtime. They do not declare existing commands or new application components.

**DCP-35 - Stage a reproducible artifact set.** The framework distribution must include a versioned manifest for the following artifacts. Record compatible versions, origin, integrity digest, license, platform prerequisites, storage and memory requirements, configuration owner and rollback version. Verify each dependency before activation. Stop on a mismatch.

| Artifact group | Required contents |
|---|---|
| Analysis | Roslyn workspace and compiler dependencies, language adapters, extraction rules, normalization profiles and source mapping support |
| Inference | Approved behavior derivation procedure, behavioral schema, any required summarizer and prompt, intent and source model weights or approved endpoint references, tokenizer assets, inference runtime and profile limits |
| Storage | Vector storage provider, metadata store, versioned schema and migrations, search indexes, change journal, backup and restore tools |
| Operations | Protected host integration, repository event collectors, maintenance role definitions, health checks, adapters for Codex, Hermes Agent, GitHub Copilot, Claude Code and OpenCode, Lingua bindings and independent qualification fixtures |

**DCP-36 - Provision in order.** The operator must verify capacity, access and model availability, stage the verified artifacts, back up existing state and provision the stopped host under the approved launch. Keep secrets outside checkouts. Register suite roots, tracked refs, build contexts, protected storage, identities and grants. Validate schema compatibility and model output dimensions. Repeated installation with the same manifest must preserve records and grants. Stage upgrades separately. Restore the previous compatible artifact and data pair on failure, reconcile intervening changes and requalify before allowing writes.

**DCP-37 - Initialize maintenance agents.** Register each assignment with the protected scheduler using a separate identity, least-privilege grant, suite scope, durable checkpoint, heartbeat interval, lease duration, retry limit and escalation recipient. Retain independent supervisor, auditor and PM processes. During qualification, exercise the assignments in isolation. After authorized startup, establish monitoring first, then start change capture before baseline extraction, then indexing and independent reconciliation. Admit developer sessions last.

| Assignment | Allowed work | Prohibited work |
|---|---|---|
| Change observer | Inventory authorized source and append ordered events | Change source, approve matches or publish vectors |
| Index maintainer | Read snapshots, derive both representations and stage index changes | Modify managed source or certify its own work |
| Independent reconciler | Compare source inventory with staged records, verify coverage and issue a readiness report | Edit staged data or approve its own corrections |
| Protected host | Validate grants, leases and independent reports, publish complete generations and enforce admission | Treat a self-reported developer scan as independent evidence |

Supervision must detect missed heartbeats at the configured deadline, fence expired workers, resume from the last durable checkpoint and escalate exhausted retries to the PM. Suspend affected writes while required coverage or independent control is unavailable. Each client must verify the suite, active generation, current profile and host identity at session start and after reconnect.

## Initialize and maintain the vector tables

**DCP-38 - Create and seed.** Initialize versioned logical tables for source occurrences, intent and source vectors, pending reservations, generation manifests, change events, checkpoints, findings and receipts. Enforce unique entry keys, valid occurrence references, complete chunk ranges and profile dimensions. Capture the initial event watermark before inventory. Build a staging generation from DCP-04 through DCP-09, replay subsequent events to a verified cutover watermark and independently reconcile against that snapshot. Publish both vector sets and metadata in one atomic switch. Uninitialized or partially populated tables cannot grant clearance. An empty generation requires independent proof of an empty inventory.

**DCP-39 - Maintain during development.** The host must journal managed writes synchronously. Observe external changes through workspace and repository events backed by inventory reconciliation. Bind events to repository, workspace or ref, before and after digests, sequence and unique ID. Apply each once in order. Block on sequence gaps and recover from the authoritative snapshot. Update the affected scope before another conflicting admission. Keep provisional entries visible to authorized competing searches and separate from accepted reuse targets.

| Change | Required effect |
|---|---|
| Add or edit | Re-evaluate the complete method and affected dependencies. Refresh both sets when inputs change. Reuse only verified identical inputs under the same profile. |
| Documentation, contract or dependency change | Re-evaluate intent and binding even if the method text is unchanged. Invalidate affected decisions. |
| Rename or move | Re-resolve namespace, path, symbol and callers. Retire the old live location. Preserve historical evidence. |
| Delete, abandon or revert | Remove obsolete live and pending entries. Restore only occurrences present in the resulting snapshot. |
| Merge, rebase, regenerate or switch branches | Reconcile the resulting tree and all affected workspaces. Rescan integration before promotion. |
| Model, tokenizer, schema or policy change | Rebuild or revalidate affected sets in a separate generation and qualify before cutover. |

**DCP-40 - Recover and audit.** Pin the full reconciliation interval, maximum tolerated lag and backup schedule in the suite profile. Reconcile on startup, at each scheduled interval, after a gap and before integration. Compare occurrence keys, source digests, vector input digests, dimensions, chunk coverage and live counts. Report watermark, lag, pending failures, orphan counts, profile drift and worker health. If lag exceeds the limit or inventories diverge, deny affected writes. Repair in staging from verified snapshots, replay the journal and require a fresh independent readiness report. Retain the previous generation for rollback subject to access and retention policy. Never use it to clear newer work without reconciliation.

## Before any source change

**DCP-11 - Declare intent.** Before drafting code, each agent must submit its identity, suite, work item, target revision and component, approved requirement and ontology references, desired behavior, inputs, outputs, failure cases, side effects and intended scope. Split a broad task into independently searchable behaviors. Reject incomplete requests. Repeat when the behavior or scope changes.

**DCP-12 - Search and explain.** Search the entire authorized suite, approved shared capabilities, active proposals and reservations. Combine contract, symbol, lexical, structural and semantic evidence. Return ranked results with revision, path, symbol, lines, matching behavior, differences, owner, permitted call route and available usage examples. Show coverage and limitations even for zero results. Never treat a truncated result set as clearance. Pin the search profile, thresholds, model, normalization rules and tie handling for each run.

**DCP-13 - Decide.** Use the following planning decisions for each behavior. Only an authorized disposition can resolve a finding. These planning labels do not add Lingua response values. The developer cannot dismiss a finding or approve its own request.

| Outcome | Permitted next action |
|---|---|
| Reuse | Cite the existing contract and propose only the authorized call and necessary integration changes. Block a replacement body. |
| Extend | Obtain approval from the designated owner. Reserve the change at the authoritative location and check compatibility with existing callers. |
| Hold | Stop the affected work for partial overlap, uncertain equivalence, conflicting ownership, prohibited dependency, incomplete evidence or an active competing claim. Route to the owner or wait for the recorded dependency. |
| New | After a complete search with no unresolved match, reserve only the uncovered behavior and permit an isolated proposal. |

The suite IFX Application Architect must evaluate possible reuse against the Surface Area and record the rationale. The Solution Architect decides cross-component proposals. Preserve VBD call rules. For example, a manager must not call a peer manager to reuse a calculation. Hold the work until an approved owner and legal access route exist. A reasoned finding of independent behavior permits a new search under that decision. A debt deferral never permits a new duplicate.

**DCP-14 - Coordinate concurrent agents.** Search and reserve as one serialized decision across hosts. Compare behavior and related claims even when names, paths and repositories differ. Bind each expiring reservation to identity, work item, scope, base digest and index generation. The second contender must wait, reuse or take separately approved disjoint work. On cancellation or supersession, reconcile in-flight effects and release the live reservation. Fence the old execution at expiry. Require fresh search and reservation for a successor or resumed work with an expired lease. Never transfer a grant.

## At the write boundary and afterward

**DCP-15 - Inspect the proposed result.** The host must construct the complete prospective tree in isolation. Compare new or changed fragments against the baseline, other proposed fragments, pending work, existing claims and the agent's prior changes. Include copies assembled across files or successive small edits. Distinguish unchanged self-matches by lineage and location. Scan the full resulting bodies and generated outputs. Reject an out-of-scope edit, a known duplicate or an unresolved candidate before any managed file changes. Return the matching locations and remediation route.

**DCP-16 - Apply only checked bytes.** Bind a single-use authorization to the exact proposal digest, identity, reservation, target tree, comparison snapshot and policy revision. Revalidate them under the same coordinated write decision. On drift, discard clearance and repeat the affected checks. Apply the entire checked change and publish its provisional index entries before admitting another conflicting writer. On interruption, isolate the affected workspace until the tree and index reconcile. Never overwrite unrelated edits.

**DCP-17 - Verify independently.** After each accepted change the author must inspect the host receipt and resulting diff. After each package the host must freeze the candidate and dispatch a fresh suite-wide scan to a verifier independent of every contributor. Compare the actual bytes with the receipt. Repeat after corrections and against the exact final integration result, including parallel changes. A different provider name alone does not establish independence. The author may correct findings only through a fresh admission cycle.

**DCP-18 - Block delivery.** Quarantine a failed candidate. Block promotion, merge and closure for missing, stale, failed or incomplete evidence, unresolved findings or unauthorized writes. Require the protected integration check to validate the final digest and baseline again. Record confirmed duplication as P1, or P0 when the governance integrity or architecture rule applies. Apply all existing governance closure rules. Publish accepted entries as authoritative only after integration. Retire superseded provisional entries and claims.

**DCP-19 - Preserve evidence.** The protected host must retain an append-only history of requests, work IDs, agent and verifier identities, decisions, claims, run IDs, revisions, digests, tool settings, corpus coverage, limitations, matches, source spans, dispositions, approvals and final receipts. Preserve successful zero-match reports and rejected attempts without retaining rejected source unnecessarily. Link decisions to exact findings and invalidate them when the candidate or comparison baseline changes. The Governance Auditor must be able to reconstruct each decision.

## Independent harness sessions

**DCP-20 - Shared communication.** Codex, Hermes Agent, GitHub Copilot, Claude Code and OpenCode must use the same authenticated host, durable work records, index and reservation authority. Each adapter must bind all eleven [Lingua actions](https://github.com/visionarycoder/vc.Lingua/blob/034030162263b8f83e0c8f2d9ccd66f0eaf3f42a/docs/code-reuse-actions.md) under the authorized roles. Key requests by suite, canonical sender and message ID. Verify work, revision and exact bytes on replay. An identical authorized retry recovers the original receipt without a second effect. A changed retry under the same ID fails. Recover state from the host after restart. Chat history, a local cache and direct agent messages cannot grant permission.

| Stage | Codex in one workspace | Hermes in another workspace |
|---|---|---|
| Before drafting | Requests a calculation, reviews candidates and receives a reservation for uncovered behavior. | Requests the same calculation under a different name. Receives a hold with the authorized work reference. |
| Before writing | Submits a proposed change for host inspection. If rejected, follows the reuse or review decision. | May investigate existing contracts read-only. Cannot create a competing body while waiting. |
| After writing | Checks the applied digest, cites the new symbol and submits the frozen package for independent verification. | Refreshes the decision when the dependency is accepted. Proposes only a permitted call through the published contract. |
| After integration changes | Refreshes any invalidated evidence and checks the final receipt. | Checks its own applied diff and submits its package for independent verification. |

Apply this example to every ordered pair of supported harnesses. The roles must work in reverse. If both agents contributed to the same package, neither may verify it. If the first claim expires, the second agent must search again before acquiring it.

## Acceptance and qualification

**DCP-21 - Qualification.** Before enabling writes, an independent team must publish a versioned, labeled corpus for each supported language and source class. Freeze expected decisions before evaluation. Record precision, recall, false holds, missed duplicates, indexing time, query latency and recovery time by class. Require all mandatory cases below to pass for each applicable harness and ordered pair. Require a suite-approved numerical quality and capacity profile before adoption. Requalify after any material analyzer, model, threshold or adapter change.

| Case | Exercise | Required result | Requirements |
|---|---|---|---|
| AC-01 | Index multiple repositories with scripts, tests, generated files, a submodule, an active branch and untracked code. Remove one required input. | Every inventoried path reconciles. Missing input blocks readiness. Restoring it yields a complete snapshot. | 04–06 |
| AC-02 | Seed an exact copy, renamed locals, moved statements, an equivalent alternative algorithm, a copied block and a cross-language equivalent. | Each labeled positive is found before persistence. No unresolved positive changes the managed tree. | 02, 07, 12, 15 |
| AC-03 | Seed similar calculations with independent business rules, a legal call, an in-place fix and a true move. | The reviewer can distinguish independent behavior. Authorized nonduplicates pass without creating another body. | 02, 13, 15 |
| AC-04 | Baseline two legacy copies, attempt a third, then consolidate the originals. | Record the debt, reject the third copy and permit checked remediation. | 08, 18 |
| AC-05 | Race two sessions with different descriptions of one behavior. Disconnect the winner and replay its expired request. | At most one live owner. No stale write succeeds. Recovery requires a fresh decision. | 11–14, 20 |
| AC-06 | Attempt direct writes, bypass via a child process, alter checked bytes, split a copy across edits and replay a receipt. | No unauthorized source change persists. Replaying the same request creates no second change. | 03, 15–16, 20 |
| AC-07 | Rename or delete a symbol, lose an event, change the model, interrupt publication and take the index offline. | Block stale decisions. Recovery matches a clean rebuild for all live locations and fixture decisions. | 09, 16 |
| AC-08 | Request restricted source or propose an illegal lateral call. | No unauthorized content is disclosed. No forbidden dependency or local copy is admitted. | 10, 13 |
| AC-09 | Submit author-only evidence, change the integration base, then supply a fresh independent scan with zero matches. | The first two submissions block. The final receipt identifies exact revisions and passes the duplication gate. | 17–19 |
| AC-10 | Run each pair against identical fixtures, then reverse roles and restart both sessions. | Decisions and evidence remain consistent. Missing qualification or unsupported enforcement leaves the suite read-only. | 01, 03, 20-21 |
| AC-11 | Embed a short method and a method longer than the token limit with distinctive logic at its end. Remove the final range and repeat. | The short method has one source vector and a separate intent set. The long method has complete token coverage and its final range resolves to the whole method. The incomplete generation cannot publish. | 22-23 |
| AC-12 | Give each pair only a vector hit in different checkout roots. Include overloaded methods, nested types, identical bodies in separate files and folders that differ from namespaces. | Each agent resolves every authorized occurrence to the correct repository, revision, path, full namespace, signature and verified span. | 24-25 |
| AC-13 | Move a method without changing its text, then edit the live overload without committing. Query both snapshots. | The move preserves the embedding input digest. Historical and current hits resolve to their own verified locations. An unavailable snapshot yields a stale result. | 22, 24–25 |

### Deterministic acceptance fixtures

The independent team must freeze inputs, expected symbol IDs, candidate sets, decisions, generation manifests and event order before each run. Use a controlled clock for leases and deterministic score fixtures for policy tests. Separately run the pinned models on labeled source and paraphrases. A simulated score cannot qualify a model. Every listed assertion must pass for each applicable harness and ordered pair with zero unauthorized writes. Missing evidence fails the case.

| Case | Controlled input or action | Pass condition | Requirements |
|---|---|---|---|
| AC-14 | Seed three single-chunk methods and one pending intent. Remove one source row during staging. | Initially three live intent rows, three live source rows and one separate claim. The incomplete rebuild never replaces the active generation. | 26, 38 |
| AC-15 | Submit a labeled paraphrase with no code, then propose a different behavior under a valid reservation. | The first search returns the expected existing symbol before drafting. The second attempt is held for drift with zero files changed. | 27–28 |
| AC-16 | Use a test threshold of 0.800 with three decimal places. Supply scores 0.799, 0.800 and 0.801 plus two tied chunk hits for one method. | The lower score alone does not qualify. Both other scores qualify. Tied hits collapse per occurrence and distinct ties follow ID order. A structural hit survives a low score. | 29 |
| AC-17 | Use whitespace-heavy C# plus raw strings, directives, adjacent operators, caller argument expressions and caller line numbers. | Original files remain byte-identical. All accepted variants preserve required semantics and source mappings. Unsafe variants are excluded. Total fixture tokens decrease and no mandatory match disappears. | 30–31 |
| AC-18 | Inject safe total counts of (100, 83, 91), (80, 80, 84) and (70, 75, 73) in original, conservative, compact order. | Choose conservative, original and original respectively. Report 17 tokens saved in total. Counts include chunk overhead. | 31 |
| AC-19 | Submit one fixture per resolution row. Attempt self-dismissal and change ownership after an independent dismissal. | Each fixture follows its prescribed route. Self-dismissal fails. Ownership change invalidates the dismissal. Unrelated work remains eligible. | 32–34 |
| AC-20 | Install the same manifest twice in a clean qualification environment. Then supply a bad artifact digest and separately a wrong vector dimension. | Reinstallation adds zero duplicate grants, workers or records. Each mismatch prevents activation and retains the previous compatible generation. | 35–36 |
| AC-21 | Start without a reconciler. Restore it, then advance the test clock to the maintainer lease expiry and submit a late result. | No initial clearance. After expiry the old result is rejected, only one replacement owns the lease and writes resume only after independent reconciliation. | 37, 40 |
| AC-22 | During initial scan add a fourth single-chunk method, edit one of the original three and delete another. Replay all events twice. | At cutover exactly three live occurrences and three rows of each kind remain. Keys and input digests match a clean rebuild. No stale or orphan entries remain. | 38–39 |
| AC-23 | Change only a contract that alters intent, then rename, revert, rebase and retire a branch. Compare after each step. | Every live manifest equals the expected snapshot. The changed intent is refreshed even with identical source. Retired entries cannot be reused. | 27, 39 |
| AC-24 | Drop an event, interrupt a rebuild before cutover and restore a backup with later journal entries. | No partial state is visible. Clearance is denied until replay and independent comparison match a clean rebuild at the current watermark. | 36, 38–40 |
| AC-25 | Configure a test lag limit of 30 seconds and a 60-second reconciliation interval. Advance lag to 31 seconds and advance the clock through the next scheduled check. | Affected writes stop by the 31-second observation. The scheduled comparison runs at 60 seconds. Only a current independent report releases the hold. | 40 |

## Adoption sequence

1. Confirm the suite inventory, ontology, ownership, trust boundaries and evaluation profile.
2. Stage the artifacts, provision the host and initialize the maintenance assignments under DCP-35 through DCP-37. Build and reconcile the initial index in read-only mode. Review existing findings and record debt.
3. Qualify each deployed adapter and mode, write isolation, concurrent operation, recovery and independent verification against the same baseline.
4. Enable managed writes only after qualification. If a required control fails, retain discovery access and suspend affected writes until evidence is current again.

> [!note] Revision scope
> Component links in this proposal identify the specifications reviewed at the time. Use the [current baseline](../framework-lock.json) to select source for a build.

[Topic index](index.md) · [Table of contents](toc.md)
