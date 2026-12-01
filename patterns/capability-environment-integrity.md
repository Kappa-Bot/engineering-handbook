---
id: pat-capability-environment-integrity
kind: pattern
status: active
owner: engineering
version: "0.3"
applies_to:
  - multi-environment-repositories
  - demos
  - production-applications
sources:
  - src-dotnet-jsonserializer-options-first-use
  - src-python-312-typing-runtime-protocol
  - src-nist-ssdf-11
  - src-github-deployment-environments
last_verified: 2026-08-15
review_due: 2027-02-15
---

# Capability and Environment Integrity

## Intent

Allow demos, mocks, previews and staged rollouts without allowing them to impersonate production capability.

## Capability matrix

For non-trivial repositories, keep an explicit mental or documented matrix:

| Capability | Local | Demo/Preview | QA | Production |
|---|---|---|---|---|
| persistence | ? | ? | ? | ? |
| authentication | ? | ? | ? | ? |
| authorization | ? | ? | ? | ? |
| external delivery | ? | ? | ? | ? |
| billing | ? | ? | ? | ? |
| migrations | ? | ? | ? | ? |
| offline behavior | ? | ? | ? | ? |
| observability | ? | ? | ? | ? |

Only document rows that matter.

## Promotion path

When two environments require different .NET JSON settings, serialize a
representative value through each configured receiver and inspect the
resulting property names. A `JsonSerializerOptions` instance becomes read-only
after its first use for serialization. If the second receiver uses a copy,
configure it before use and recheck the first receiver's output.
See `src-dotnet-jsonserializer-options-first-use`.

When a Python capability check uses a `runtime_checkable` protocol, exercise the required operation before treating the dependency as usable. Runtime structural checks establish required attribute presence. Verify a representative call with the arguments and result the capability actually requires. See `src-python-312-typing-runtime-protocol`.

A capability often evolves through:

```text
contract/scaffold
→ local/mock implementation
→ real non-production integration
→ production integration
→ hardened/operated capability
```

Do not skip evidence between stages by renaming the capability.

## Safe demo pattern

A high-quality demo MAY combine:

- mock/local domain data;
- real UI workflows;
- selected real security boundaries;
- visible demo indicators;
- explicit non-production URLs/configuration.

Make the cheap/high-value real boundary real when doing so materially reduces misleading behavior. Keep expensive/deferred systems mocked when the mock is honest.

## Production rules

Production MUST NOT:

- auto-enable demo mode when a backend fails;
- seed/reset durable data through normal release paths;
- use placeholder credentials/tokens;
- silently downgrade authorization to UI hiding;
- treat Preview secrets/config as inherited Production configuration.

See `pol-truthful-engineering`.
