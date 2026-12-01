---
id: std-production-operability-baseline
kind: standard
status: active
owner: engineering
version: "0.28"
applies_to:
  - production-applications
  - production-services
sources:
  - src-ecma262-map-foreach-loop-receipt
  - src-ecma262-error-iserror-cross-realm
  - src-sqlite-pragma-table-list-strict-rowid
  - src-sqlite-total-changes-connection-scope
  - src-sqlite-quote-text-with-nul
  - src-python-312-bounded-semaphore-release
  - src-ecma262-promise-allsettled-receipts
  - src-node-2414-fs-dir-iterator-close
  - src-nist-ssdf-11
  - src-opentelemetry-signals
  - src-opentelemetry-semantic-conventions
  - src-rfc-9110
  - src-rfc-6585
  - src-w3c-high-resolution-time
  - src-nodejs-24-http-close
  - src-rust-195-syncsender-send
  - src-rust-195-syncsender-try-send
  - src-python-312-asyncio-wait-results
  - src-python-312-logging-memoryhandler-delivery
  - src-python-312-asyncio-queue-completion
  - src-dotnet-10-blockingcollection-complete-adding
  - src-dotnet-10-blockingcollection-is-completed
  - src-dotnet-10-cancellation-source-dispose
  - src-dotnet-10-cancellation-source-tryreset
  - src-dotnet-10-cancellation-source-cancel
  - src-node-24-timer-reference
  - src-nist-contingency-planning
  - src-aws-backup-recovery-validation
  - src-sqlite-wal-persistent-state
  - src-sqlite-wal-checkpoint
  - src-sqlite-online-backup
  - src-sqlite-online-backup-step-finish
  - src-python-312-sqlite-backup-progress
  - src-sqlite-pragma-integrity-checks
  - src-sqlite-pragma-table-xinfo
  - src-sqlite-generated-columns
last_verified: 2026-11-21
review_due: 2027-02-19
---

# Production Operability Baseline

## Purpose

Define the minimum ability to understand, operate and recover a production product without forcing every repository into enterprise SRE ceremony or a particular observability vendor.

The required depth is proportional to consequence, usage and operational complexity.

## 1. Runtime truth is separate from build truth

A successful build or CI run does not prove the deployed product is healthy.

An audit of Production is an observation task, not a deployment or permission to mutate it. Keep runtime/version/health evidence relevant without marking a read-only inspection as a production effect. A separately authorized deployment in the same request remains a separate action with its release gates.

Production-relevant systems SHOULD have an environment-appropriate way to answer:

- what version/build is running;
- whether the critical surface is reachable/healthy enough for its purpose;
- whether material failures are occurring;
- where an operator can find useful diagnostic context;
- what recovery/escalation action exists.

## 2. Select observability signals by question

Logs, metrics, traces, synthetic checks, domain events and profiles are tools, not mandatory badges.

Choose a signal because it answers an operational question. Do not collect every signal merely because a platform supports it.

Examples:

- errors/logs: what failed and with which safe context?
- metrics: is a quantity/rate/latency changing?
- traces: where did a request/operation spend time across boundaries?
- synthetics: can an externally important journey/surface still work?
- domain health: is the product producing valid business outcomes?

Use `pat-observability-signals`.

## 3. Observability must be actionable and safe

When an owned JavaScript `Map.forEach` callback can change the map, verify the actual entries delivered during that pass. Include deletion of an unvisited entry, addition of a new entry and a mutation-free pass as a control. See `src-ecma262-map-foreach-loop-receipt`.

When a JavaScript diagnostic receiver accepts Error objects from another realm, verify its classification on an actual cross-realm Error, a local Error, and an ordinary object with similar fields. Where the supported runtime supplies `Error.isError`, check its result separately from `instanceof`. See `src-ecma262-error-iserror-cross-realm`.

Operational telemetry SHOULD contain enough stable context to correlate failures without leaking secrets or unnecessary personal data.

Secrets, bearer credentials and sensitive payloads MUST NOT be intentionally logged.

High-volume telemetry SHOULD be bounded by diagnostic value, cost and privacy.

