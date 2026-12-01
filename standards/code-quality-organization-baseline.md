---
id: std-code-quality-organization-baseline
kind: standard
status: active
owner: engineering
version: "0.69"
applies_to:
  - application-repositories
  - services
  - libraries
  - engineering-tooling
sources:
  - src-dotnet-10-array-copy-overlapping-source-receiver
  - src-python-312-dict-missing-subscription-only
  - src-node-2414-buffer-swap16-owner-bytes
  - src-dotnet-10-ordinal-ignore-case
  - src-dotnet-10-array-constrained-copy
  - src-python-312-weakkey-equal-key-lifetime
  - src-python-312-argparse-filetype-output
  - src-node-2414-process-execargv
  - src-node-2414-process-argv
  - src-python-312-itertools-groupby
  - src-rust-195-btreemap-split-off
  - src-whatwg-encodeinto-progress
  - src-rust-195-iterator-nth-cursor
  - src-nist-ssdf-11
  - src-rust-std-mutex-poison-recovery
  - src-rust-std-arc-make-mut
  - src-rust-std-read-exact-errors
  - src-rust-195-vecdeque-as-slices
  - src-rust-195-vecdeque-make-contiguous
  - src-rust-std-file-try-clone
  - src-rust-std-iterator-map-while
  - src-rust-std-oncelock-init-panic
  - src-rust-195-option-take-if
  - src-powershell-51-write-output-noenumerate
  - src-powershell-76-write-output-noenumerate
  - src-dotnet-10-concurrentdictionary-getoradd-factory
  - src-rust-std-hashmap-entry-default
  - src-rust-std-lazylock-poisoning
  - src-rust-195-atomic-try-update
  - src-ponytail
  - src-ecma262-promise-race
  - src-node-24-stream-finished-listener-cleanup
  - src-python-312-asyncio-wait-for
  - src-python-312-asyncio-task-group
  - src-python-312-concurrent-future-cancel
  - src-python-312-executor-shutdown
  - src-python-312-exception-group-handlers
  - src-python-312-builtin-zip
  - src-python-pep-618-strict-zip
  - src-dotnet-10-linq-try-count
  - src-dotnet-10-linq-count
  - src-dotnet-10-stream-read
  - src-dotnet-10-stream-read-exactly
  - src-dotnet-10-timer-dispose
  - src-dotnet-10-timer-dispose-async
  - src-dotnet-10-task-creation-continuations
  - src-dotnet-10-task-continuation-options
  - src-dotnet-10-semaphoreslim-waitasync
  - src-dotnet-10-semaphoreslim-release
  - src-python-312-mmap-close
  - src-python-312-memoryview-release
  - src-ecma262-promise-aggregation
  - src-ecma262-async-from-sync-iterator
  - src-whatwg-dom-abort-signals
  - src-dotnet-10-cancellation-token-register
  - src-dotnet-10-task-waitasync
  - src-whatwg-streams-pipe-to
  - src-whatwg-streams-async-iterator
  - src-nodejs-24-arraybuffer-messageport
  - src-nodejs-2414-mark-untransferable
  - src-nodejs-24-buffer-range-views
  - src-ecma262-arraybuffer-resize
  - src-ecma262-typedarray-view-bounds
  - src-ecma262-dataview-field-bounds
  - src-ecma262-object-freeze
  - src-ecma262-keyed-collection-mutation
  - src-ecma262-regexp-cursor-state
  - src-ecma262-stable-array-order
  - src-ecma262-array-copy-sort-holes
  - src-microsoft-windows-powershell-51-select-object-wait
  - src-microsoft-powershell-76-select-object-wait
  - src-microsoft-powershell-76-advanced-function-clean
  - src-microsoft-powershell-native-exit-preference
  - src-microsoft-powershell-last-exit-status
  - src-python-312-struct-field-representation
  - src-whatwg-url-search-params
  - src-nodejs-24-fs-positional-write
  - src-python-312-open-modes
  - src-python-312-pathlib-file-identity
  - src-python-312-hashlib-file-digest
  - src-python-312-direntry-stat-cache
  - src-python-312-lru-cache-concurrent-miss
  - src-dotnet-10-priorityqueue-equal-priorities
  - src-dotnet-10-lazy-thread-safety-factory-errors
  - src-dotnet-10-json-element-clone
  - src-dotnet-10-list-readonly-wrapper
  - src-dotnet-10-immutable-array-builder-move
  - src-dotnet-10-immutable-array-builder-copy
  - src-dotnet-10-list-enumerator-invalidation
  - src-whatwg-html-structured-error-data
  - src-whatwg-html-structured-deserialize
  - src-whatwg-html-text-field-length
  - src-unicode-uax29-text-segmentation
last_verified: 2026-11-30
review_due: 2027-02-19
---

# Code Quality, Naming and Repository Organization Baseline

## Purpose and authority

Set a reliable cross-repository minimum for writing, reviewing, renaming, moving, simplifying and maintaining code. It covers source code, tests, scripts and executable configuration when those artifacts are being changed. **It does not prescribe a programming language, architecture pattern, naming case, directory tree, specific library, formatter or file-size/LOC quota.**

Read the nearest repository `AGENTS.md`, decisions, public contracts, package/build configuration and existing conventions before deciding. The actual project/framework owns its syntax, naming style, generated-code lifecycle, package manager, directory layout and verification commands. Existing adequate local patterns SHOULD be kept; changing conventions is a scoped migration, not an automatic cleanup. More specific security, data, UI, operability and release Standards still govern their risks.

The procedural route for non-trivial code tasks is [Code Change and Maintenance Workflow](../playbooks/code-change-workflow.md). The top-level lifecycle stays in [Engineering Change](../playbooks/engineering-change.md).

