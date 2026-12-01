---
id: pb-engineering-change
kind: playbook
status: active
owner: engineering
version: "0.13"
applies_to:
  - all-repositories
sources:
  - src-python-312-shlex-join-posix
  - src-python-312-operator-length-hint-estimated
  - src-rust-195-hashmap-remove-entry-key
  - src-dotnet-10-linkedlist-addlast-node-ownership
  - src-dotnet-10-string-split-options
  - src-dotnet-10-arraypool-rent-minimum
  - src-dotnet-10-file-openwrite-tail
  - src-ponytail
  - src-openai-codex-subagents
last_verified: 2026-11-19
review_due: 2027-02-19
---

# Engineering Change Workflow

## Purpose

Provide one proportional workflow for engineering changes from intake to handoff without turning every task into the same ceremony.

This playbook operationalizes, rather than replaces:

- `pol-agent-operating-model`
- `pol-workspace-git-hygiene`
- `pol-reuse-first`
- `pol-verification-definition-of-done`

Repository-local `AGENTS.md`, architecture decisions, commands, and gates remain authoritative for local facts.

## Core flow

```text
intake
  ↓
reuse / research
  ↓
decision / spec / plan when needed
  ↓
implementation
  ↓
verification
  ↓
review / handoff
  ↓
promote reusable learning when justified
```

The stages describe states of work, not mandatory documents. Small work should stay small.

## 1. Intake: define the change

Before editing, establish enough context to avoid solving the wrong problem.

Identify:

- desired outcome;
- repository and area that own the change;
- known acceptance criteria;
- explicit non-scope where scope creep is plausible;
- risk or reversibility concerns;
- applicable local instructions and decisions.

For a mechanical change, this may be a few sentences. For a substantial change, use `templates/task-spec.md` or an equivalent repo-local spec.

### Complexity decision

Use the lightest path that preserves correctness.

**Small / mechanical** — clear change, narrow scope, low risk, established pattern:

```text
inspect → reuse check → implement → relevant verification → handoff
```

**Non-trivial** — multiple files/components, unclear behavior, migration, meaningful design tradeoff, or material failure risk:

```text
inspect → research/reuse → explicit spec/plan → implement → broader verification → review/handoff
```

**Durable architectural decision** — changes boundaries, ownership, platform direction, public contract, or a long-lived constraint:

Record the decision before or with implementation using the repository's ADR mechanism. Use `templates/decision.md` where no local format already exists.

Do not create a plan, ADR, or research document merely because the template exists.

### Current execution context

For substantial integration, lifecycle or cross-repository work, establish one compact current-work entry in the existing task/spec/run record:

- primary repository, exact inspected base/head and relevant open work;
- authority paths and their approval state, distinguishing approved design from approved implementation;
- change ownership per repository and explicit Production/provider boundaries;
- requested versus actually available execution profile and resources;
- the next independently verifiable deliverable and the evidence needed to accept it.

Do not turn this into another mandatory file, parallel ledger or copy of the Handbook. Where delegation is explicitly authorized, reuse the dynamic `ref-agent-runtime-manifest` governed by `std-agent-runtime-routing` and `pat-durable-logical-agent-handoff`; the old fixed role-pod manifest is superseded. A request to make an engineering change alone does not authorize spawning workers.

Read current branches, consumers and open proposals before relying on an old roadmap or closeout. A merged framework, an approved design, a deployed producer and an adopted consumer are different facts. Preserve unrelated approved work when a new prerequisite is discovered; do not silently supersede it.

Discover tools, skills, CLI versions and authenticated scopes before relying on them. A historical inventory is not a successful availability check. Record requested and actual model/reasoning separately; do not silently translate an unavailable alias or treat a connector's presence as permission to mutate a provider. Load focused context deltas rather than reloading every historical plan at each checkpoint.

## 2. Search before building

Apply `pol-reuse-first` before designing a new solution.

