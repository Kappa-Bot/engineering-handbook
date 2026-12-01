---
id: pb-production-readiness-review
kind: playbook
status: active
owner: engineering
version: "0.9"
applies_to:
  - production-readiness
  - production-releases
sources:
  - src-whatwg-html-img-complete-state-receipt
  - src-whatwg-dom-abort-signal-event-listener-registration
  - src-dotnet-10-channel-writer-trycomplete-fault
  - src-dotnet-10-channel-reader-completion-receipt
  - src-node-24141-event-emitter-capture-rejections
  - src-rust-std-bufread-read-until-delimiter
  - src-dotnet-10-cancellation-registration-unregister
  - src-python-312-asyncio-timeout-scope
  - src-nist-ssdf-11
  - src-openssf-secure-software-guiding-principles
  - src-opentelemetry-signals
  - src-ecc
last_verified: 2026-11-05
review_due: 2027-02-05
---

# Production Readiness Review

Use before a first production launch or a change that materially alters production risk. Keep the review proportional; a small low-risk site does not need a microservices/SRE launch checklist.

## 1. Capability truth

Confirm which capabilities are actually production-real:

- persistence;
- auth/authz;
- external integrations;
- billing/delivery;
- migrations;
- PWA/offline if claimed.

Remove or clearly isolate demo/mock fallbacks.

## 2. Security boundaries

Review:

- privileged credentials;
- authorization at protected operations;
- environment secret scope;
- abuse/replay/idempotency where relevant;
- negative-path security evidence.

## 3. Data and migrations

Confirm:

- Production cannot be reset/seeded by ordinary setup;
- migrations target the intended environment;
- backup/recovery implications are understood;
- destructive/history-sensitive changes have a deliberate path.

## 4. Release provenance

Know the exact build/commit and target environment.

Separate:

- source checks;
- deployment result;
- migration result;
- post-deploy smoke;
- physical/native/manual checks.

## 5. Runtime operability

When a browser readiness check uses `HTMLImageElement.complete`, verify the actual image load or error and any decoded dimensions the surface needs. Both a decoded image and a broken image can be complete, so exercise each terminal result in the receiving interface. See `src-whatwg-html-img-complete-state-receipt`.

When a browser interaction uses an abort signal to manage an event listener, verify a real action before and after the abort. Include a signal already aborted at registration and a separate ordinary listener that should continue to receive the action. See `src-whatwg-dom-abort-signal-event-listener-registration`.

When a .NET channel reports a terminal writer failure, verify admitted buffered values and the actual reader completion receipt separately. Include a rejected later write, the observed terminal failure after the expected drain, and a successful completion control. See `src-dotnet-10-channel-writer-trycomplete-fault` and `src-dotnet-10-channel-reader-completion-receipt`.

For a Node.js EventEmitter deliberately configured with `captureRejections`, confirm the actual receiver for a rejected asynchronous listener and the ordinary successful listener path. The truthy return from `emit()` reports listener presence. Verify the rejection receiver and any successful downstream outcome separately. See `src-node-24141-event-emitter-capture-rejections`.

For a Rust record reader using `BufRead::read_until`, verify the bytes newly
appended on each call and the payload handed to the next consumer. A found
delimiter is included, and reusing a buffer preserves its earlier bytes.
Exercise adjacent delimiters, an unterminated final record and a subsequent
EOF read with a nonempty buffer.
See `src-rust-std-bufread-read-until-delimiter`.

Answer:

- how will we know the important product path is broken?
- where will useful diagnostic evidence appear?
- which build/environment is running?
- what is the first recovery action?

Add logs/metrics/traces/synthetics only where they answer those questions.

When an existing Python runtime path uses asyncio.timeout, exercise its
expired scope and an independent cancellation of the calling task. Observe
cleanup inside the scope and the exception caught by its caller. The scope
converts its own cancellation to TimeoutError outside the context. Preserve
the existing disposition for external cancellation and verify a completing
control on the same path. See `src-python-312-asyncio-timeout-scope`.

When a .NET shutdown path needs a registered callback to finish, record both
the `Unregister` result and the callback's completion. A callback already
executing can continue after `Unregister` returns false. Compare successful
removal before cancellation with a callback held at a known step. Release the
held callback and verify its final effect before reporting quiescence.
See `src-dotnet-10-cancellation-registration-unregister`.

## 6. Dependency/supply-chain review

For privileged workflows and critical dependencies:

- confirm lock/resolution discipline;
- review unsupported/high-risk dependencies;
- pin third-party Actions/workflows immutably where appropriate;
- minimize workflow permissions/secrets;
- consider SBOM/provenance/signing only where distribution/risk warrants.

## 7. API/compatibility review

If independent consumers exist, confirm contract/version/deprecation expectations and whether formal OpenAPI/contract tests would reduce real risk.

## 8. Performance

For performance-sensitive user journeys, compare against a representative baseline or repo-specific budget. Do not create arbitrary launch-blocking numbers without a measurement contract.

## 9. Final readiness record

Report only meaningful outcomes:

```text
passed
failed
not run
blocked
not applicable
```

Include material residual risk and manual/provider/device assumptions.

Make the final release decision explicit and scope it to the tested commit/environment. Distinguish a passing local gate from acceptance in the actual target. Each unresolved material blocker needs a concrete next action/owner; unavailable credentials, provider access or device evidence remain unknown/blocked, not silently passed. The decision is blocked while a required gate is unmet unless the existing authority explicitly permits and records a scoped exception.

Do not substitute a weighted readiness score, checklist completion percentage or a model's confidence for this decision. Use the evidence ledger in `pb-quality-release-review`; do not create another parallel reporting system.

A polished launch checklist is not evidence. Executed, attributable checks are.
