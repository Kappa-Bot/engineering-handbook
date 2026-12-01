---
id: pb-architecture-data-review
kind: playbook
status: active
owner: engineering
version: "0.9"
applies_to:
  - architecture-changes
  - data-model-changes
  - persistence-changes
sources:
  - src-sqlite-pragma-defer-foreign-keys
  - src-sqlite-pragma-application-id-file-header
  - src-node-2414-dirent-recursive-parent-path
  - src-python-312-sqlite-cursor-row-factory
  - src-rust-195-btreemap-append-owner
  - src-cpython-3122-sqlite-row-name-lookup
  - src-dotnet-10-hashset-lookup-stored-value
  - src-python-312-threading-local-data
  - src-cpython-3122-threading-local-slots
  - src-nist-ssdf-11
  - src-madr
last_verified: 2026-08-15
review_due: 2027-02-15
---

# Architecture and Data Review

Use this playbook for changes that alter durable boundaries, persistence, tenancy, important domain invariants, integrations or reusable-core extraction.

## 1. Start from the product invariant

Write the concrete behavior that must remain true.

Avoid beginning with a technology choice.

## 2. Map authoritative owners

When an owned SQLite format uses application_id, compare the actual file header and a reopened reader as well as the writer's pragma result. Verify uncommitted and rolled-back settings separately from the committed value. Preserve the independent user_version field and check the existing business rows in the intended environment. See `src-sqlite-pragma-application-id-file-header`.

When an existing recursive Node readdir consumer receives Dirent objects, bind each basename to its own parentPath before opening a file. Exercise same-named files in separate owned directories. Read the actual bytes at each resulting path and check the nonrecursive receiver when it is also supported. See `src-node-2414-dirent-recursive-parent-path`.

When a .NET set supplies the retained value for a lookup, verify the value actually returned by `HashSet<T>.TryGetValue()`. A configured comparer can accept an equal probe with a different spelling or object reference. Check the receiver preserves the stored value when the contract requires it. See `src-dotnet-10-hashset-lookup-stored-value`.

For each affected concern, identify:

- source of truth;
- who may write;
- who may read;
- derived copies/caches;
- retry/reconciliation behavior;
- historical/audit requirements.

## 3. Inspect donors before inventing

Search current repo → handbook → mature internal repos.

For transversal work, compare donors only when their context is close enough to improve the decision. Do not copy provider-specific mechanics without checking fit.

## 4. Challenge complexity

For each new abstraction/service/table/queue/package ask:

- what present requirement forces it?
- what fails without it?
- can the boundary remain local until a second consumer exists?
- does the abstraction remove meaningful duplication or only rename it?

## 5. Review data failure modes

When a SQLite operation deliberately defers foreign-key enforcement, verify the rows at the end of the actual transaction. Check the repaired commit and rollback paths and observe the deferral flag in the next transaction before relying on it again. See `src-sqlite-pragma-defer-foreign-keys`.

When a Python SQLite reader changes the connection row_factory, verify which cursor created each result. A connection change supplies the initial factory for new cursors. Read typed values through cursors opened before and after the change, and check any cursor-level override used by the receiver. See `src-python-312-sqlite-cursor-row-factory`.

When a Rust BTreeMap hands its entries to another map through append, verify both resulting owners. The donor becomes empty and its value is used at an overlapping key. Read the actual ordered entries and confirm the contract for the collision and unaffected ranges. See `src-rust-195-btreemap-append-owner`.

Cover, where applicable:

- duplicates/retries;
- partial writes;
- stale derived state;
- race/conflict behavior;
- destructive history loss;
- migration rollback/forward-fix;
- seed/reset safety;
- external provider outage.

When an existing Python worker design relies on per-thread state, inspect
how each field is stored on the shared `threading.local` instance. On a
subclass, a field declared in `__slots__` is shared across threads. Compare
an ordinary thread-local attribute with the slot in a controlled handoff
and read the values at each actual worker. See
`src-python-312-threading-local-data` and
`src-cpython-3122-threading-local-slots`.

When a CPython SQLite consumer reads sqlite3.Row fields by name, verify
distinct aliases and the delivered values. Include a query whose aliases
differ only in case alongside a distinct-alias control. Read both positions
and names to establish exactly which values the consumer can recover. See
`src-cpython-3122-sqlite-row-name-lookup`.

## 6. Record durable decisions

Use `templates/decision.md` when the choice would otherwise be rediscovered.

## 7. Verify

Run the smallest evidence set that can falsify the risky assumptions:

- domain/unit tests for invariants;
- database/policy tests for data isolation;
- migration verification;
- integration/E2E for boundary crossing;
- explicit environment check for real external systems.

Report anything not run.
