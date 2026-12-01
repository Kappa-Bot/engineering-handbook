---
id: pat-risk-based-verification-matrix
kind: pattern
status: active
owner: engineering
version: "0.39"
applies_to:
  - verification-plans
  - test-strategies
sources:
  - src-rust-195-iterator-max-by-key-ties
  - src-rust-195-btreemap-range-bounds
  - src-sqlite-case-expression-branch-evaluation
  - src-sqlite-name-resolution-temp-main-qualified
  - src-rust-195-path-join-rooted-receiver
  - src-rust-195-refcell-try-borrow-mut
  - src-python-312-graphlib-cycle-recovery
  - src-python-312-argparse-partial-options
  - src-python-312-argparse-allow-abbrev
  - src-rfc-8297-early-hints
  - src-node-2414-http-write-early-hints
  - src-dotnet-10-fileinfo-cached-length
  - src-dotnet-10-filesysteminfo-refresh
  - src-dotnet-10-sortedset-bounded-view
  - src-dotnet-10-memorystream-exposed-segment
  - src-dotnet-10-memorystream-complete-copy
  - src-dotnet-10-stream-copyto-position
  - src-nist-ssdf-11
  - src-owasp-asvs-500
  - src-ecma262-string-code-units
  - src-sqlite-last-insert-rowid
  - src-sqlite-window-frame-peers
  - src-sqlite-update-from-source-cardinality
  - src-sqlite-returning
  - src-sqlite-direct-change-count
  - src-dotnet-10-fileshare-delete
  - src-win32-deletefilew-held-handles
  - src-microsoft-replacefilew
  - src-python-312-named-tempfile-lifetime
  - src-python-312-itertools-tee
  - src-microsoft-dotnet-task-whenall
  - src-microsoft-dotnet-task-whenany
  - src-microsoft-csharp-async-stream-enumerator-cancellation
  - src-dotnet-10-periodic-timer-delivery
  - src-node-24-events-once-registration
  - src-node-24-queue-microtask-native-errors
  - src-node-24-uncaught-exception-monitor
  - src-node-24-next-tick-module-entry
  - src-ecma262-atomics-waitasync
  - src-ecma262-atomics-notify
  - src-nodejs-24-buffer-copy-overlap
  - src-nodejs-24-readable-set-encoding
  - src-nodejs-24-string-decoder-finalization
  - src-whatwg-streams-tee-cancellation
  - src-whatwg-default-stream-reader-release-lock
  - src-rust-195-read-to-end-partial-buffer
  - src-rust-195-vec-drain
  - src-rust-195-vec-extract-if
  - src-microsoft-csharp-async-exception-observation
last_verified: 2026-09-03
review_due: 2027-03-03
---

# Risk-Based Verification Matrix

## Intent

Choose verification by failure consequence instead of mechanically running every possible test category, and choose its cadence so expensive evidence is not charged more often than the risk requires.

## Pattern

For a material change, map:

```text
risk / invariant
  → failure mode
  → cheapest reliable evidence
  → environment required
  → cadence / trigger
  → marginal cost
  → acceptance status
```

Example:

| Risk | Evidence | Environment | Cadence / trigger |
|---|---|---|---|
| pure pricing/status rule | unit/domain tests | local/CI | every affected change |
| authorization regression | integration + negative matrix | local/CI with real policy boundary | affected security/domain change |
| migration correctness | migration apply + schema/data checks | disposable DB / QA | schema/data change + release |
| critical browser journey | E2E | local/Preview | affected milestone / release |
| visual composition | rendered inspection/evidence | browser | material UI change |
| camera/PWA install/keyboard | physical device when required | device | acceptance/release when risk changes |
| deployment/config | remote smoke/inspect | QA/Production | explicit deployment |
| live external provider | contract/integration/synthetic check | environment with real provider | integration/release trigger |
| grounding of in-product AI answers | approved-source claims and missing-source abstention | local fixture / separately authorized model or hosted environment | affected answer or source behavior |

## Principles

When a Rust consumer uses `max_by_key` where maxima can tie, verify which record reaches the caller. Include two distinct records with an equal maximum and repeat in reverse input order to expose any unstated tie policy. See `src-rust-195-iterator-max-by-key-ties`.

When a Rust `BTreeMap` range contributes to a boundary-sensitive result, verify which keys and values the recipient receives. Include a stored key at each relevant inclusion or exclusion boundary and a legitimate empty range. See `src-rust-195-btreemap-range-bounds`.

