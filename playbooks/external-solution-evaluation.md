---
id: pb-external-solution-evaluation
kind: playbook
status: active
owner: engineering
version: "0.9"
applies_to:
  - all-repositories
sources:
  - src-dotnet-10-ordered-dictionary-get-at
  - src-dotnet-10-linq-concat-deferred-sources
  - src-dotnet-10-concurrentqueue-enumerator-snapshot
  - src-dotnet-10-regex-nonbacktracking-capture-history
  - src-dotnet-10-linq-groupby-deferred
  - src-dotnet-10-linq-groupby-first-movenext
  - src-python-312-functools-singledispatch
  - src-node-24-create-require-owner
  - src-ecc
last_verified: 2026-11-05
review_due: 2027-02-05
---

# External Solution Evaluation

## Purpose

Evaluate an external library, framework, service, design system, reference implementation, method, or engineering practice before adopting it, adapting it, or using it as evidence.

This playbook operationalizes `pol-reuse-first` and `gov-source-authority`. It does not create a second approval process and does not require a document for every dependency choice.

Use it when the decision is expensive, durable, cross-cutting, security-sensitive, difficult to reverse, or likely to be reused across repositories.

## Decision outcomes

An evaluation should end in one of these relationships with the candidate:

- **adopt** — use substantially as provided;
- **adapt** — reuse the implementation or structure with deliberate changes;
- **learn** — reuse concepts/evidence but implement independently;
- **reject** — the candidate is not a fit for the current need;
- **defer** — evidence is insufficient or the decision is not yet needed.

These are decision outcomes, not lifecycle states for handbook documents.

## 1. Define the actual problem

Before comparing products or projects, state the capability needed and the constraints that matter.

Capture only what can change the decision, for example:

- required behavior;
- integration/runtime constraints;
- data or security boundaries;
- supported platforms;
- accessibility/performance requirements;
- acceptable operational burden;
- licensing or commercial constraints;
- migration/reversibility needs.

Avoid starting with “Should we use X?” when the real question is “What is the lowest-risk way to provide Y?”

## 2. Check internal reuse first

Before deep external research, confirm whether the current repository, handbook, another internal repository, or an existing internal asset already solves the need.

An external option should not displace a working internal solution without a material benefit.

Likewise, an internal solution should not be protected merely because it already exists if a mature external solution materially reduces risk, maintenance, or duplicated engineering effort.

## 3. Gather authoritative evidence

Separate candidate facts from commentary about the candidate.

Prefer evidence according to `gov-source-authority`:

1. specifications/standards and official documentation;
2. original implementation/project documentation;
3. mature reference material;
4. community evidence for discovery or gaps.

Register external sources in `machine-readable/sources.yaml` when they materially support handbook or deliberately promoted cross-repository knowledge. A repo-local one-off evaluation may keep its evidence local until promotion.

Record uncertainty explicitly. Do not convert an unverified assumption into a negative or positive finding.

## 4. Evaluate applicability

When evaluating a .NET ordered dictionary used with integer keys, verify keyed lookup separately from `GetAt` positional access. Include the effect of deleting an earlier entry on a later position and confirm the surviving keyed value. See `src-dotnet-10-ordered-dictionary-get-at`.

When an evaluated .NET adapter returns an `Enumerable.Concat` sequence, check when the downstream consumer starts each source. Include a partial read and a fixture with a changed later source before its first item is requested. See `src-dotnet-10-linq-concat-deferred-sources`.

When evaluating a .NET ConcurrentQueue for an existing consumer, verify the difference between an earlier enumerator and a newly obtained one after producer state changes. A retained queue enumerator represents a snapshot. Check ordinary dequeue and enqueue receipts independently when the downstream consumer expects current queue values. See `src-dotnet-10-concurrentqueue-enumerator-snapshot`.

When evaluating .NET's nonbacktracking regex mode for a parser that consumes repeated capture groups, verify the actual `Captures` delivered in addition to the match and final group value. Supported patterns can yield the same overall match while the nonbacktracking engine records only the last capture of a repeated group. See `src-dotnet-10-regex-nonbacktracking-capture-history`.