Apply its [minimum-complete-change contract](../policies/reuse-first.md#minimum-complete-change) to the owning flow and relevant consumers, not only the file named in the request. For materially connected website/API/CRM/product-agent work, use `ref-connected-product-resource-map` to find existing boundary owners. Browser changes additionally use `pb-modern-web-platform-workflow`; backend-only work does not become frontend modernization.

Use this order unless the task gives a better reason:

1. same repository;
2. Engineering Handbook;
3. other internal repositories/assets;
4. existing internal patterns/templates;
5. mature external solutions and primary sources;
6. new internal design.

The search depth should be proportional to the cost of being wrong. Do not spend an hour researching a trivial local rename, and do not invent a security-sensitive or architectural mechanism after a superficial search.

### Research boundary

Research is appropriate when information is external, volatile, niche, disputed, high-impact, or when an existing solution may materially reduce work or risk.

Keep external facts separate from internal decisions. A source proving that a tool supports a feature does not prove that the organization should adopt it.

If research produces a potentially reusable source or learning, follow `governance/source-authority.md` and `governance/knowledge-promotion.md` rather than pasting the research into permanent agent context.

## 3. Decide and plan proportionally

Before non-trivial implementation, resolve material design questions that would otherwise cause rework.

A useful implementation plan answers:

- what files/areas change;
- what deliberately does not change;
- key interfaces or migration boundaries;
- verification required for the affected scope;
- any ordering/dependency between steps.

The plan SHOULD be executable and concrete, but MUST NOT become a second permanent architecture document.

Once the design is sufficiently resolved, implementation should proceed; do not keep reopening settled decisions without new evidence.

## 4. Prepare the workspace

Follow `pol-workspace-git-hygiene`.

Default operating model:

- one normal working tree;
- one short-lived branch for the change;
- no Git worktree unless explicitly requested or real same-repo parallelism clearly justifies it;
- no unrelated cleanup bundled into the change;
- no repository-resident scratch/review files when OS temp storage is sufficient;
- never destroy unmerged or user work to obtain a clean workspace.

Before editing an existing repository, account for pre-existing modifications so the task does not accidentally absorb somebody else's work.

## 5. Implement narrowly

During implementation:

- preserve the requested outcome as the primary scope;
- follow existing local patterns unless there is a deliberate reason to change them;
- prefer the smallest coherent change over speculative abstraction;
- do not perform unrelated refactors “while here”;
- make generated/transient artifacts stay out of the repository unless they are intended deliverables;
- make destructive or irreversible operations explicit;
- update durable docs/contracts when the implementation changes them.

For code authoring, renames, module/folder structure, dependency selection or refactoring, use the focused [Code Change and Maintenance Workflow](code-change-workflow.md) and its [Code Quality and Organization Standard](../standards/code-quality-organization-baseline.md). These clarify local naming, module ownership and safe cleanup without changing the Engineering Change lifecycle or prescribing a universal repository tree. Dependency and verification authority stay with their existing Standards.

### Repository asset lifecycle

Tests, scripts, documentation and CI/workflow files are executable or cognitive infrastructure. They are not free merely because they are not application runtime code.

For every durable repository asset, be able to name its current consumer:

- **test** → the material product risk/invariant it protects;
- **script** → the command, operator procedure, release/recovery path or automation that calls it;
- **documentation** → the current authority or audience that relies on it;
- **workflow/job** → the trigger, failure class and decision it protects;
- **fixture/helper/generated artifact** → the current test/build/tooling consumer that requires it.

Delete, merge or retire assets whose consumer disappeared. Git history is normally the archive; do not keep completed execution machinery, old plans or one-off helpers alive solely for historical comfort.

Confirm that the consumer really disappeared: inspect dynamic registrations/imports, routes, jobs, exports/contracts, config, fixtures and translation references as relevant. A textual search with no match alone cannot prove an asset is unused. Remove dependants with the obsolete path, without deleting unrelated or user-owned work.

Specific expectations:

- Extend/replace/merge tests before adding another permanent case that proves the same failure class.
- Remove test fixtures and helpers with their last consumer.
- Remove one-off import, migration, repair or release scripts after the operation unless a current runbook/recovery contract still calls them.
- Keep one current documentation authority per topic; reconcile temporary specs/plans/ledgers into durable docs when the repository uses that lifecycle, then remove the temporary authority.
- Do not add an Actions/workflow job simply because a command exists. Automatic jobs need a current high-frequency reason; expensive evidence can belong to scope-specific or explicit release gates.
- Do not preserve generated files in source control unless a current consumer or deterministic distribution contract requires them.

### Tests and debugging

Use TDD when the behavior can be expressed meaningfully and the red/green cycle adds value. Do not manufacture trivial tests just to claim TDD.

When behavior is broken or a test unexpectedly fails, diagnose before changing multiple unrelated things. Reproduce the symptom, identify evidence, form a hypothesis, test it, then apply the narrowest justified correction.

## 6. Verify before claiming completion

When a Python diagnostic needs a POSIX-style representation of arguments, verify the `shlex.join` and `shlex.split` round trip with empty, spaced and quoted tokens. Exercise that text as display data without invoking a shell. See `src-python-312-shlex-join-posix`.

When a Python iterator consumer uses `operator.length_hint()`, verify sizing input separately from the received items. Include an iterator whose estimate differs from its delivered count before using a count as completion evidence. See `src-python-312-operator-length-hint-estimated`.

When a Rust map removal publishes information from the stored key, verify the key and value returned by HashMap::remove_entry. Use an ordinary equivalent lookup key with distinct display data and confirm the stored representation, absence after removal and unaffected entries. See `src-rust-195-hashmap-remove-entry-key`.

Apply `pol-verification-definition-of-done` literally: evidence before claims.

Verification comes from the repository's real commands and scope rules. Do not invent a generic gate that does not exist.

Typical evidence may include:

- focused tests for changed behavior;
- broader affected-suite tests;
- lint/typecheck/static analysis;
- build or packaging;
- migration/schema checks;
- visual/manual evidence where automation does not cover the behavior;
- CI or deployment evidence when the repository requires it.

### Scope-to-gate rule

Run every gate required for the changed scope, not every command in the repository by habit.

If a required gate cannot be run:

- do not report it as passing;
- state what was not run and why;
- distinguish verified behavior from remaining risk.

A diff review is evidence about scope, not evidence that runtime behavior works.

One small test is a useful starting point, not a ceiling. Keep the allowed and denied paths, concurrency/replay and real integration/browser checks required by the affected risk; do not replace them with assertions about source text to shorten the change.

### Composition and consumer evidence

When handing a .NET `LinkedListNode<T>` from one owned list to another, verify both lists and the identity of the receiver's node. Adding an already attached node raises `InvalidOperationException`. If deliberate reuse is required, remove it from its current list before adding it to the next list and verify the resulting sequence. See `src-dotnet-10-linkedlist-addlast-node-ownership`.

When a .NET split carries positional input fields, verify the exact strings and indexes delivered by the configured options. Combining TrimEntries and RemoveEmptyEntries omits whitespace-only fields as well as empty fields. Exercise both cases and compare the ordinary nonempty control. See `src-dotnet-10-string-split-options`.

For behavior whose correctness depends on wiring, verify the configured entrypoint and its real collaborators, not only a helper with an injected mock registry. Trace the route/job through authorization, persistence, dispatch, consumer application and observable postconditions as applicable. A typed interface or successful idle run does not prove that required implementations are registered.

For asynchronous operations, distinguish accepted, persisted, dispatched, applied and completed. Completion evidence identifies the relevant producer and consumer revisions, durable operation and observed result. A successful HTTP acceptance or a desired-state row cannot stand in for consumer application. Reconciliation must compare intended and observed state rather than merely repeat the producer's status.

Where public packages are the boundary, verify a consumer outside the producer workspace using the approved distribution mechanism. A producer build alone does not prove a real consumer can install, authenticate or use the contract. Keep unverified deployment and consumer facts explicit even when local tests pass.

When changing a .NET producer that promises a complete replacement file, test
a shorter output against a longer existing file. `File.OpenWrite` starts at
the beginning of an existing file and can leave its old suffix in place.
Close the writer and read the complete bytes through the recipient. Compare
with a fresh destination and with the producer's intended replacement path.
See `src-dotnet-10-file-openwrite-tail`.

### Lifecycle and boundary failure classes

For access-changing, provisioning, suspension or offboarding work, select the material failure classes from the actual contract:

- existing/versioned resources rather than only pristine fixtures;
- exact lookups and complete paginated sets rather than the first page;
- duplicate/out-of-order delivery, concurrent workers, expired leases and retry eligibility;
- authorization on already-issued sessions, privileged paths and queued effects;
- partial failure, crash recovery and rollback without resurrecting revoked access;
- unaffected neighboring tenants, products or shared resources where isolation applies.

Prefer extending the existing risk-focused suite over creating one permanent test asset per checklist item. The durable contract decides whether suspension, revocation, offboarding and erasure are separate operations; never use a destructive path as a convenient substitute for a reversible one.

If an isolated consumer can authorize from local state, define and measure the permitted staleness and failure behavior. Do not promise instantaneous remote revocation while allowing indefinite stale permission. Numerical budgets and trade-offs belong to the product's approved contract, not this universal playbook.

Use local or authorized ephemeral environments for heavy or destructive verification. Confirm the actual deployment/schema/scheduler only at the appropriate authorized release gate; a source audit is not Production verification. Preserve separate evidence for technical checks, operational adoption and human product acceptance.

### CI/workflow changes

When changing CI or repository automation, verification includes the automation itself:

1. inspect representative recent run timings/cost where available;
2. identify duplicated PR/push/scheduled/release triggers;
3. state the intended high-frequency latency/cost budget;
4. implement the smallest workflow that still catches the required failure class;
5. run a real representative workflow after the change;
6. compare observed before/after timing and confirm timeout/cancellation behavior.

Do not declare CI “optimized” from YAML inspection alone.

Use `std-testing-release-quality-baseline`, `pat-risk-based-verification-matrix` and `pb-quality-release-review` for material CI/release changes.

When a .NET consumer reads data from a rented array, verify the logical
populated length and the actual receiver bytes. A rental can provide more
capacity than requested. Use owned marker bytes beyond the payload to
distinguish a complete receiver contract from a full-capacity read. See
`src-dotnet-10-arraypool-rent-minimum`.

## 7. Review and PR

Before opening or merging a PR, inspect the actual diff with fresh eyes.

Review affected callers and downstream behavior beyond the diff when they can invalidate it. For each actionable finding identify the concrete path/condition, user or invariant impact, evidence, scoped correction and unverified boundary. Prioritize/deduplicate without an arbitrary finding cap. An intentional debt marker is not immunity; apply the reuse policy's debt contract. An audit remains read-only unless fixing or issue creation is separately authorized.

Check for:

- unrelated files or cleanup;
- accidental secrets or temporary artifacts;
- stale comments/docs;
- duplicated policy or architecture text;
- orphaned tests/scripts/workflows/fixtures;
- scope that no longer matches the task;
- missing verification evidence;
- behavior changes not reflected in contracts or docs.

A concise PR description should communicate:

```text
Problem / outcome
What changed
Important non-scope or tradeoffs
Verification actually run
Checks not run / remaining risk
```

Do not inflate a small PR with ceremonial prose, and do not hide a large behavioral change behind a vague one-line description.

Merge only when the repository's actual review/check requirements are satisfied. Prefer squash for a short task branch when intermediate commits contain only iteration noise; preserve meaningful commit history when the repository has a reason to do so.

## 8. Handoff and workspace state

At handoff report what is useful to the next human/agent:

- outcome delivered;
- main files/areas changed;
- verification actually observed;
- required checks not run;
- remaining risk or dependency;
- branch/PR state when relevant.

The working state should be accounted for. Do not leave unexplained scratch files, abandoned worktrees, destructive cleanup, or unmerged user work hidden behind a “done” claim.

Merged remote branches SHOULD be deleted when repository settings/tooling allow it. Inability to delete a branch through the current tool is a tooling limitation to report, not a reason to force-move the ref.

## 9. Promote reusable learning deliberately

After a real project change, ask whether anything learned is genuinely useful across repositories.

- local and specific → keep it local;
- reusable implementation solution → candidate Pattern;
- repeatable procedure → candidate Playbook;
- recurring technical baseline → candidate Standard;
- mandatory cross-repository behavior → candidate Policy;
- stable rule with worthwhile enforcement → candidate executable asset.

Use `governance/knowledge-promotion.md`; do not automatically promote every lesson.

## Stop conditions

Do not silently push through a material unresolved conflict. Re-evaluate before implementation or merge when:

- requirements conflict in a way that changes the outcome;
- a supposedly local change alters a public or cross-repo contract;
- verification reveals a broader regression;
- the implementation needs destructive action not previously accounted for;
- evidence invalidates the chosen design;
- the change is expanding into a different project.

The goal is not to stop work for every uncertainty. The goal is to prevent hidden assumptions from becoming expensive decisions.

## Definition of done for the workflow

A change is ready for handoff when:

- requested scope is implemented or the remaining gap is stated explicitly;
- unrelated changes are excluded;
- applicable verification has fresh evidence;
- unrun gates are named honestly;
- durable decisions/contracts/docs are updated where necessary;
- branch/PR/workspace state is accounted for;
- reusable learning is promoted only when justified.