When a SQLite CASE expression is used to conditionally compute a value, test the returned value and which branch expressions actually execute. Include a NULL condition and a positive branch control when relevant. For a CASE with a base expression, verify the base evaluation when the caller depends on it. See `src-sqlite-case-expression-branch-evaluation`.

When a SQLite connection uses a temporary table with the same name as a permanent one, verify the actual rows delivered by unqualified and schema-qualified reads. Check a separate connection for the durable table when persistence matters. Qualify the schema deliberately when the consumer expects one specific source. See `src-sqlite-name-resolution-temp-main-qualified`.

When Rust composes paths at an existing file receiver, verify the actual file and bytes for supported path shapes. Path.join uses the fully absolute right-hand path in place of its base. Compare an ordinary relative segment and a fully qualified owned path when the contract supports both. See `src-rust-195-path-join-rooted-receiver`.

- Do not use E2E when a pure test catches the same risk faster and more deterministically.
- Do not use unit tests to claim a remote integration works.
- Negative cases are first-class for authorization, integrity and failure recovery.
- Evidence matrices SHOULD remain small; include only risks that can change acceptance.
- If a risk has no feasible automated gate, make the manual/native check explicit rather than hiding the gap.
- Do not equate “required before release” with “required on every push.” Put expensive evidence at the narrowest cadence that still precedes the decision it protects.
- When an automatic workflow already proves the same failure class, a second PR/push/release execution needs a distinct reason, not merely a different trigger name.
- For metered CI, record actual wall-clock/runtime evidence after materially changing the matrix. An unmeasured automation optimization is not yet proven.
- Prefer one cheap high-frequency gate plus scope/release-specific deeper gates over a universal pipeline that starts databases, browsers, builds and remote checks for unrelated changes.

For an in-product AI answer grounding review, identify the approved source revision and record which material claims the answer may make. Check that any citation actually supports those claims and that missing or unavailable evidence produces an explicit gap or abstention. Use small local fixtures to test source and fallback contracts. Use observed outputs from authorized executions to assess model behavior or hosted delivery. Record the environment and result for each layer. Mark unobserved checks NOT RUN.

When an existing citation contract includes source offsets, verify the
range on the approved source revision. Record the offset unit, source
encoding and whether the end is inclusive. Include text with repeated
excerpts and multibyte characters before the cited passage. Confirm the
intended occurrence, quoted content and material claim. A matching
excerpt can occur at several positions, and UTF-8 byte offsets can differ
from JavaScript string indices. See `src-ecma262-string-code-units` §6.1.4 for string indexing.

When an existing SQLite write uses a last-insert rowid to report its
outcome, compare the current statement's result with committed row readback.
Seed an earlier successful insert distinct from the row that conflicts. A
skipped insert can leave the earlier rowid in the connection. A successful
insert can leave its rowid there even if it is rolled back. Exercise these
outcomes when the operation permits them. Read from a separate connection
to confirm the intended committed row. See `src-sqlite-last-insert-rowid`.

When an existing SQLite aggregate window reports a running total, test
repeated window order keys and more than one partition. The default
`RANGE` frame includes the current row's peers. A `ROWS` frame with a
stable tie-breaker can produce a separate total for each row. Check the
values by row and partition, including the final totals and any promised
output order. If the query uses `GROUPS` or an `EXCLUDE` clause, include
that actual frame and the rows it should count. See
`src-sqlite-window-frame-peers` §2.2.

When a SQLite `UPDATE ... FROM` contract requires a specific source row
for each updated target, test a join with multiple candidate rows for one
target. SQLite picks one of those rows arbitrarily. The direct change
count can agree even when the stored values differ. Verify that the
intended selection rule leaves at most one matching source row per
target. If the rule ranks candidates, use a tie-breaker that resolves
all ties. Compare the candidate rows and committed values, including a
no-match control. See `src-sqlite-update-from-source-cardinality` §2.2.

When an existing SQLite write reports its `RETURNING` output as the saved
row, compare the returned columns with a separate read of the same key
after commit. If an `AFTER` trigger rewrites a returned column, use a value
that the trigger changes. `RETURNING` reflects the top-level statement's
value for that column. Where rollback is supported, record the returned
value and check what remains after rollback. See `src-sqlite-returning`
sections 2.3 and 3.

