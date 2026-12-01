---
id: pat-observability-signals
kind: pattern
status: active
owner: engineering
version: "0.21"
applies_to:
  - production-applications
  - services
sources:
  - src-python-312-decimal-quantize
  - src-ecma402-number-sign-display
  - src-dotnet-10-captured-exception-stack-dispatch
  - src-python-312-counter-zero-counts
  - src-whatwg-html-input-commit-events
  - src-whatwg-dom-event-is-trusted
  - src-node-2414-serverresponse-finish
  - src-python-pep567-contextvar-token-owner
  - src-opentelemetry-signals
  - src-rfc-5545-calendar-recurrence
  - src-opentelemetry-semantic-conventions
  - src-python-312-queue-logging
  - src-python-312-mock-mutable-call-arguments
  - src-python-312-logrecord-filter-replacement
  - src-node-2414-async-local-enter-with
  - src-python-312-asyncio-thread-context
  - src-dotnet-10-stringbuilder-getchunks
  - src-dotnet-10-text-encoder
  - src-rust-195-scoped-thread-panic
  - src-whatwg-dom-mutation-observer-record-queue
  - src-w3c-user-timing-mark-selection
  - src-node-24-process-memory-and-peak-rss
  - src-node-24-writable-write-backpressure
  - src-dotnet-bounded-channel-full-modes
  - src-dotnet-10-bounded-channel-trywrite
last_verified: 2026-11-30
review_due: 2027-02-15
---

# Observability Signals by Diagnostic Question

## Intent

Select the smallest telemetry set that lets operators understand important failures and user impact.

## Start with questions

Examples:

- Why did this request fail?
- Is error rate increasing?
- Which external dependency is slow?
- Is the user's critical journey reachable?
- Is scheduled/background work progressing?
- Which build introduced the regression?

Then choose signals.

## Signal guide

When an existing Python report fixes the scale of a Decimal with quantize, verify the exact value and the context signals at the receiver. Exercise exact and rounded controls and a coefficient that exceeds the selected precision after quantization. Verify the configured trap or the explicitly handled invalid result. See `src-python-312-decimal-quantize`.

When a report uses Intl.NumberFormat signDisplay, test native negative zero and a small negative value that rounds to zero. Read the returned sign and magnitude parts under the configured modes. Verify a nonzero signed control and keep the input value available for decisions that use its underlying sign. See `src-ecma402-number-sign-display`.

### Logs / error events

Best for discrete failures and diagnostic detail.

Prefer structured fields for stable dimensions such as environment, release/build, operation and safe correlation IDs.

Do not log secrets, authorization tokens or unnecessary sensitive payloads.

When an existing Python service sends structured logs through
`QueueHandler` and `QueueListener`, send an ordinary event and a synthetic
failure through the configured handlers. After the listener processes them,
read the destination events. The default `QueueHandler.prepare()` formats
the message and sets `args`, `exc_info` and `exc_text` to `None` on the
queued record. A rendered exception can therefore be visible even when
the consumer lacks a separate error field. If the consumer relies on a
permitted error type or code, check its field name, type and value in the
destination event. See `src-python-312-queue-logging`.

When an existing Python 3.12 logger uses a handler filter to select or
change fields for one destination, read the emitted events from sibling
handlers as well. A filter that returns a replacement `LogRecord` can
change one handler's output. Mutating the original record can change what
a later handler emits. Compare handler order, a replacement at the logger
boundary and the allowed fields at each destination. Use synthetic values
for this check. See `src-python-312-logrecord-filter-replacement`.

When an existing Python service dispatches work that carries an ambient
`ContextVar` for telemetry, compare the context at task creation, at the
`asyncio.to_thread()` call and when its coroutine runs. Read the value at the
actual worker and at the diagnostic receiver. `to_thread()` propagates a
context, and an awaited coroutine can start after its caller changed a
value. If the service uses an executor directly, exercise any explicit
context copy and the same worker's next job. Use fixture labels to check
isolation. See `src-python-312-asyncio-thread-context`.

When an existing Python diagnostic scope restores a `ContextVar` using
a token, exercise restoration on the variable and context that issued
it. A different variable or context rejects the token. A successful
reset consumes it. Read the prior diagnostic value after that reset,
then check that any copied context used by the receiver keeps its own
captured value. Exercise a second reset and use synthetic labels.
See `src-python-pep567-contextvar-token-owner`.