## 1. Know the contract and owner before editing

Before a non-trivial change or review, identify the behavior being preserved or added, the owning module and boundaries, relevant consumers, observable failure modes, tests, and any compatibility obligation. Work outward from the actual entry point and data/side-effect path; do not infer ownership from the requested filename alone.

Follow [Reuse First § Minimum complete change](../policies/reuse-first.md#minimum-complete-change) for dynamic consumers, unknown dead code, current invariants, duplication and least complete scope. A cleanup request alone does not authorize unrelated behavior changes, package upgrades, migrations, interface breaks or aesthetic redesigns. A read-only review does not authorize mutation.

## 2. Names are a domain interface

When an existing .NET identifier map uses case-insensitive lookup, verify the comparer actually attached to the receiving map. Compare an ordinal comparer with the explicit culture comparer whenever both are supported inputs. Exercise the accepted language-specific character and the ordinary identifier against the stored value. See `src-dotnet-10-ordinal-ignore-case`.

- Use the *established language/project naming convention* (including case, spelling, public API compatibility and generated names). Do not introduce a global `camelCase`, `snake_case` or folder-renaming rule into a different ecosystem.
- Names SHOULD convey domain role and intent, not just type or how a value was computed. Distinguish `accountId`, `tenantId` and `userId`; avoid hiding multiple concepts under `data`, `temp`, `utils` or `manager` where a precise name is available.
- Expose units, time basis, representation and side effects when ambiguous: `timeoutMs`, `durationSeconds`, `expiresAtUtc`, `grossAmountMinorUnits` are *illustrations*, not mandatory identifiers or one currency/time representation. Define the authoritative conversion and rounding boundary locally.
- Boolean names SHOULD make true/false meaningful (`isReady`, `canCancel`, `hasPermission` under matching local style); avoid a double negative, a getter that mutates, or a name that promises success before persistence actually completes.
- Keep abstractions, types, module names, public routes and tests consistent with their actual responsibility. Prefer precise domain terms over clever abbreviations; use conventional short names only in a small, unambiguous scope.
- Treat a public rename as a contract change: search static and dynamic usages, serialized fields, schemas, translations, tooling and downstream consumers as applicable. Use compatible aliases/deprecations only where a real migration needs them; remove them when the migration is verified complete.

## 3. Files, folders and dependency direction

- Group code by stable responsibility and change reason, respecting existing feature/domain/layer conventions. Colocate directly related code and tests where the repository's runner/framework supports it; keep build, generated and third-party material in their intended locations.
- A module SHOULD have an understandable purpose, inputs/outputs, ownership and side effects. Split when independently changing responsibilities or a real boundary justifies it; merge pass-through wrappers when they add no useful contract. Do not create one directory per file, a giant miscellaneous `utils` dumping ground, or a shared abstraction with no real consumers merely for visual tidiness.
- Make dependency direction intelligible. Avoid circular imports, hidden singleton state, runtime imports that mask cycles and domain logic depending on incidental UI/transport concerns. An exception is a conscious local design choice with a tested reason, not an invitation to restructure the repository blindly.
- Keep authoritative business checks and durable invariants at appropriate enforceable boundaries. Reuse [Architecture/Data Integrity](architecture-data-integrity-baseline.md) and [Security/Identity](security-identity-baseline.md) rather than restating authorization or persistence designs here.
- A folder move requires auditing exports, imports, module resolution, CLI entrypoints, build/test configuration, path aliases, case-sensitive filenames, generated references and packaging/distribution surfaces as applicable. Do not leave a parallel legacy tree by default.

**Illustrative only:** a feature-oriented repository may colocate `features/billing/invoice.*` and its tests; a conventional Python package or Java module may group by package instead. The right layout is what makes the *actual* owners and boundaries discoverable, not what matches this example.

## 4. Functions, errors, state and comments

For a valid in-place .NET Array.Copy between overlapping ranges, check every resulting slot in both directions. The original source interval supplies the copied entries. With reference values, verify which object the target slot actually refers to and the later value visible through that reference. See `src-dotnet-10-array-copy-overlapping-source-receiver`.

When an existing Python mapping subclass defines __missing__, compare subscription, get and membership for the same missing key. Verify what the actual value receiver gets, whether the mapping changed and an explicit hook failure. Exercise an existing value and any intended insertion behavior independently. See `src-python-312-dict-missing-subscription-only`.

When an existing Node tool swaps words through Buffer.swap16, verify the actual changed bytes and the shared owner of any view. Include an odd-length control and read whether the receiver was changed after rejection. Record the observed bytes before handing them to the intended parser. See `src-node-2414-buffer-swap16-owner-bytes`.

When an existing .NET array handoff must preserve its destination after a rejected copy, read every destination slot, including untouched bounds. Array.ConstrainedCopy preserves the destination on failure. For Array.Copy the destination state after an exception is unspecified. Compare a rejected conversion and a successful same-type copy at the actual receiver. See `src-dotnet-10-array-constrained-copy`.

- Keep externally observable behavior explicit: validate inputs at the right trust boundary, represent invalid states/errors deliberately, and preserve typed/validated interfaces where the local ecosystem supports them. Do not quietly swallow an exception, return fake success, broaden privileges, or hide a broken contract under a fallback.
- When a Rust caller promises to recover data protected by a `Mutex` after
  a panic, interrupt a test worker between two related field updates and
  join it. Inspect both fields through the guard returned by
  `PoisonError::into_inner()`. Compare clearing the poison flag alone with
  restoring and checking the required invariant under the guard before
  calling `clear_poison()`. Have the next caller acquire the lock and verify
  the values it uses. A successful lock can expose partially updated data
  after the flag is cleared. See `src-rust-std-mutex-poison-recovery`.
- When Rust code updates a value with `Arc::make_mut` and a consumer uses an
  existing `Weak` pointer, check what `upgrade()` returns after the update.
  With one strong owner and a weak observer, the old weak pointer can no
  longer upgrade, even though the writer holds the updated value. Keep a
  second strong owner alive in another case and check that the old observer
  still reads the original while the writer updates a clone. Compare with a
  sole owner and no weak pointers. If clone behavior matters, count calls
  to the inner value's `Clone` implementation. See `src-rust-std-arc-make-mut`.
- When an existing text field has a length contract, identify the unit at
  each boundary that enforces it. A limit in UTF-8 bytes, Unicode code points,
  UTF-16 code units or extended grapheme clusters can produce different
  results. Use composed and decomposed forms of the same text and a
  supplementary character to verify what the interface accepts and what the
  receiver validates. HTML text `maxlength` uses UTF-16 code units. Retain
  the product's existing normalization policy. See
  `src-whatwg-html-text-field-length` and `src-unicode-uax29-text-segmentation`.
- Make side effects legible. A query should not unexpectedly mutate; a retried mutation needs appropriate duplicate/atomicity semantics; async work must account for cancellation, timeouts, lifecycle cleanup and honest accepted-versus-completed states as applicable. Refer to [Production Operability](production-operability-baseline.md) for operational contracts.
- When verifying cancellation of asynchronous work, observe the caller and the underlying operation separately. For example, a timeout winning `Promise.race()` settles the caller's wait. An `AbortSignal` requests cancellation. In a controlled test, hold work before an observable step, trigger the timeout or abort, then allow pending work to proceed. Check the operation's own outcome and whether the step ran after the caller stopped waiting. If only the caller is observable, record the underlying outcome as unverified.
- When an existing Node.js caller observes a classic stream with
  `node:stream/promises.finished()`, exercise normal completion and an
  expected stream error. Verify the result and inspect listener ownership
  before and after settlement. The default can leave observer listeners
  registered. Where the caller chooses `{ cleanup: true }`, verify that
  the observer's registrations are removed and explicitly owned handlers
  still receive their expected events, including later errors. See
  `src-node-24-stream-finished-listener-cleanup`.
- When existing Python code directly awaits an unshielded task with
  `asyncio.wait_for()`, hold the task’s cleanup after it receives
  `CancelledError` from the timeout. Observe whether the caller is still
  waiting. Release cleanup and check the caller’s outcome. A task that
  propagates cancellation makes `wait_for()` raise `TimeoutError`. A task
  that handles cancellation and returns a value can deliver that value to
  the caller. Check any cleanup exception separately and use completion
  before the timeout as a control. See `src-python-312-asyncio-wait-for`.
- When an existing Python `ThreadPoolExecutor` cancellation promises
  to prevent an effect, hold one entered callable and queue another.
  Check `Future.cancel()` and the actual caller outcome for each.
  In the tested case, the queued future became cancelled and its
  callable never ran. The entered callable continued through its own
  completion. If the workflow uses `shutdown(cancel_futures=True)`,
  verify the queue and the active worker separately and confirm their
  final effects. See `src-python-312-concurrent-future-cancel` and
  `src-python-312-executor-shutdown`.
- When an existing Python `asyncio.TaskGroup` reports failures, hold a sibling
  in cancellation cleanup after another task fails. Check that the group waits
  for cleanup. Compare a sibling that propagates cancellation with one whose
  cleanup raises a separate exception. The group can report both the initiating
  failure and the cleanup failure. If the caller handles selected exceptions
  with `except*`, check which exceptions it handles and which it still receives.
  See `src-python-312-asyncio-task-group` and `src-python-312-exception-group-handlers`.
- When an existing cancellation contract rejects work before admission, call
  the operation with an `AbortSignal` that is already aborted. The one-shot
  `abort` event is dispatched when the signal changes state. A later listener
  misses that event. Check the initial signal state and verify the promised
  rejection and reason. Observe registration, startup and effects separately
  to verify whether the operation skipped admission. Use ordinary success and
  cancellation after work starts as controls. See `src-whatwg-dom-abort-signals`
  §3.3.
- When an existing .NET caller limits a wait with `Task.WaitAsync()`, hold
  the underlying operation pending. Cancel the wait token or use the
  configured timeout, then record the wait result and the operation state
  separately. Complete the original operation through its intended path and
  observe its result or failure. Include an already-completed operation as a
  control. If the flow cancels the underlying operation, verify that request
  and the operation's terminal outcome separately. See `src-dotnet-10-task-waitasync`.
- When existing .NET work calls `CancellationToken.Register(Action)`, test
  registration before and after cancellation. On an already canceled token,
  the callback can run synchronously on the registering thread before the
  call returns. If that callback throws, verify the exception at the call
  to `Register`. Observe where the callback runs and whether the next
  step after registration is reached. Include a noncancellable token as a
  control. See `src-dotnet-10-cancellation-token-register`.
- When a .NET component promises its `System.Threading.Timer` callbacks
  have finished before it releases a resource, hold a running callback
  just before its last use of that resource and start disposal.
  Parameterless `Dispose()` can return while the callback is still running.
  If the component uses `DisposeAsync()`, check when its returned task
  completes. For `Dispose(WaitHandle)`, check when the supplied handle is
  signaled after a successful call. Release the callback and verify the
  order of its final use, the completion notification where applicable,
  and the component's resource release. Include an already finished
  callback as a control. See `src-dotnet-10-timer-dispose` and
  `src-dotnet-10-timer-dispose-async`.
- When a .NET producer must complete a `TaskCompletionSource` without
  running consumer code on its stack, register a continuation while the
  task is pending. Set a thread-local marker around `SetResult` and read
  it inside the consumer. Compare an inline-eligible continuation with the
  same continuation on a source created with `RunContinuationsAsynchronously`.
  In a separate case, start the consumer after the task has completed.
  An `await` can then return immediately, and a `ContinueWith` requesting
  `ExecuteSynchronously` can run inside the registration call. Join the
  consumer and check its result in each case. See
  `src-dotnet-10-task-creation-continuations` and
  `src-dotnet-10-task-continuation-options`.
- For an existing .NET limiter using a timeout on `SemaphoreSlim.WaitAsync`,
  distinguish a successful wait, a false timeout result and cancellation.
  Pair one `Release` with each successful acquisition. Hold the last permit
  while exercising timeout and cancellation. In the success control, verify
  that a queued wait acquires a released permit and check capacity after its
  own release. If the semaphore has a fixed maximum, test excess release
  as a separate failure. See `src-dotnet-10-semaphoreslim-waitasync` and `src-dotnet-10-semaphoreslim-release`.
- When an existing .NET consumer reads through a `List<T>.AsReadOnly()`
  wrapper, start an enumeration in an owned test and change the backing
  list through its owner. A fresh read reflects the owner's changes. Check
  whether the started enumerator's next `MoveNext()` throws
  `InvalidOperationException`. If the contract promises a fixed list of
  scalar values, verify the consumer's values and order against an explicit
  copy made before the owner change. See `src-dotnet-10-list-readonly-wrapper`
  and `src-dotnet-10-list-enumerator-invalidation`.
- When an existing .NET caller hands off an `ImmutableArray<T>.Builder`,
  exercise the actual builder capacity and the consumer's ordered values.
  `MoveToImmutable()` requires `Count` equal to `Capacity` and empties the
  builder on success. Exercise spare capacity and verify the outcome before
  relying on the handoff. With `ToImmutable()`, check the returned entries
  after the caller replaces or adds an entry to the builder. If entries are
  references and the contract promises a snapshot of their contents, verify
  those contents after an owned mutation as a separate case. See
  `src-dotnet-10-immutable-array-builder-move` and
  `src-dotnet-10-immutable-array-builder-copy`.
- When an existing .NET method returns JSON data for use after its
  `JsonDocument` is disposed, verify the promised consumer reads after
  disposal. A borrowed `JsonElement` still uses the document.
  `JsonElement.Clone()` made while the document is alive can preserve
  the required element and its descendants. Compare with a live-document
  read and verify any eagerly materialized scalar at its own boundary.
  See `src-dotnet-10-json-element-clone`.
- For a CPython component handing out a `memoryview` of an `mmap`, test
  the last live export before closing the map. Keep a derived view after
  releasing its parent and verify the bytes it still receives. Record
  any `BufferError` and check that the mapping remains open. Release the
  last view and verify effective close. If the API promises owned bytes,
  read those bytes after closure as a control. See `src-python-312-mmap-close`
  and `src-python-312-memoryview-release`.
- When concurrent tasks share a resource that must remain available through their last use, hold one task just before a resource access in a controlled test and let a sibling fail. Record when the caller observes failure and when cleanup releases the resource. For example, `Promise.all()` can reject while a sibling is still running. Resume the held task and verify that its last use precedes release, or observe that cancellation ended its use. Include child work that still uses the resource after its parent's promise settles. Check the failure reported to the caller against the existing contract. See `src-ecma262-promise-aggregation`.
- When an existing Node.js binary handoff sends an owned `ArrayBuffer`
  through a `MessagePort`, verify the receiver's promised bytes and view
  ranges. Compare clone and transfer behavior with multiple sender views of
  the same buffer. A clone leaves those views usable. Transferring the
  backing buffer detaches it for every sender view. Check detachment or actual
  usability, since an attached view can have zero length. See
  `src-nodejs-24-arraybuffer-messageport`.
  If the sender marks its backing buffer with `markAsUntransferable()`,
  exercise the explicit transfer list and its `DataCloneError`. Verify that
  the expected sender views remain usable. Send without the transfer list
  and compare the bytes actually delivered with the source at the time of
  the send. See `src-nodejs-2414-mark-untransferable`.
- When an existing Node.js binary consumer needs a stable snapshot or an
  intentionally shared range, verify the exact bytes at the consumer's read
  after mutations through the parent and the derived result.
  `Buffer.subarray()` and legacy `Buffer.slice()` share bytes.
  `Buffer.from(bufferView)` copies the supplied `Buffer` range. An ordinary
  `Uint8Array` also copies its range with `slice()`. Compare shared and copied
  ranges using the same bounds. See `src-nodejs-24-buffer-range-views`.
- When an existing JavaScript consumer needs retained bytes across
  resizes of an `ArrayBuffer`, read the actual bytes before shrink, after
  shrink and after regrowth. Compare a fixed-length view with a view that
  tracks the buffer length from the same offset. Shrinking can put the
  fixed range out of bounds while the tracking view still reads a shorter
  range. Regrowth can make the fixed view usable again with zero-filled
  bytes where the previous content was discarded. If the contract preserves
  the original bytes, verify a separate copy at the consumer.
  See `src-ecma262-arraybuffer-resize` and `src-ecma262-typedarray-view-bounds`.
- When an existing binary consumer reads a fixed-width field, verify its
  offset, width, signedness and byte order with asymmetric bytes. In
  JavaScript `DataView`, omitting the byte-order flag reads multibyte
  values in big-endian order. Exercise an unaligned field when the wire
  format permits it. Check rejection when the field extends beyond the
  view, even if the backing buffer contains more bytes. Verify decoded
  values at the consumer. See `src-ecma262-dataview-field-bounds` and `src-python-312-struct-field-representation`.
- When an existing Rust `HashMap` entry supplies a default, test an
  occupied key and a vacant key. With `or_insert(value)`, argument work
  can occur before the method inspects the entry. With `or_insert_with`
  and `or_insert_with_key`, the default function runs for a vacant entry.
  Observe the work performed, the value returned and the map's final
  contents. Include the key-derived default if the caller uses it. See
  `src-rust-std-hashmap-entry-default`.
- When an existing Rust consumer depends on lazily initialized data, use
  a controlled unwind fixture to observe the first initialization panic
  and the next access. `OnceLock::get_or_init` leaves the cell uninitialized
  after a panic. A later initializer can supply the required value. A
  `LazyLock` initialization panic poisons the lock. Later `force()` calls
  and dereferences panic. Check whether the initializer ran again and verify
  the exact value returned in the successful case. Include a successful
  first-access control. See
  `src-rust-std-oncelock-init-panic` and `src-rust-std-lazylock-poisoning`.
- When code uses `ConcurrentDictionary.GetOrAdd` with a value factory,
  competing callers for one missing key can both run the factory. Check
  which value each caller receives and which value is stored. If the factory
  produces an observable effect, record each invocation separately. Exercise
  overlapping calls that propose different values and a call for an already
  populated key. See `src-dotnet-10-concurrentdictionary-getoradd-factory`.
- When an existing Rust integer atomic uses `try_update` with a closure,
  hold its first proposal and let another thread change the observed value.
  Resume the operation and record each closure input and the stored result.
  A change can cause the closure to run again with a different input. Check
  the returned prior value after a successful update and the competing
  value retained when the retry returns `None` in the controlled case.
  Observe completion effects separately from proposals in the closure.
  Include an uncontended control. See `src-rust-195-atomic-try-update`.
- When a Rust consumer must end a batch at the first delimiter, place valid
  records on both sides and poll the iterator again after its first `None`.
  `Iterator::map_while` leaves later results unspecified. With
  [`fuse()`](https://doc.rust-lang.org/std/iter/trait.Iterator.html#method.fuse)
  applied to that iterator, verify that subsequent polls return `None` and
  the consumer receives only the records before the delimiter. If the reader
  instead skips delimiters, check that it delivers the next valid record.
  See `src-rust-std-iterator-map-while`.
- When an existing Rust consumer selects with `Iterator::nth()`, observe
  the returned item and the cursor used by its next read. `nth` consumes
  the preceding items and the selected item. Exercise two selections on
  the same iterator and a request beyond the end of a finite fixture,
  then read the remaining state. If the contract requires independent
  selections, compare them against separately initialized iterators.
  See `src-rust-195-iterator-nth-cursor`.
- When two Rust readers need independent positions in the same regular file,
  check what each reads after the other reads or seeks. `File::try_clone`
  shares the file position. Compare it with a separate `File::open` placed
  at the same starting offset. Record both positions and the bytes each
  reader receives when it resumes. See `src-rust-std-file-try-clone`.
- When a Rust consumer uses `Read::read_exact` for a fixed-size record,
  have a test reader return `ErrorKind::Interrupted` between two fragments.
  The same `read_exact` call retries. Check that the consumer receives the
  full record exactly once, as it does on an uninterrupted read. For a
  different read error after the first fragment, or EOF before the record
  is full, check the returned error and that the consumer delivers no
  record. Early EOF yields `UnexpectedEof`. See `src-rust-std-read-exact-errors`.
- When an existing .NET binary reader requires a complete fixed-length
  record, exercise a stream that returns short positive reads before end of
  stream. `Stream.Read` may return fewer bytes than requested. Where the
  target runtime supports `ReadExactly`, or the reader uses a bounded loop
  with the same contract, verify complete records under fragmented and full
  reads and rejection of truncated headers and payloads. Inspect delivered
  bytes at the consumer and confirm subsequent bytes remain unread when the
  record ends. A failed read need not restore the original stream position;
  do not publish a partial record as complete. See `src-dotnet-10-stream-read`
  and `src-dotnet-10-stream-read-exactly`.
- Use deterministic, narrow helpers when they clarify a real repeated operation. Avoid speculative wrappers, unnecessary generic flags/options, premature framework swaps, “one-line” code golf or abstractions with a single hypothetical consumer.
- Comments SHOULD explain non-obvious *why*, invariant, security constraint, trade-off or external contract; names/types/tests express ordinary *what*. Do not leave misleading commented-out code, stale documentation or debt markers with no owner/next step; follow the existing debt contract in `pol-reuse-first`.
- Preserve explicit resource bounds and relevant failure behavior under load. Investigate measured hotspots and actual N+1/allocations/blocking work where material; do not optimize an unmeasured micro-path at the expense of correctness or clarity.

- When an existing structured-clone handoff sends a JavaScript `Error` for
  a recovery decision, verify the fields used by the receiving code. The
  receiver can get the error name and message while application-owned fields
  such as `code` are absent. Test the real handoff and the recipient's decision.
  If the contract sends an explicit record, check each required field on that
  path as well. See `src-whatwg-html-structured-error-data`.

- When an existing structured-clone handoff depends on the own properties
  of an ordinary object, count reads of an enumerable getter during the
  actual handoff. Serialization can invoke the getter and the receiver can
  get its result as an own data property. Include a non-enumerable control
  and check which keys and descriptors the consumer receives. If the
  contract promises a snapshot, read the required nested values after
  changing the source. See HTML serialization in
  `src-whatwg-html-structured-error-data` and deserialization in
  `src-whatwg-html-structured-deserialize`.

- When an existing pipeline uses `ReadableStream.pipeTo()`, test a failed
  destination write with the configured options. Observe the pipe promise,
  the source cancellation and the remaining source data separately. A
  destination failure can cancel the source. With `preventCancel`, the
  source can remain available after that failure. If cancellation can
  fail, check which error reaches the caller and which error the source
  received. Verify a successful write and close as controls. See
  `src-whatwg-streams-pipe-to`.

- When an existing consumer exits `ReadableStream` iteration early, check
  the source cancellation, reader lock and unread chunks separately. A default
  `break` releases the reader while the caller can still be waiting for source
  cancellation. Hold the cleanup and observe which data a new reader gets.
  If cleanup can fail, observe the caller's outcome. If the flow uses
  `values({ preventCancel: true })` to resume reading, check the remaining
  chunks through completion. Include an ordinary full read as a control. See
  `src-whatwg-streams-async-iterator` §4.2.5.

- When an existing `for await...of` loop adapts a synchronous iterator that
  returns promise values, test rejection from a live item and from a terminal
  result if the source can produce both. Both can reject the consumer. A
  rejected terminal result can do so without calling the iterator's `return`
  method. Check the observed error and source cleanup separately, with normal
  completion and a consumer interruption as controls. See
  `src-ecma262-async-from-sync-iterator`.

- When a PowerShell pipeline selects its first record, verify what the receiver
  gets and any work the producer promises to finish. With a streaming producer,
  `Select-Object -First 1` can stop it before its `end` block runs. Compare
  with `-First 1 -Wait`, which can deliver the same record while the producer
  processes the remaining inputs. If the function owns a resource, check its
  state after both paths. In PowerShell 7.3 or later a `clean` block runs
  on this early stop. See
  `src-microsoft-windows-powershell-51-select-object-wait`,
  `src-microsoft-powershell-76-select-object-wait` and
  `src-microsoft-powershell-76-advanced-function-clean`.
- When a .NET helper checks the count of an `IEnumerable<T>` before
  delivering its items, test a collection with a count property and a source
  that permits one traversal. Record both outputs of `TryGetNonEnumeratedCount`.
  A `false` result with a count of zero leaves the size unknown. Calling
  `Count()` to obtain it can consume the source before the receiver gets an
  item. Track count-property calls, enumerations and the actual items received
  in order, including duplicates. If the count is optional, verify that a
  single pass still delivers the items when the size is unknown. See
  `src-dotnet-10-linq-try-count` and `src-dotnet-10-linq-count`.

- When an existing Python consumer pairs inputs with `zip(..., strict=True)`,
  vary which input ends first, and include a complete equal-length run. The
  iterator can yield paired values before raising `ValueError`, and
  it can consume an unpaired item while detecting the mismatch. An early stop
  may never reach that check. Observe already emitted results and what each
  source consumed. If the flow promises validation before publication, check
  that separately. See `src-python-312-builtin-zip` and
  `src-python-pep-618-strict-zip`.

- When an existing binary file writer promises a fixed offset, exercise
  the actual open mode and write call. Include an append-mode case if the
  flow can use one. A successful write count can match while the bytes go
  to the end of the file. After closing the writer, read back both the
  intended offset and the suffix, with an ordinary positional write as a
  control. Verify any promised crash durability separately. See
  `src-nodejs-24-fs-positional-write` and `src-python-312-open-modes`.

- When a Python helper uses `hashlib.file_digest()` to verify binary input,
  compare the resulting digest with one calculated over the exact bytes
  promised to the consumer. Include a fresh binary reader and, if the
  flow can receive a partially consumed reader, test that path with the
  supported reader types. In the tested CPython implementation, readers
  at the same offset can hash different byte ranges. Treat the reader's
  state after the call as unknown. Use a separate reader for later
  consumption when the flow needs one. See `src-python-312-hashlib-file-digest`.

- When a Python consumer promises to process each underlying file once,
  test two names for one regular file using a hard link, and a separate
  byte-for-byte copy on a filesystem that supports hard links. The linked
  names can have distinct resolved paths, and all three can yield the
  same digest. Compare the existing files with `Path.samefile()` and
  verify that the consumer processes the linked file once and the copy
  once. If an input can be missing, check how the consumer handles the
  failed identity comparison. See `src-python-312-pathlib-file-identity`.

- When a Python consumer uses an earlier `os.scandir()` entry to decide
  how much of a file to read later, exercise a supported change after
  enumeration. A retained `DirEntry.stat()` result can keep the old size.
  Compare it with fresh `os.stat(entry.path)` and the bytes the consumer
  gets when it reopens the path. Include an unchanged file and the
  missing-file path when supported. If file changes can race the read,
  verify the opened handle and concurrency separately. See
  `src-python-312-direntry-stat-cache`.

- When an existing threaded Python workload uses `functools.lru_cache()`
  and depends on avoiding repeated work, exercise overlapping calls for
  the same cold key. Hold the first computation before it returns, then
  observe whether the second enters the wrapped function. The cache can
  stay coherent while the wrapped function runs more than once. Verify
  each caller's result, count the work that actually ran, and check a
  later warm lookup as a control. Observe any promised effects separately.
  See `src-python-312-lru-cache-concurrent-miss`.
- When an existing .NET component uses `Lazy<T>` with a supplied
  `valueFactory` and promises recovery from an initialization error, make
  the factory fail once under the configured thread-safety mode. Correct
  the condition and read `Value` again on the same instance. Count actual
  factory calls and verify the value or error the caller receives.
  `ExecutionAndPublication` caches a factory exception and rethrows it
  on later reads. `PublicationOnly` does not cache the exception, so
  a later read can evaluate the factory again. Include an initially
  successful factory as a control. See
  `src-dotnet-10-lazy-thread-safety-factory-errors`.

When an existing PowerShell pipeline passes a collection as one object
through `Write-Output -NoEnumerate`, read the downstream records and
their values. Wrapping the command in parentheses can enumerate the
collection again. In Windows PowerShell 5.1, explicitly naming
`-InputObject` can also enumerate it. Verify the positional argument on
that edition and check the same contract on each supported edition.
Include ordinary enumeration as a control.
See `src-powershell-51-write-output-noenumerate` and
`src-powershell-76-write-output-noenumerate`.

When a .NET `PriorityQueue<TElement,TPriority>` consumer requires
first-in-first-out order within a priority, include several equal
priorities and a distinct priority in the fixture. The queue's default
contract permits ties in a different order. Use an explicit secondary
sequence when ordering ties matters. Compare the actual dequeue results
and verify the empty state after consumption.
See `src-dotnet-10-priorityqueue-equal-priorities`.

When a refactor reuses a native JavaScript `RegExp` in a predicate for
independent records, run the same inputs twice and verify which records
each call returns. Built-in `test()` with `g` or `y` uses the expression's
`lastIndex`. Success can advance the cursor and failure can reset it.
Include repeated matches, a nonmatch and the next input. If the caller
intentionally retains a cursor for scanning, verify the reported positions
and the reset behavior for that contract. See `src-ecma262-regexp-cursor-state` §22.2.7.2.

When an existing JavaScript change replaces `sort()` with `toSorted()`
and the consumer distinguishes holes from explicit `undefined`, compare the
length, ordered values and own indexed slots. For ordinary sparse arrays,
`sort()` leaves holes at the end, while `toSorted()` fills those positions with
`undefined` in its result. Check which indexes the real consumer visits and
verify the copied sort leaves its input intact. Include a dense array with
explicit `undefined` as a control. See `src-ecma262-stable-array-order` and
`src-ecma262-array-copy-sort-holes`.

When Rust code hands an existing `VecDeque` to a slice-based consumer,
force a wrapped buffer in verification. `as_slices()` can expose the logical
sequence across two slices in order. Pass both to a consumer that accepts
separate pieces, or use `make_contiguous()` when the caller can reorganize
the buffer and requires one slice. Compare the receiver's full order and
length. If the returned mutable slice is used, read back its effect on the
deque. See `src-rust-195-vecdeque-as-slices` and
`src-rust-195-vecdeque-make-contiguous`.

When Rust code uses `Option::take_if()` with a mutable predicate, exercise
a false predicate that changes a stored value. The option can retain the
changed value while the caller receives `None`. Verify both retained state
and consumer output. If rejection must preserve the value, evaluate the
condition through an immutable borrow and take it only after the condition
passes. Include an empty option and a successful take as controls.
See `src-rust-195-option-take-if`.

- When a JavaScript consumer encodes into a fixed byte view with
  `TextEncoder.encodeInto()`, advance the source by `read` UTF-16 code units
  and forward only `written` bytes. Include a supplementary character and a
  view too small for its complete UTF-8 bytes. Handle a zero-progress result
  according to the existing receiver contract. Verify the resulting bytes
  and the untouched suffix with a sufficiently sized control. See
  `src-whatwg-encodeinto-progress`.

- When a Rust consumer uses `BTreeMap::split_off`, read the original and
  returned maps after a boundary that exists and one between keys. The
  returned range starts at the boundary key when present. Compare ordered
  key-value pairs in both owners and an empty-result control. Verify where a
  moved value is subsequently consumed or mutated. See
  `src-rust-195-btreemap-split-off`.

- When an existing Python consumer retains a group from `itertools.groupby`,
  collect its needed values before advancing the outer iterator. A group
  shares the source cursor. Exercise advancement past a partially read group
  and verify that an earlier materialized copy still contains its values.
  Include a repeated key after a different key when the consumer relies on
  contiguous grouping. See `src-python-312-itertools-groupby`.

When an existing Node.js launcher forwards arguments, observe
`process.execArgv` and the application arguments after the executable and
script entries in `process.argv`. A Node-specific option before the
entry point and an application token with the same spelling after it
reach different arrays. Check explicitly forwarded tokens at the child
consumer. See `src-node-2414-process-execargv` and
`src-node-2414-process-argv`.

## 5. Libraries and toolchain are not style accessories

The canonical owner for dependency selection, lockfiles, security, license, provenance and upgrade lifecycle is [Dependency and Software Supply-Chain Baseline](dependency-supply-chain-baseline.md). For consequential or difficult choices use [External Solution Evaluation](../playbooks/external-solution-evaluation.md). Start from a suitable existing module, platform/standard library or already-installed package; choose a new one only for a demonstrated requirement. Confirm current official support, actual API/compatibility, transitive/security/licensing/maintenance implications and rollback path for the product's precise environment.

Use repository-owned formatters, linters, typecheckers, build/test tools and package manager; don't add a competing formatter or package manager merely to enforce this Standard. Changing tool versions, lint policies or lockfiles is a separate affected scope with its own checks.

When a portable PowerShell wrapper runs a native executable before a
dependent step, verify a documented failure code and a success code in
each supported host and preference setting. Capture `$LASTEXITCODE`
immediately and check whether the dependent step ran. A later native call
can overwrite `$LASTEXITCODE`. Use the saved value for the decision.
Windows PowerShell 5.1 continued after a nonzero exit with
`$ErrorActionPreference = 'Stop'`. The tested PowerShell 7 also continued
with the native error preference disabled. Enabling
`$PSNativeCommandUseErrorActionPreference` applied the configured error
action. Apply the executable's documented exit contract. See
`src-microsoft-powershell-native-exit-preference` and
`src-microsoft-powershell-last-exit-status`.

## 6. Refactor/cleanup safely and prove the outcome

Before a behavior-preserving refactor, establish a meaningful existing test/characterization or other executable behavior evidence. Use focused incremental changes; check public API/signature/type/serialization, dynamic import/route/registry jobs, persistence/security, path/build/test wiring and consumer compatibility. Treat generated files according to their source generator, not hand edits that disappear on rebuild. If a required migration or breaking change is authorized, sequence producers and consumers explicitly and keep a rollback/forward-fix path proportionate to the risk.

For a behavior change, test the new expected contract first when meaningful; for a pure rename, run the existing behavior tests and tooling that would catch broken references. Unit tests alone do not prove runtime registrations, package consumption, authorization, accessibility, device behavior or Production state. Choose the smallest reliable evidence set under [Testing and Release Quality](testing-release-quality-baseline.md) and [Verification Definition of Done](../policies/verification-definition-of-done.md); include relevant negative, edge and integration cases.

Review with a concrete failure mode, effect and correction. Report what actually ran and what remains unverified. No blanket “everything correct” claim from lint, typecheck or a short test run.

When refactoring a helper that passes through a URL with an exact query
representation contract, compare both the received request target and the
parsed parameter list. Mutating its `URLSearchParams` can reserialize the
query even when the decoded values and their order stay equal. Include a
space and a literal plus in the fixture. Check the bytes at the receiver
for any promised pass-through behavior. See `src-whatwg-url-search-params`
§§5 and 6.2.

When refactoring a JavaScript interface that promises a stable read-only
snapshot, read representative nested values at its consumer before and
after the producer changes its original data. Try the consumer mutations
that matter to the contract. `Object.freeze()` fixes the object's own
property descriptors. A nested object can remain shared, and a frozen
`Map` or `Set` can still change its entries. Verify the promised values and
available operations at the consumer. See `src-ecma262-object-freeze`
and `src-ecma262-keyed-collection-mutation`.

When a JavaScript consumer promises a fixed batch from a mutable `Map`,
verify the delivered keys, values and order across one callback that
changes the map. A live iterator can see updates to an unvisited entry,
skip a removed entry or visit a new entry, including a reinserted key.
Compare with a no-mutation control. For a fixed batch of primitive pairs,
materialize the entries before the first mutating callback and verify that
the consumer receives the original values once in order. See
`src-ecma262-keyed-collection-mutation`.

## Applicability, exceptions and adoption

New or changed code uses the repository's current conventions without bulk rewriting legacy files. Existing products are **not** required to re-layout or rename entire codebases to adopt this baseline. When conventions conflict, resolve against local active architecture and higher-priority security/data contracts; record an intentional durable exception where future contributors would otherwise repeat the debate. Universal stylistic preferences are not sufficient grounds for a breaking migration.

When a Python CLI promises to preserve an existing output after argument
validation fails, exercise the normal rejected command with owned output
bytes. A writable argparse.FileType conversion opens the path during parsing
and may already truncate it before a later option fails. Keep the output
path unmodified until validation is complete where the CLI requires that
boundary. Read exact bytes after rejection and after a successful
invocation. See `src-python-312-argparse-filetype-output`.

When a Python worker uses WeakKeyDictionary for identity-sensitive receipts,
exercise equal but distinct keys. Verify which actual key remains after
updating the value and which receipt survives when the original key is
released. Use an owned object lifetime and an explicit live-key control. See
`src-python-312-weakkey-equal-key-lifetime`.

## Agent context contract

```json agent-context
{
  "units": [
    {
      "id": "code-task-owner-and-contract",
      "type": "decision-question",
      "text": "For code work, inspect local conventions, owning flow, callers and public contracts; identify requested outcome, affected invariants and meaningful tests. Follow pb-code-change-workflow for non-trivial work; review does not authorize edits.",
      "source": "std-code-quality-organization-baseline",
      "covers": ["change-completeness"],
      "activate_when": ["archetype:code-change"],
      "force": "must",
      "phase": ["planning"],
      "priority": 90
    },
    {
      "id": "code-craft-implementation",
      "type": "constraint",
      "text": "Use project-owned naming, modules, folder layout, formatting and package tools. Preserve explicit domain boundaries, types, errors and side effects; avoid speculative helpers, ambiguous units and unrelated cleanup.",
      "source": "std-code-quality-organization-baseline",
      "covers": ["change-completeness"],
      "activate_when": ["archetype:code-change"],
      "force": "must",
      "phase": ["implementation"],
      "priority": 90
    },
    {
      "id": "code-craft-verification",
      "type": "verification",
      "text": "Verify affected behavior and consumers with actual repo tests, formatting/lint/type/build and risk-specific integration gates; check edge/negative/error paths and report each unrun gate honestly.",
      "source": "std-code-quality-organization-baseline",
      "covers": ["change-completeness"],
      "activate_when": ["archetype:code-change"],
      "force": "must",
      "phase": ["verification"],
      "priority": 90
    },
    {
      "id": "code-organization-safety",
      "type": "constraint",
      "text": "For code renames, moves, deduplication or refactors, trace static/dynamic consumers, exports/routes/config/tests and generated/build paths. Preserve behavior, data and access contracts; migrate breaking paths deliberately, not as incidental cleanup.",
      "source": "std-code-quality-organization-baseline",
      "covers": ["change-completeness"],
      "activate_when": ["archetype:code-organization"],
      "force": "must",
      "phase": ["planning", "implementation", "verification"],
      "priority": 95
    }
  ]
}
```