When an existing SQLite write updates a view with an `INSTEAD OF` trigger,
record the direct change count and inspect the expected changes in the
underlying tables. `changes()` can report zero even when the trigger writes.
Compare a matched view row with a no-match control. If the workflow can roll
back, check what remains after its transaction ends. Read the affected key
and any promised related rows from a separate connection. See
`src-sqlite-direct-change-count`.

When an existing Windows publisher replaces a local file while readers
can stay open, verify the operation under the supported sharing modes.
Compare a read on a handle opened before replacement with a new open of
the published path. If the operation can be refused while a reader holds
the file, inspect the retained destination and staged bytes. Exercise the
approved recovery after the handle closes. Use separate evidence for
access-control attributes and crash recovery when those are claimed. See
`src-microsoft-replacefilew`.

When an existing .NET flow deletes a Windows file while a reader may
remain open, exercise the supported sharing flags on the actual
filesystem. Compare a reader that omits `FileShare.Delete` with one that
allows it. Verify the deletion outcome, a read through the held handle
and a fresh open by name. After the last handle closes, check the path
and any expected same-name reuse. Use owned fixture files.
See `src-dotnet-10-fileshare-delete` and `src-win32-deletefilew-held-handles`.

When an existing Windows Python flow hands off a path from
`NamedTemporaryFile`, verify the reader can open it and read the expected
bytes while using the flow's deletion options and handle sharing. When
deletion is deferred to context exit, compare the reader closed with the
reader still holding the file at exit. A successful read can precede a
cleanup failure. Check the path and any required recovery after the last
handle closes. See `src-python-312-named-tempfile-lifetime`.

When an existing .NET flow uses `Task.WhenAll` and reports member failures,
exercise two controlled tasks that fault independently. Observe the joined
task while one member is still pending. At completion, compare the exception
thrown by `await` with the terminal group's `Task.Exception.InnerExceptions`.
Include cancellation when the flow distinguishes it. Observe any claimed
external resource effects at their actual boundaries. See
`src-microsoft-dotnet-task-whenall` and `src-microsoft-csharp-async-exception-observation`.

When an existing .NET flow uses `Task.WhenAny`, verify the outcome of the
selected task separately from completion of the selector. The selector can
complete successfully while the selected task is faulted or canceled. Hold
another task pending at selection and observe its eventual outcome and any
promised effects. If the flow claims to cancel or clean up that task, verify
that separately. See `src-microsoft-dotnet-task-whenany`.

When an existing C# async-stream consumer uses `WithCancellation`, test
cancellation after a known item. If the producer is a compiler-generated
async iterator, verify that its body observes the enumeration token through
its `[EnumeratorCancellation]` parameter. A plain `CancellationToken` method
parameter can leave the enumeration token unused. Check the next
`MoveNextAsync()` outcome, whether the next producer step ran, and whether
the promised cleanup completed by the end of `DisposeAsync()`. Include an
uncanceled read to the end. See
`src-microsoft-csharp-async-stream-enumerator-cancellation`.

When an existing Rust reader uses `Read::read_to_end`, start with known
bytes already in the destination buffer. Inject `ErrorKind::Interrupted`
before more data arrives, then a different read error after some data is
appended. `read_to_end` continues after `Interrupted`. A different read
error returns with the bytes already appended still in the buffer. Compare
the exact destination bytes with what the consumer accepts as complete.
In a successful control, verify the count of newly read bytes and the
completed consumer result. See `src-rust-195-read-to-end-partial-buffer`.

When an existing .NET `PeriodicTimer` wakes a consumer, hold the consumer
through several ticks and observe its actual work deliveries. Ticks between
waits can coalesce into one. Verify that only one wait is active, then check
a later tick, an individually canceled wait and disposal. A canceled wait
can leave the timer running. Disposing the timer voids an unread tick.
A pending or subsequent wait completes with `false`. If work requires one
outcome per interval, check the operation's recorded outcomes separately. See `src-dotnet-10-periodic-timer-delivery`, “Remarks”.

When a Node.js consumer awaits two named `EventEmitter` events with
`events.once()`, emit both synchronously in a fixture. A second wait
registered after awaiting the first can miss an event that already fired.
Record when each wait was registered, then compare the producer's event
arguments with what the consumer received. Use the same emissions with
both waits registered in advance as a control. If a wait is still pending,
record that state before canceling it to finish the test.
See `src-node-24-events-once-registration`.