When an existing Node.js listener sets diagnostic context with
`AsyncLocalStorage.enterWith()`, observe the later listeners of the same
event. The store can persist for the rest of the synchronous dispatch.
Compare a scoped `run()` when only the listener should change the store.
Read the context in work scheduled within that listener, in the next
listener and after dispatch. Use synthetic values for these checks.
See `src-node-2414-async-local-enter-with`.

When existing browser diagnostics rely on the last `MutationObserver`
records during teardown, change a fixture and tear it down in the same task.
`disconnect()` clears pending records. Where the contract requires those
records, process `takeRecords()` before disconnecting. Compare the ordered
records at the diagnostic consumer with normal callback delivery. Check
that neither path double-counts a record and that the fixture has the same
final state. See `src-whatwg-dom-mutation-observer-record-queue`.

When an existing Rust `thread::scope` groups workers that can unwind,
record the scope outcome and what each worker actually delivered. An
unhandled panic from an automatically joined worker makes the scope panic.
Sibling work can already have completed at that boundary. Exercise an
explicit `join()` where the workflow handles the worker's panic payload,
and verify the intended error reporting and completed outcomes together.
See `src-rust-195-scoped-thread-panic`, “Panics”.

When an existing .NET diagnostic sink encodes `StringBuilder.GetChunks()`
to UTF-8, include a valid surrogate pair split across chunk boundaries.
Encoding each chunk independently can replace the unmatched halves or fail
according to the configured fallback. Retain one `Encoder` for the
logical value and flush it at completion. Compare the receiver's exact
bytes with a whole-value encoding and include a simple ASCII control.
See `src-dotnet-10-stringbuilder-getchunks` and `src-dotnet-10-text-encoder`.

When an existing Node HTTP flow records `ServerResponse` finish, associate
it with the server's handoff of the response for transmission. Pause a
controlled client reader and observe its completion separately. Compare the
body read by the client when it resumes and a connection closed before
finish. If an event promises downstream receipt, require the evidence
emitted by that receiver. See `src-node-2414-serverresponse-finish`.

### Metrics

When a metric receiver distinguishes an absent category from a reported zero, check the exact emitted keys as well as numeric counts. Python `Counter` equality treats a missing entry as zero, while a present zero can still appear in the serialized mapping. See `src-python-312-counter-zero-counts`.

Best for aggregate rates, counts, latency distributions, saturation/capacity and business-operational indicators.

Use bounded dimensions. Avoid unbounded high-cardinality labels merely because they are available.

When a .NET service reports how many items a bounded channel delivered,
test its configured full mode with distinct items. Fill the channel before
letting the reader drain it. Compare each `TryWrite` result with the item
reported by the `itemDropped` callback, when configured, and the sequence
the consumer actually reads. On a full channel, `DropWrite` can return
`true` while dropping the incoming item. `DropOldest` can return `true`
while evicting an earlier item. With `Wait`, `TryWrite` returns `false`
while the channel is full. Repeat with room available and check the
delivery metric against the consumer's count. See
`src-dotnet-bounded-channel-full-modes` and `src-dotnet-10-bounded-channel-trywrite`.

For an open Node.js `Writable` under backpressure, hold destination
completion and compare each `write()` return with the actual admitted
chunk, `drain`, and the downstream receipt. A `false` return asks the
producer to wait before sending more data. The accepted chunk can still
reach the destination. Verify its single occurrence in the received
order after the producer resumes, including a control with available
capacity. Measure durable output at its own boundary when claimed.
See `src-node-24-writable-write-backpressure`.

When a Node.js memory report covers `Buffer` payloads, sample the same
process and thread before allocation, after writing and reading a buffer of
known size, and after its owner releases it. In `process.memoryUsage()`,
`heapUsed` measures bytes in use on the V8 heap. `arrayBuffers` includes
buffer backing storage and is already counted in `external`. Record `rss`
in bytes for current resident memory and `process.resourceUsage().maxRSS`
in KiB (1,024 bytes each) for the process lifetime peak. Compare later
samples with a control that keeps its buffer reachable. The counters can
update at different times after release. See `src-node-24-process-memory-and-peak-rss`.