If OpenTelemetry is used, prefer applicable stable semantic conventions instead of inventing incompatible naming where practical. OpenTelemetry itself is NOT required by this Standard.

When a Python service uses `logging.handlers.MemoryHandler` to buffer
operational records, check delivery at its configured target. Reaching
capacity or receiving a record at or above `flushLevel` flushes the buffered
records, including the triggering one. Exercise both paths and inspect the
target before and after closing with a partial buffer. With `flushOnClose`
disabled, closing can leave those records undelivered. Include an explicit
flush as a control. See `src-python-312-logging-memoryhandler-delivery`.

## 4. User-impact and system health are different

A process being up does not necessarily mean the product works.

For important products, include at least one signal tied to externally meaningful behavior when infrastructure health alone can miss user-impacting failure.

Examples include signed/authenticated smoke, synthetic checkout/check-in, successful provider callback, data freshness or queue progress.

Do not create synthetic actions that mutate real production business state unless the workflow safely isolates/reverses them.

## 5. Reporting semantics remain truthful

When stored SQLite text may contain U+0000 and exact content matters, verify the bytes or typed value received. SQLite quote() can render the prefix before that character. Compare the quoted representation with the exact stored bytes and an ordinary text control. See `src-sqlite-quote-text-with-nul`.

Operational/product reports MUST distinguish unknown, unavailable, excluded or partial data from a meaningful zero when that distinction changes interpretation.

Do not manufacture a metric to fill a dashboard.

Metrics and alerts SHOULD exist because they influence diagnosis, product decisions or response—not because an observability stack offers a widget.

## 6. Recovery is part of readiness

When a restored SQLite consumer depends on STRICT or WITHOUT ROWID, check the actual table_list flags as well as object names. Verify the intended schema and one affected read or write using the restored database. Include ordinary tables or views as applicable controls. See `src-sqlite-pragma-table-list-strict-rowid`.

For material production risks, know the practical recovery mechanism:

- retry/replay;
- rollback;
- forward-fix;
- credential rotation;
- migration repair;
- restore/reconciliation;
- feature disable/degradation;
- operator runbook.

Not every application needs a formal incident-management program. High-consequence operations do need recoverable procedures that are more concrete than “fix it manually”.

External integrations SHOULD define failure/recovery at the call and consumer boundary even when the task does not include a deployment: bounded timeouts/retries, duplicate/replay handling where effects matter, safe diagnostics and an explicit distinction between accepted and completed work. Reuse the actual local contract rather than inventing universal retry counts. A browser error, queued job or provider failure must not be reported as successful persistence; a read-only review identifies missing behavior without exercising live effects.

When an existing Python worker drains an `asyncio.Queue` on shutdown,
interrupt a worker after it receives an item and before it records an
outcome. Observe the queue size, pending `join()` and delivered results
separately. An empty queue can have unfinished work because `join()`
waits for the acknowledgements made through `task_done()`. Exercise the
worker's retry or terminal-failure policy and check the recorded outcome
as well as the queue drain. The counter covers the queue as a whole.
Compare it with the outcomes recorded for each item. After all items are
accounted for, verify the error from one additional acknowledgement. See
`src-python-312-asyncio-queue-completion`.

When an existing Python worker uses `asyncio.wait()` with
`FIRST_EXCEPTION`, hold a sibling task while another raises. Read both
the `done` and `pending` sets and the failed task's exception. Verify the
eventual result or explicit teardown of each pending task according to
its owner. On timeout, `wait()` returns the remaining pending tasks for
their owner to manage. Include a no-exception control, where
`FIRST_EXCEPTION` waits for all tasks.
See `src-python-312-asyncio-wait-results`.

When an existing Rust worker uses `sync_channel`, distinguish sender
admission, receiver delivery and the effect the worker promises. A
successful blocking `send()` on a zero-capacity channel pairs with a
receive, while a buffered channel can accept the value before it is read.
Exercise `try_send()` with a full channel and a disconnected receiver.
Check the returned value and verify actual worker completion separately.
See `src-rust-195-syncsender-send` and `src-rust-195-syncsender-try-send`.