When an existing Node.js refactor replaces a handled Promise reaction
with `queueMicrotask()`, run a callback that throws and a successful
control in isolated children. A thrown exception rejects the Promise
reaction's returned promise. A throw escaping a `queueMicrotask()` callback
reaches the uncaught exception path. Verify the actual failure receiver
and child exit as well as the success result. Where the consumer expects
a rejection or another error result, exercise that promised path in the
refactor. See `src-node-24-queue-microtask-native-errors` and
`src-node-24-uncaught-exception-monitor`.

When an existing Node.js entry point moves between CommonJS and ES modules,
exercise the actual module entry if a deferred consumer depends on data
published by a Promise reaction. At top level, `process.nextTick()` can run
before that reaction in CommonJS. ES module evaluation already runs in
the microtask queue, where the reaction can run first. Check the value
the callback receives and the final delivered result. Include the same
scheduling inside an already-running microtask as a separate case. See
`src-node-24-next-tick-module-entry`.

When an existing Python flow uses `itertools.tee()` to let consumers read
one iterator at different paces, advance one consumer before the other.
Verify the records delivered to each and count the underlying source
reads separately. The lagging branch can receive a previously produced
record without causing a new source read. If records are mutable, verify
identity and the exact values a later consumer observes after an owned
change. Include a separately opened source when the contract requires
independent records. See `src-python-312-itertools-tee`.

When an existing flow splits a `ReadableStream` with `tee()`, check
the remaining reader and observe source cancellation separately from
a branch cancel request. Cancel one branch while the other reads another
chunk. Then exercise the two endings the flow permits. When both cancel,
record the reasons received by the source and when the branch promises
settle relative to its cleanup result. When the remaining branch drains
to a normal source close, check its data and end-of-stream and whether
the source's cancel callback ran. See `src-whatwg-streams-tee-cancellation`.

When an existing flow explicitly releases a `ReadableStreamDefaultReader`,
hold the source while reads are pending. Check that those reads reject with
`TypeError` and observe the previous reader's `closed` promise. Record source
cancellation separately. Acquire another reader and verify the next expected
chunks through end of stream. Include a handoff with unread data already in
the queue and an explicit cancellation control. See `src-whatwg-default-stream-reader-release-lock` §4.4.3.

When an existing Rust consumer can stop early while removing part of a
`Vec`, check the items it received and the items left in the vector after
the iterator is dropped. A `drain` removes the selected range and drops
its unconsumed values. A partially consumed `extract_if` retains unvisited
items. Include a middle range with retained values on either side. If
cleanup matters to the contract, observe the drops of unread values and
of values held by the consumer separately. See `src-rust-195-vec-drain`
and `src-rust-195-vec-extract-if`.

When an existing JavaScript consumer waits on a shared value with
`Atomics.waitAsync()`, exercise the immediate result and the pending
promise. With a pending waiter, compare an `ok` notification that
leaves the value unchanged with one followed by the required state.
After the wake, read the shared value and verify the consumer decision.
Include mismatch and timeout results where the workflow handles them.
See `src-ecma262-atomics-waitasync` and `src-ecma262-atomics-notify`.

When an existing Node.js `Buffer.copy()` path permits overlapping views of
one backing buffer, exercise a destination that starts earlier, one that
starts later and a disjoint control. Capture the source bytes before the
copy. Check the returned byte count, the exact bytes delivered to the
destination and the unchanged bytes outside that range. A replacement
loop can make the same number of writes while reading bytes it has already
overwritten. See `src-nodejs-24-buffer-copy-overlap`.

When an existing Node.js text consumer decodes UTF-8 from a readable stream,
split one known multibyte character across writes and compare the final text
with the original bytes. `readable.setEncoding('utf8')` tracks incomplete
characters across chunks. Include a complete character at the final write,
a genuinely truncated ending and an ordinary unsplit control. Verify the
actual consumer text after finalization and its expected handling of missing
bytes. See `src-nodejs-24-readable-set-encoding` and
`src-nodejs-24-string-decoder-finalization`.