When evaluating LINQ `GroupBy` for a consumer that needs its first group
before the input is exhausted, observe source enumeration through the first
successful `MoveNext`. Query construction can defer work while the first
result still requires the source to be read. Use a finite source with a late
error and compare it with a streaming projection on the same runtime.
See `src-dotnet-10-linq-groupby-deferred` and `src-dotnet-10-linq-groupby-first-movenext`.

Evaluate the dimensions that could materially change the decision. Mark irrelevant dimensions as `not material` rather than inventing analysis.

Typical dimensions:

### Functional fit

- Does it solve the required problem without substantial unrelated machinery?
- Which required capabilities are missing?
- Which bundled capabilities create unwanted complexity?

### Maintenance and maturity

- Is the project/service actively maintained where that matters?
- Is there a stable release/support model appropriate to our use?
- Would ownership transfer to us if the upstream project stalls?

Popularity alone is not maintenance evidence.

### Security and trust boundary

Consider attack surface, dependency/supply-chain exposure, privilege/data access, update model, secrets, hosting, and whether the candidate moves a trust boundary.

Security depth should match the actual risk. Do not perform ceremonial security analysis for a static documentation helper, and do not treat a security-critical dependency as a cosmetic choice.

### Performance and resource cost

Evaluate only where the candidate could materially affect latency, startup, bundle/runtime cost, storage, compute, network, or operational limits.

Prefer measured evidence over reputation when performance is a decision driver.

### Accessibility and UX

For user-facing solutions, assess whether the candidate supports the applicable accessibility and interaction requirements without costly remediation.

### Licensing and commercial terms

Determine whether intended use, redistribution, modification, SaaS/commercial deployment, attribution, or generated artifacts are compatible with the actual terms.

“Open source”, “free”, and “free to read” are not interchangeable licensing conclusions.

### Operational complexity

Account for deployment, upgrades, observability, backups, incident handling, configuration, local development, and skills required to own it.

A feature-rich platform can be a worse solution than a small component if its operating cost dominates the value it provides.

### Lock-in and reversibility

Ask what becomes proprietary or difficult to migrate: data, APIs, workflows, runtime assumptions, UI/component contracts, hosting, or team knowledge.

Lock-in is a tradeoff, not an automatic rejection. Evaluate it against the value received and realistic migration cost.

### Architecture fit

Check compatibility with existing boundaries, deployment/runtime model, ownership, data model, and public contracts.

Do not distort a healthy architecture merely to accommodate a candidate unless the architectural change is itself the deliberate decision.

### Migration and adoption cost

Include integration effort, migration, retraining, coexistence period, rollback, and cleanup of the displaced solution.

A candidate can be better in isolation and still not justify migration today.

### Long-term ownership

Make explicit who owns:

- configuration and upgrades;
- defects or custom adaptations;
- vendor/upstream monitoring;
- migration if the solution is retired.

## 5. Compare credible alternatives

Do not build a comparison table with many weak options just to appear comprehensive.

Compare the smallest set that can realistically change the decision:

- current/internal solution where one exists;
- strongest external candidate(s);
- a small custom implementation when it is genuinely viable;
- “do nothing/defer” when the capability is optional.

Do not use weighted numeric scoring by default. Scores often hide subjective assumptions behind false precision. Use explicit tradeoffs unless repeatable procurement at scale later justifies a scoring model.

## 6. Resolve uncertainty proportionally

When evaluating a Python adapter that uses `singledispatch` with abstract base classes, invoke a representative input through the actual generic function. Multiple matching virtual base classes can leave dispatch ambiguous. Check the intended implementation is selected for each supported input, including a concrete registration where the adapter provides one. See `src-python-312-functools-singledispatch`.

If uncertainty is material and cannot be resolved from evidence, run the smallest useful validation:

- focused spike;
- compatibility test;
- benchmark;
- accessibility check;
- license/legal review;
- security review;
- small integration proof.

A proof of concept should answer a decision question, not quietly become production code by inertia.

