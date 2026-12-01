---
id: ref-agent-runtime-manifest
kind: reference
status: active
owner: engineering
version: "1.7"
applies_to:
  - agentic-workflows
  - multi-agent-execution
  - codex
sources:
  - src-microsoft-powershell-76-group-object-case-receipt
  - src-microsoft-powershell-76-foreach-object-four-blocks
  - src-powershell-76-get-command-list-imported
  - src-windows-powershell-51-get-command-list-imported
  - src-powershell-76-convertto-json-enums-as-strings
  - src-python-312-contextvars-copy-and-run
  - src-powershell-51-common-error-action
  - src-powershell-76-common-error-action
  - src-openai-codex-agents
  - src-openai-codex-subagents
  - src-openai-codex-config-reference
  - src-agency-agents
last_verified: 2026-11-18
review_due: 2027-02-18
supersedes:
  - ref-owner-authorized-role-manifest
---

# Agent Runtime Manifest

Create durable routing state only when a spawned worker or long-running initiative needs recovery/provenance. Do not create manifests for trivial direct work.

## Workstream record

```yaml
schema: agent-runtime-workstream/v1
run_id: <stable id>
repository: <owner/repo>
authority_ref: <task/spec/plan or owner instruction>
delegation_authorization: <explicit user request or applicable repo/skill instruction>
base_sha: <sha>
target_branch: <branch>
agency_agents:
  upstream_revision: <observed commit/tag or NOT_OBSERVED>
  reconciliation_state: <CURRENT | OUTDATED | MODIFIED | UNAVAILABLE | NOT_CHECKED>
routing:
  decision_uncertainty: low | medium | high
  dependency_breadth: local | repository | cross-system
  impact: low | medium | high | critical
  verification_strength: strong | partial | weak
  context_transfer_cost: low | medium | high
  cheap_implementer_eligible: true | false
runtime_client: <Codex CLI | app | IDE | Responses API | Agents API | other>
runtime_version: <observed version or NOT_OBSERVED>
workers: []
sensitive_authority:
  paid_actions: false
  provider_resource_creation: false
  destructive_external_actions: false
verification:
  required: []
  passed: []
  failed: []
  not_run: []
next_action: <exact action>
updated_at: <ISO-8601>
```

## Worker record

When a worker uses PowerShell command discovery as a capability receipt, distinguish a discoverable module command from one imported into the current session. Compare Get-Command with ListImported under a documented lookup shape and verify an actual owned command result after the intended loading step. See `src-powershell-76-get-command-list-imported` and `src-windows-powershell-51-get-command-list-imported`.

```yaml
worker_id: <stable id>
generation: 1
specialist:
  slug: <Agency Agents slug>
  name: <display name>
  upstream_revision: <commit/tag>
native_codex_agent_type: <installed type/name or N/A>
native_custom_agent_file: <path or N/A>
native_custom_agent_model_effort_override: <present | absent | NOT_OBSERVED>
mission: <one cohesive responsibility>
routing_reason:
  - <material reason>
requested_model: <resolved model/preset>
requested_reasoning_effort: low | medium | high | xhigh | max | <client-specific supported value>
actual_model: <observed value or NOT_OBSERVED>
actual_reasoning_effort: <observed value or NOT_OBSERVED>
fallback_reason: <why a model/effort was changed, or N/A>
scope:
  writable_paths: []
  read_only_paths: []
  forbidden_paths: []
acceptance: []
verification:
  required: []
  passed: []
  failed: []
  not_run: []
independent_review_required: true | false
accepted_commits: []
findings:
  critical: []
  important: []
  minor: []
blockers: []
next_action: <exact action>
```

When a PowerShell worker reports a non-terminating error, distinguish the
error stream its caller received from the history in that host.
`SilentlyContinue` can retain the record in `$Error` while suppressing its
delivery. `Ignore` can suppress both. Compare the two with `Continue` using
an owned error and a following action. Record the edition and the result of
that action in the worker handoff.
See `src-powershell-51-common-error-action` and `src-powershell-76-common-error-action`.

When a Python harness copies its execution context for a worker, verify the
actual bindings before and after the callback. Distinguish rebinding inside
the copied context from changing a mutable value held by both contexts.
Scope any isolation claim to the values observed. See
`src-python-312-contextvars-copy-and-run`.

## Dispatch template

When a PowerShell 7 worker returns groups in a hashtable and case is meaningful, verify the consumer's actual lookup for two keys that differ only by case. Include the ordinary grouped behavior and a separate unchanged key. See `src-microsoft-powershell-76-group-object-case-receipt`.

When a worker receipt uses multiple positional PowerShell `ForEach-Object` script blocks, verify the actual begin, per-item, and end output. Compare the receiver with explicit named blocks if the first or last script block could otherwise be mistaken for per-item work. See `src-microsoft-powershell-76-foreach-object-four-blocks`.

When serializing PowerShell enum values as part of an agent receipt, verify the type and value parsed by the actual JSON receiver. Use the supported PowerShell edition and the selected representation explicitly if the contract distinguishes names from numbers. Include an ordinary string and numeric field as controls. See `src-powershell-76-convertto-json-enums-as-strings`.

```text
Delegation authority: <explicit authorization reference>.
Native agent: <installed Codex type / N/A>, custom TOML overrides checked.
Specialist: <Agency Agent slug/name> @ <upstream revision> when used.
Outcome: <bounded outcome>.
Authority: <paths/SHAs>.
Frozen decisions: <what must not be redesigned>.
Open decisions: <only decisions this worker owns>.
Writable: <paths>.
Forbidden: <paths/actions>.
Acceptance: <criteria>.
Verification: <commands/evidence>.
Requested runtime: <model> / <reasoning effort>.
Routing reason: <short material reasons>.
Return: commits/diff, verification, findings/blockers, next exact action. No progress chatter.
```

Do not store hidden chain-of-thought, secrets, copied handbooks or large logs in the manifest.