When an existing .NET byte consumer reads a `MemoryStream` segment, use a
backing array with distinct bytes on both sides and move the stream
position before reading. With `TryGetBuffer()`, check exposure success
and pass along the segment's offset and count. Compare the full logical
contents copied by `ToArray()` with the remaining bytes sent by
`CopyTo()` from the current position. If the receiver needs an independent
snapshot, change an exposed backing byte and verify what the earlier copy
retains. Include a stream that denies backing-buffer exposure.
See `src-dotnet-10-memorystream-exposed-segment`,
`src-dotnet-10-memorystream-complete-copy` and
`src-dotnet-10-stream-copyto-position`.

When a .NET consumer reads `SortedSet<T>.GetViewBetween`, use entries on
both endpoints and on each side under the intended comparer. Make a change
through the view and one through the set. Read both ordered results and an
earlier copied control. Where the operation can insert into the view,
exercise an out-of-range insertion and capture the actual error. See
`src-dotnet-10-sortedset-bounded-view`.

When verifying a replaced or rewritten file with a previously enumerated
.NET `FileInfo`, record the cached metadata and refresh it before comparing
current length. Reopen the file to check the bytes that the consumer reads.
Use a changed length and fresh metadata control. A metadata refresh
establishes the observed snapshot at that point. See
`src-dotnet-10-fileinfo-cached-length`,
`src-dotnet-10-filesysteminfo-refresh`.

When a receiver observes HTTP `103 Early Hints` on an existing path, capture
those messages in order and independently read the final status, header
fields and body. Compare a final error after hints with a successful
response and a response without hints. Use the final response for claims
about the delivered representation. See `src-rfc-8297-early-hints`,
`src-node-2414-http-write-early-hints`.

When a Python CLI wrapper uses `parse_known_args()` to forward
options, test a downstream option whose name is a prefix of a wrapper
option. The wrapper can consume that token through abbreviation. Read the
remaining tokens and the actual receiver's parsed values. If the wrapper
contract requires exact option names, exercise `allow_abbrev=False` and
include a control with a full option name at each boundary. See
`src-python-312-argparse-partial-options` and
`src-python-312-argparse-allow-abbrev`.

When a Rust component uses RefCell to manage single-threaded dynamic
borrows, exercise the actual conflicting borrow and the same operation after
the active guards are released. Read the returned error and final data at
the receiver. Keep this proof scoped to the single-threaded contract. See
`src-rust-195-refcell-try-borrow-mut`.

## Status vocabulary

When a Python dependency runner handles a cycle from `TopologicalSorter.prepare()`, verify what its consumer actually receives. Ready nodes can still be processed until the cycle blocks further progress. Check the delivered independent work and the work that remains blocked against the runner's failure policy. See `src-python-312-graphlib-cycle-recovery`.

Prefer:

- passed;
- failed;
- not run;
- blocked;
- not applicable.

Avoid vague states such as “looks okay” for acceptance evidence.

## Agent context contract

```json agent-context
{
  "units": [
    {
      "id": "verification-map-risk-to-cheapest-evidence",
      "type": "pattern",
      "text": "Map each material risk or invariant to its failure mode, cheapest reliable evidence, required environment, and explicit acceptance status.",
      "source": "pat-risk-based-verification-matrix",
      "covers": ["availability", "compatibility"],
      "activate_when": ["intent:modify", "intent:release"],
      "phase": ["planning", "verification"],
      "priority": 72
    },
    {
      "id": "verification-no-unit-proof-for-remote",
      "type": "anti-pattern",
      "text": "Do not use unit tests as evidence that a remote integration, deployment, or physical-device behavior works.",
      "source": "pat-risk-based-verification-matrix",
      "covers": ["availability"],
      "activate_when": ["operation:integration", "operation:deployment", "capability:pwa"],
      "phase": ["verification"],
      "priority": 86
    },
    {
      "id": "product-ai-grounding-evidence",
      "type": "verification",
      "force": "should",
      "text": "For in-product AI answer grounding, record the expected material claim and approved source revision. Check that actual citations support the claim and that missing or unavailable evidence leads to an explicit gap or abstention. Record fixture/contract checks separately from observed model behavior and hosted evidence. Mark unobserved layers NOT RUN. Follow existing authority for inference and provider access.",
      "source": "pat-risk-based-verification-matrix",
      "covers": [
        "product-ai-grounding"
      ],
      "activate_when": [
        "archetype:product-ai-grounding-review"
      ],
      "phase": [
        "planning",
        "verification"
      ],
      "priority": 90
    }
  ]
}
```