Delete or deliberately promote experimental artifacts after the decision; do not leave unexplained prototype debt in a consumer repository.

For an adopted Node tool that resolves a dependency relative to a specific
consumer, verify that resolution from the actual consumer file. Use
module.createRequire with its absolute path or file URL. Compare two owned
consumer locations that resolve the same requested name to different
modules. Inspect the resolved path, then verify the selected module at the
explicit, authorized load step. See `src-node-24-create-require-owner`.

### Comparing agent workflows, skills and plugins

Use a bounded comparison when a proposed agent workflow claims better quality, efficiency or reliability and that claim drives adoption. Source inspection establishes what a candidate contains, not whether it performs better in our environment. `std-dependency-supply-chain-baseline` owns the trust/permission review before any executable trial.

1. **Freeze the comparison.** Record current workflow and candidate revision/effective configuration, representative repository base commits and tasks, acceptance criteria, permissions, environment and stopping/retry budget. Keep model/effort and available tools constant unless they are the deliberately tested variable; disclose unavoidable differences. Use isolated authorized workspaces/data with no live customer side effects.
2. **Choose discriminating tasks.** Cover the failure classes actually motivating adoption, for example a bounded defect, a permission-sensitive change or a visual flow. Do not select only tasks already tuned to the candidate. Repeated trials are useful when model variability could reverse the decision; a single trial is exploratory, not a reliability guarantee.
3. **Judge the result before its presentation.** Prefer executable acceptance checks and inspection of the actual artifacts. Include negative paths, permission/scope violations, regressions and manual/visual gates where material. A model judge is advisory, not the sole security, visual or release authority. Use independent review when `std-agent-runtime-routing` requires it.
4. **Measure total work to acceptance.** Record success/failure, defects, retries, human interventions, elapsed time and observed model/tool/resource usage where available, including review/rework. Separate provider-reported tokens/cost from static prompt estimates. Unavailable metrics are `unknown`, never zero; do not infer savings from shorter source files or token estimates alone.
5. **Conclude within the evidence.** Record all material failures and limitations alongside improvements. Choose `adopt`, `adapt`, `learn`, `reject` or `defer`, with scope, rollback and reopening trigger. One successful task does not justify portfolio-wide rollout or automatic promotion of every learned rule.

Use existing test and evidence infrastructure. This methodology does not require installing ECC, its separately linked evaluation CLI, a paid provider, a benchmark platform, background observers or scheduled trials. It does not authorize collecting personal agent histories to estimate context usage. A documentation-only synthesis can be adopted as guidance while runtime/productivity claims remain unvalidated.

## 7. Record the decision only when useful

Use `templates/external-solution-evaluation.md` when the reasoning is worth preserving.

Keep the evaluation in the consumer repository when its applicability is local.

Promote a reusable evaluation or learning into the handbook only when it can prevent meaningful repeated research across repositories. Use `gov-knowledge-promotion` rather than creating a global reference automatically.

A durable architecture/platform choice may additionally require an ADR. The evaluation provides evidence; the ADR records the internal decision. Do not make one document pretend to be both when the distinction matters.

## 8. Define review triggers

Time-based re-evaluation is not always necessary. Prefer concrete triggers where possible:

- major upstream version or license change;
- security incident/advisory affecting the decision;
- repository architecture changes;
- significant cost/usage threshold;
- candidate maintenance becoming uncertain;
- a previously missing requirement becoming important;
- migration opportunity that changes switching cost.

If the evaluation becomes a handbook artifact, also use lifecycle metadata appropriate to that artifact.

## Compact decision rule

An evaluation is ready to conclude when:

- the real problem and constraints are explicit;
- stronger internal reuse paths have been considered;
- material factual claims have adequate evidence;
- relevant fit/ownership risks are understood;
- credible alternatives have been compared;
- unresolved uncertainty is below the cost/risk threshold of the decision;
- the chosen outcome (`adopt`, `adapt`, `learn`, `reject`, `defer`) is explicit.

The goal is enough evidence to make a good reversible decision—not exhaustive research.