For an existing HTTP service with a graceful shutdown contract, hold one
accepted request in an isolated fixture and start the supported stop path.
Attempt one new connection at the boundary the contract covers. Record its
outcome, the accepted client's response outcome and listener completion
separately. In Node.js HTTP, `server.close()` stops new connections while
active requests can finish. Observe the close callback and any promised
process exit separately. Check the configured shutdown deadline and recovery
outcome when those are in scope. Verify any promised durable work at its
own boundary. See `src-nodejs-24-http-close`.

When a .NET shutdown path relies on synchronous cancellation callbacks,
register callbacks with distinct observable effects and make one throw in a
fixture. Record the order, the effects that completed and the exception the
caller received. `Cancel(false)` runs the registered callbacks in reverse
registration order and collects their failures in an `AggregateException`.
`Cancel(true)` propagates the first callback exception and skips the remaining
callbacks. `IsCancellationRequested` can be true in both cases. Check the
expected effects again with all callbacks succeeding. See
`src-dotnet-10-cancellation-source-cancel`, `Cancel(Boolean)` remarks.

When an existing .NET shutdown path uses a `CancellationTokenSource` to
stop work, hold a consumer that observes the token and exercise the
supported stop path. Check the cancellation request and the consumer's final
outcome before treating the work as stopped. `Dispose()` releases the source
without requesting cancellation. Compare disposal alone with an explicit
`Cancel()` while the source is active, followed by disposal. Record consumer
completion separately if the shutdown contract allows it. See
`src-dotnet-10-cancellation-source-dispose` and
`src-dotnet-10-cancellation-source-cancel`.

When an existing .NET owner reuses a `CancellationTokenSource` through
`TryReset()`, verify the documented sole-owner boundary after the original
operation has completed and when no other caller will try to cancel it.
After a successful reset, check the previously issued token and callback
receipts during cancellation of the reused source. Old registrations are
removed, and an earlier token still observes that source's state. Compare
with separate sources when operations require independent cancellation.
Include an already-cancelled source as a control.
See `src-dotnet-10-cancellation-source-tryreset`.

For an HTTP client already authorized to retry the operation safely, check how it handles a 503 or 429 response carrying `Retry-After`. With a fixed clock, verify that an HTTP-date and an equivalent nonnegative integer delay in seconds from receipt give the same earliest retry time. Preserve the caller's backoff and attempt limit. If the requested wait would reach or exceed the caller's deadline, stop and return the outcome defined by its recovery policy. Otherwise, bound any next attempt by the time remaining after the wait. An absent or invalid field leaves the caller's bounded retry policy in effect. [RFC 9110 §10.2.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.3) and [RFC 6585 §4](https://www.rfc-editor.org/rfc/rfc6585.html#section-4).

When the caller sets an elapsed-time deadline for a retry series, test
forward and backward wall-clock jumps after receipt. For an HTTP-date
fixture, establish the wait using a known wall time at receipt. Advance
one monotonic test clock through the wait and check the budget remaining
at the proposed start against the series' original deadline. Include a
late wake-up at or after the deadline, when no attempt remains eligible.
Verify that moving only the wall clock neither ends the budget early
nor extends it, and that the existing backoff and attempt limit still
apply. See `src-w3c-high-resolution-time` section 6.

When a short-lived Node.js process uses a timer to finish a promised
retry or report, let the process exit naturally in an isolated fixture.
Record the timer's reference state and the process exit status, then check the
promised effect from outside the process. An unreferenced timer can
remain pending when the process exits successfully. Compare a run with
no other work keeping the loop alive with one where another referenced
handle allows the callback to run. See `src-node-24-timer-reference`.

For an external job, HTTP `202 Accepted` records acceptance for processing. RFC 9110 recommends that the response describe the current state and point to or embed a status monitor. To verify completion, match the operation to the observed downstream result using the service's documented evidence. Record a confirmed terminal failure as failed. If the available evidence ends at acceptance, pending work or an inaccessible monitor, keep the last known state, mark completion unverified and identify any documented reconciliation path. [RFC 9110 §15.3.3](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3.3) and [consumer evidence](../playbooks/engineering-change.md#composition-and-consumer-evidence).

