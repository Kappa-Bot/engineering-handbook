---
id: ref-melodiq-cognition
kind: reference
status: active
owner: engineering
version: "1.0"
applies_to: [engineering-handbook, agent-tooling, knowledge-management, business-operations]
sources: []
last_verified: 2026-12-02
review_due: 2027-03-01
---

# MelodIQ Cognition

Cognition adds explicit decision and coordination operations to the existing Mindset runtime. The Handbook and product repositories provide Knowledge. Memory provides authorized bitemporal evidence and paths. Core owns private business state, current permissions, assignments, missions, receipts and the application of effects. The owner approves consequential decisions.

| Intent | Operation | Evidence and output |
| --- | --- | --- |
| Recover a decision, requirement or discarded experiment | `recall` | Exact source ID, scoped excerpt, revision, owner and validity |
| Identify dependencies and impacts | `impact` | Bounded path or graph with evidence for each edge |
| Justify a choice or model a change | `reason`, `simulate` | Constraint checks, comparable alternatives, assumptions, gaps and qualified inferences |
| Sequence initiatives | `prioritize` | Objectives, resource conflicts, evidence-backed phases and proposed dependency waves |
| Review engineering, quality or business risk | `assess` | Findings and coverage for the requested controls |
| Capture or review an experience | `learn` | Evidence-bound candidate, retention, transfer conditions and owner review |
| Prepare a scoped operation | `prepare` | A2 proposal and missing preconditions |

Use the existing `context` and `search` commands to determine applicable Knowledge or resolve an open question. Run the identified Cognition operation on demand. A lookup needs only the requested sources. [Knowledge and Memory](melodiq-memory.md)

## Local exchange contract

The `cognition --contract all` entry returns the versioned public operation inventory. Use `cognition --request PATH --db PATH` from the existing Python runtime. The database is the authorized Memory projection. Each receipt attachment uses `--receipts PATH --receipts-sha256 DIGEST` with a digest obtained from the authority who verified the receipt. The file pins content and the adapter matches exact evidence ID, owner source and revision. The application environment owns receipt authentication. The same operations are callable through `cognition_cli.evaluate`.

```json
{
  "schema": "melodiq-cognition/request/v1",
  "id": "review-an-existing-decision",
  "operation": "recall",
  "sources": [{"id": "ref-melodiq-memory"}],
  "payload": {},
  "budget": {"bytes": 4096, "ms": 1000}
}
```

An evidence reference may pin `revision`, `as_of` and `known_at`. An `alias` lets one request refer to the same ID at different times. Explicit historical reads keep their time scope. A withdrawn or unauthorized source becomes unavailable under the owner's retention and access rules. Results report unresolved sources, contradiction and coverage. Budget exhaustion returns an abstention without a decision whose proof was truncated. Store private work and operator-selected receipts in their authorized environment.

`impact` takes `subject` and optionally `target`, `direction`, `depth` and `relations`. The two endpoints and the intervening edges must be visible. Use depth at most four. The request input is limited to 32 KiB and 24 source references. The default response budget is 12 KiB, configurable up to 32 KiB.

## Reasoning and Executive

`reason` and `simulate` take a `problem`, an `objective` and `alternatives`. Each alternative supplies an ID, a label and evidence references. Add `required_rules`, wanted evidence under `needs` and per-alternative `checks` with a rule reference, fact reference and expected value. A required check is bound to the owner's `required_condition` record with `equals` and allowed `facts`. A citation alone leaves the condition unbound. A current contradiction, missing required check or missing material evidence blocks a recommendation. A violated hard check excludes the option before ordering. Criteria declare min or max and link to measurements through `metrics`. The default Pareto frontier keeps incomparable choices visible. Explicit weighting needs a current owner approval bound to the exact criteria, weights and version.

Use `assumptions` and the declared impact fields to record benefits, costs, risks, dependencies, side effects, reversibility, invalidation and success criteria. Typed `inferences` attach hypotheses to premises. An analogy needs transfer conditions and local verification. Dependency and association stay distinct from causality. A causal claim needs an exact observed controlled comparison from an authorized receipt. Simulation never calls the owner execution adapter.

`prioritize` takes `goals`, `initiatives` and `capacity`. Each goal includes an owner reference, outcome and indicator. Initiatives reference observed phase, evidence, dependency IDs and resource measures. Owner constraints gate selection before resource allocation. Decimal resource quantities retain their exact units. Cycles, incompatible goals, missing dependencies and capacity conflicts remain visible. Suggested waves are proposals and Core keeps the authoritative work state.

## Guardian and Learning

Guardian evaluates receipts against the exact subject, scope, revision, environment, method and coverage. For performance it compares a measured value and sample count with a verified owner threshold in the same unit. For defensive security and quality it evaluates the explicitly measured control. The absence of a finding only covers the requested checks. Keep exceptions current, scoped and traceable. Subjective design review and legal interpretation stay with their respective owners. [Engineering quality audit](../playbooks/engineering-quality-audit.md)

Learning prepares a digest-bound candidate with sources, applicable context, transfer conditions and expiry. `learn` uses `operation: propose` or `operation: review` within its payload. The review rechecks the input pins, owner's withdrawal, contradictory sources and independent corroboration against the candidate digest. An inhibitory observation can preserve a discarded approach and its original cause. Improving a retrieval route requires a measured comparison with the same coverage. Successful evaluation leaves a candidate for owner review under the established promotion path. [Knowledge promotion](../governance/knowledge-promotion.md)

## Runtime and autonomy

| Level | Execution boundary |
| --- | --- |
| A0 | Read and explain selected evidence |
| A1 | Analyze, simulate, prioritize or evaluate selected checks |
| A2 | Prepare a plan or learning candidate for review |
| A3 | Apply one concretely authorized existing operation through the owner |
| A4 | Accept only a current, explicit owner delegation for that operation, scope, duration and budget |

The public CLI and Bridge expose A0–A2. `cognition_runtime.execute_staged_draft` has an authenticated `OwnerSession` port for an existing Core staged internal draft. It binds actor, tenant, selected scope, Core environment, exact plan version, preview digest and native idempotency key. A3 or A4 admission comes from that session, with source checks, revocation, pause, one effect and zero incremental cost. The port verifies matching admission again before dispatch. Planning output and evidence captured in Memory cannot grant authorization.

The host validates the MCP session and returns the inner structured Core result from `invoke`. It normalizes transport failures to `OSError` or `TimeoutError` and keeps credentials and receipt storage at the owner boundary.

Read `platform.sales_assistant_read/get_action`. A staged document plan has operation `stage_document_draft`. The action applies `platform.sales_assistant_action/save_internal_draft` in `from_stage` mode. Core revalidates the plan and source versions and commits through its own idempotency boundary. The port checks the observed document and receipt. After a timeout, resume with the same intent and `resume=True`. This path reads and reconciles. If a committed plan is visible but the original receipt is absent, the result records the verified resource and receipt availability separately. Core or the authenticated host can supply a prior receipt by the exact binding.

For Memory–Core federation, use the existing request-bound `memory_federation.read_references` with `explain_context`. The authenticated client must advertise the exact read capability and revalidate the selected scope. The adapter returns authorized references and the provider correlation ID when present. Credentials, operational data and live scopes stay with their owners. Discovery or policy checks never activate A4.