When an existing metric counts a committed text-field change, exercise
editing and the control's commit action separately. Compare the browser's
`input` and `change` events with the downstream count. Include a script
assignment and an explicitly dispatched event as controls. Record the
event's `isTrusted` flag as a diagnostic and read the authorized aggregate
at the receiver without sending the draft text. See
`src-whatwg-html-input-commit-events` and `src-whatwg-dom-event-is-trusted`.

### Traces

Useful when an operation crosses meaningful process/service/provider boundaries and finding where time/failure occurred is otherwise difficult.

Do not add distributed tracing to a simple single-process application if ordinary error context already answers the important questions.

### Synthetic checks

Useful for externally meaningful availability/behavior that infrastructure health cannot prove.

Keep them deterministic and safe. Prefer read-only or isolated test identities/data for production synthetics.

When a diagnostic test uses a Python `Mock` to establish which payload
values reached a receiver, check them at delivery. `call_args_list` retains
references. Reusing and mutating a payload can make two earlier calls show
the same final value on inspection. Capture the promised fields or emitted
bytes as each call arrives, mutate the fixture, and compare the two receipts
with the later mock history. Include an unchanged argument as a control.
See `src-python-312-mock-mutable-call-arguments`.

### Domain/operational signals

Some of the most useful signals are domain-specific: stale jobs, unprocessed callbacks, failed payments, invalid attendance capture, conflict rates or migration drift.

Only measure them if someone can interpret and act on them.

For an existing job scheduled daily at a fixed local time in a named time
zone, check consecutive occurrences on an ordinary day and across each
relevant UTC offset change. Record the scheduled local dates and times,
zone, offsets and corresponding UTC instants. Compare the elapsed interval
with 24 hours. If the scheduled local time is skipped or repeats, check
the handling specified by the schedule's contract. Report the outcome as
unspecified if that contract leaves it open. Verify any claimed start or
completion separately against execution evidence. For a calendar recurrence
example, see `src-rfc-5545-calendar-recurrence` sections 3.3.6 and 3.8.5.3.

## Correlation

When a .NET diagnostic handoff promises to retain an earlier failure site,
capture the exception there with `ExceptionDispatchInfo` and verify the stack
observed after `Throw` at the receiving boundary. Check the expected origin
and relay methods by name. Compare with an ordinary rethrow inside the catch
and a later throw of the exception variable.
See `src-dotnet-10-captured-exception-stack-dispatch`.

Where multiple signals exist, propagate safe correlation/release/environment context so an operator can move from an alert to relevant diagnostic evidence.

When using OpenTelemetry, follow applicable semantic conventions where stable and relevant rather than inventing incompatible names.

When an existing browser report uses named User Timing marks, start two
operations with the same start mark name before either finishes. Give
them distinct end marks. `performance.measure()` uses the most recent
matching mark for a name, so the first operation's measure can start at
the second operation's mark. Compare each labeled duration in the report
with that operation's recorded start and end. Repeat with distinct start
mark names in the fixture as a control. See `src-w3c-user-timing-mark-selection`
sections 3.1.3 and 4.1.

## Cardinality, cost and privacy

Telemetry is production data. Review retention, volume, PII and cardinality when they affect cost/privacy/operability.

More telemetry is not automatically more observable.

## Agent context contract

```json agent-context
{
  "units": [
    {
      "id": "observability-question-before-signal",
      "type": "decision-question",
      "text": "Which operational question must be answered, and what is the smallest log, metric, trace, synthetic, or domain signal that reliably answers it?",
      "source": "pat-observability-signals",
      "covers": ["availability"],
      "activate_when": ["delivery:production", "operation:integration", "operation:deployment"],
      "phase": ["planning"],
      "priority": 70
    },
    {
      "id": "observability-no-sensitive-telemetry",
      "type": "constraint",
      "text": "Do not log secrets, authorization tokens, or unnecessary sensitive payloads; treat telemetry volume, retention, PII, and cardinality as production concerns.",
      "source": "pat-observability-signals",
      "covers": ["credential"],
      "activate_when": ["risk:credential", "delivery:production"],
      "force": "must-not",
      "phase": ["implementation", "verification"],
      "priority": 94
    }
  ]
}
```