When an existing Node.js consumer traverses an `fs.Dir` with `for
await...of`, verify handle closure on normal exhaustion and an early exit.
Check the post-close operation and capture its error code. Reopen a
directory handle if another consumer needs traversal and verify the reopened
inventory. A collected entry and the handle that delivered it have separate
lifetimes. See `src-node-2414-fs-dir-iterator-close`.

When a service closes a .NET `BlockingCollection<T>`, distinguish the
end of adding, an empty collection and completed consumer work.
`CompleteAdding()` closes admission. `IsCompleted` becomes true once
adding has ended and the collection is empty, which can occur as the
consumer takes its last item. Verify the last item's promised result at
the consumer. Exercise a closed empty collection and a last item taken
without acknowledgement.
See `src-dotnet-10-blockingcollection-complete-adding` and
`src-dotnet-10-blockingcollection-is-completed`.

## 7. Data durability

When an existing SQLite health check reports total_changes, confirm actual stored rows separately from its connection counter. Exercise a rolled-back write and an independently committed write on a second connection in an owned fixture. Read the resulting rows through an intended consumer before treating a count as completion evidence. See `src-sqlite-total-changes-connection-scope`.

When loss of durable data would be materially harmful, the product SHOULD have a provider-appropriate backup/restore or recovery strategy and enough knowledge to verify that the strategy is usable.

Do not claim recoverability solely because a provider markets backups; understand the configured product/tier and restore path relevant to the application.

When reviewing database backup recoverability, identify the backup configured for the application and the restore path available for its actual service or tier. Record separately what a previously authorized restore demonstrated, including the target, outcome and durable records checked. If that evidence is unavailable, report recoverability as unverified. Changing backup configuration or running a restore requires separate authority.

If a restore report claims a recovery point objective (RPO) or recovery time objective (RTO), identify the workload and target for each claim. For RPO, compare the agreed disruption or exercise cut point with the point through which recovered data were verified against source records. For RTO, measure from the defined start until the in-scope workload meets its usability check. A backup label or provider job finish time alone leaves the corresponding objective unverified, as does evidence from a different workload or exercise. Compare each supported interval with its target. Where no objective was set, report the observations without a verdict. [NIST contingency planning](https://csrc.nist.gov/pubs/sp/800/34/r1/upd1/final) and [backup recovery validation](https://docs.aws.amazon.com/wellarchitected/latest/reliability-pillar/rel_backing_up_data_periodic_recovery_testing_data.html).

When reviewing a configured SQLite backup in WAL mode, check what committed
records the backup is expected to include at its intended cut point. The main
database file can represent an earlier state while newer committed pages are
still in the write-ahead log. A main-file copy can pass `integrity_check` at
that earlier state. A completed SQLite online backup can provide a consistent
snapshot. In an already authorized isolated restore, reopen the selected
backup and compare representative committed records alongside the structural
integrity result. See `src-sqlite-wal-persistent-state` and
`src-sqlite-online-backup`.

When an authorized isolated SQLite recovery test copies a database in
steps, verify the final status and reopen the destination. A source change
through another connection can restart step progress. Include a committed
change to related records and check the whole expected state after the
copy. When CPython's progress callback can fail, test the failure before
and at `SQLITE_DONE` and read the destination after closing the backup
handles. A callback failure after the final step can coexist with a
completed copy. See `src-sqlite-online-backup-step-finish` and `src-python-312-sqlite-backup-progress`.

When a SQLite recovery procedure relies on a `PASSIVE` or `FULL` WAL
checkpoint copying all frames, record the database, requested mode and the
three values returned by `PRAGMA wal_checkpoint` (busy flag, frames in
the WAL and frames checkpointed). A zero busy flag with fewer frames
checkpointed is partial progress. In an isolated fixture, hold an older
read transaction across a commit. Compare the result within the allowed
wait with a fresh attempt after that reader ends. For a completed `FULL`
checkpoint, verify a zero busy flag and equal, nonnegative frame counts.
The WAL file can retain its size after `FULL`. Verify any restore claim on
the restored target. See `src-sqlite-wal-checkpoint` and
`src-sqlite-wal-persistent-state` section 2.2.

When a SQLite restore report claims referential integrity, verify that the
expected foreign keys are declared in the restored schema. On the already
authorized isolated copy, record `PRAGMA foreign_key_check` for the database
in scope alongside `PRAGMA integrity_check`. The structural check can
return `ok` with an orphaned reference. A completed foreign-key check with
no reported violations covers only the declared constraints it examined.
See `src-sqlite-pragma-integrity-checks`.

When an existing SQLite restore must provide generated columns, examine
`PRAGMA table_xinfo` on the already authorized isolated copy. `table_info`
omits generated columns. Check the expected names and generated column
kinds, then read the derived values through the existing consumer query.
Where the contract includes changing the inputs, check representative
results after that write and reopening the copy. Column inventory can
match while the expression computes different values. See `src-sqlite-pragma-table-xinfo`
and `src-sqlite-generated-columns`.

## 8. Production configuration

Production configuration/secrets MUST be treated as environment-specific state.

Deployment/readiness review SHOULD account for configuration that cannot be proven from source alone.

## 9. Definition of done

A production-operability change is complete when:

- important runtime failures can be observed with useful safe context;
- health/version evidence exists where the product risk warrants it;
- operational claims distinguish build, deployment and runtime truth;
- critical recovery mechanisms are known;
- telemetry does not intentionally expose credentials/sensitive data;
- unknown/partial data is not presented as meaningful zero;
- any unverified backup/restore/native/provider assumptions are disclosed.

When an existing JavaScript batch requires a terminal receipt for every
input, hold an owned receiver and reject another input first. Observe that
Promise.all can reject while a sibling operation remains pending. With
Promise.allSettled, read the per-input outcomes after settlement and verify
the actual consumer result. Preserve the existing disposition for partial
effects, retries and compensation. See
`src-ecma262-promise-allsettled-receipts`.

When an existing Python worker uses a BoundedSemaphore to protect capacity,
exercise full occupancy, successful release and an excess release. Read the
actual remaining admission after the exception. Report permit accounting
separately from completed work. See
`src-python-312-bounded-semaphore-release`.

## Agent context contract

```json agent-context
{
  "units": [
    {
      "id": "operability-runtime-not-build-truth",
      "type": "constraint",
      "text": "Do not treat a successful build or CI run as proof that the deployed product is healthy.",
      "source": "std-production-operability-baseline",
      "covers": ["availability"],
      "activate_when": ["delivery:production", "operation:deployment"],
      "force": "should",
      "phase": ["planning", "verification"],
      "priority": 95
    },
    {
      "id": "operability-production-recovery",
      "type": "decision-question",
      "text": "For external integration or material production risk, define practical bounded retry/replay, rollback/repair or degradation. Preserve idempotency and safe diagnostics; distinguish accepted from completed effects without exercising unauthorized live actions.",
      "source": "std-production-operability-baseline",
      "covers": ["availability", "data-loss"],
      "activate_when": ["delivery:production", "operation:deployment", "operation:migration", "operation:integration", "archetype:production-observation", "archetype:reliability-review"],
      "force": "should",
      "phase": ["planning", "implementation"],
      "priority": 82
    },
    {
      "id": "operability-database-backup-restore-evidence",
      "type": "verification",
      "text": "Identify the application's configured database backup and the restore path available for its service or tier. Record the target, outcome and durable records checked in any previously authorized restore. Report unverified recoverability where observations are missing. A restore or backup configuration change requires separate authority.",
      "source": "std-production-operability-baseline",
      "covers": [],
      "activate_when": ["archetype:database-backup-restore-review"],
      "force": "must",
      "phase": ["planning", "verification"],
      "priority": 90
    },
    {
      "id": "operability-runtime-verification",
      "type": "verification",
      "text": "Verify environment-appropriate runtime identity, reachability or health, and material failure visibility for production-relevant changes.",
      "source": "std-production-operability-baseline",
      "covers": ["availability"],
      "activate_when": ["delivery:production", "operation:deployment", "archetype:production-observation", "archetype:reliability-review"],
      "force": "should",
      "phase": ["verification"],
      "priority": 90
    }
  ]
}
```
