---
id: std-architecture-data-integrity-baseline
kind: standard
status: active
owner: engineering
version: "0.54"
applies_to:
  - application-repositories
  - services
  - data-backed-products
sources:
  - src-sqlite-pragma-encoding-initial-database-write
  - src-rust-195-iterator-zip-unpaired-progress
  - src-sqlite-pragma-index-xinfo-keys
  - src-sqlite-unique-constraints-null-distinct
  - src-sqlite-pragma-query-only-scope
  - src-python-312-defaultdict-read-init
  - src-python-312-dataclasses-replace-init-false
  - src-python-312-asyncio-shield-ownership
  - src-python-312-sqlite-executemany-returning
  - src-cpython-3122-sqlite-executemany-loop
  - src-ecma402-intl-mathematical-value
  - src-ecma402-format-to-parts-decimal
  - src-sqlite-select-limit-finite-scope
  - src-nist-ssdf-11
  - src-madr
  - src-rfc-9110
  - src-w3c-indexeddb-2-transaction-lifetime
  - src-dotnet-10-enum-tryparse
  - src-dotnet-10-enum-isdefined
  - src-dotnet-10-datetimeoffset-equality
  - src-python-312-date-isocalendar
  - src-dotnet-10-isoweek
  - src-python-312-datetime-fold-comparison
  - src-python-312-zoneinfo-fold
  - src-postgresql-19-serialization-failures
  - src-sqlite-create-table-constraints
  - src-sqlite-unique-partial-index
  - src-sqlite-strict-any
  - src-sqlite-built-in-collation
  - src-sqlite-conflict-algorithms
  - src-sqlite-upsert
  - src-sqlite-direct-change-count
  - src-sqlite-trigger-update-of
  - src-sqlite-compound-select-except
  - src-sqlite-pragma-data-version
  - src-sqlite-row-values
  - src-sqlite-deferred-result-projection
  - src-sqlite-cte-materialization-hints
  - src-sqlite-recursive-union-row-identity
  - src-sqlite-aggregate-order
  - src-sqlite-left-join-null-extension
  - src-sqlite-bare-aggregate-maximum
  - src-sqlite-344-aggregate-order-introduction
  - src-sqlite-expression-index-matching
  - src-sqlite-explain-query-plan
  - src-python-312-sqlite-executescript
  - src-python-312-sqlite-progress-handler
  - src-sqlite-interrupted-operation
  - src-ecma262-json-stringify
  - src-sqlite-foreign-keys
  - src-sqlite-null-membership
  - src-sqlite-savepoints
  - src-sqlite-wal-snapshot-isolation
  - src-python-312-csv-dictreader-fields
  - src-cpython-3122-csv-dictreader-zip
  - src-powershell-51-export-csv-first-object
  - src-powershell-76-export-csv-first-object
  - src-powershell-51-export-csv-use-culture
  - src-powershell-51-import-csv-use-culture
  - src-powershell-76-export-csv-use-culture
  - src-powershell-76-import-csv-use-culture
  - src-rfc-4180-csv-records
  - src-rfc-1952-gzip-members
last_verified: 2026-11-30
review_due: 2027-02-15
---

# Architecture and Data Integrity Baseline

## Purpose

Define the minimum cross-repository architecture/data discipline without prescribing a universal framework, database, cloud, monorepo layout or backend topology.

The Standard favors explicit boundaries and truthful state over premature abstraction.

## 1. Name sources of truth

For each durable concern that can materially diverge, the repository MUST identify the authoritative source of truth.

Typical concerns include identity, authorization, product/domain state, billing, files, configuration, schedules, audit records and deployment state.

Duplicated representations MAY exist for caching, denormalization, search or integration, but their ownership and reconciliation semantics MUST be clear.

See `pat-source-of-truth-boundaries`.

## 2. Keep domain decisions out of incidental UI state

Business invariants that affect permissions, money, history, scheduling, entitlements, inventory, reporting or external behavior MUST NOT exist only as presentation conditions.

Place durable rules behind a boundary that can be verified independently from a particular screen.

The exact architecture is repo-local: server functions, domain services, database constraints/RLS, RPCs, application services or another appropriate mechanism may satisfy the requirement.

When a .NET consumer uses `Enum.TryParse` for a domain value, compare
parse success with the value the consumer actually accepts and applies.
Test a permitted member and an unknown name. A numeric string can parse
to an unnamed value within the underlying type’s range. Where the contract
admits flag combinations, try a permitted combination with no named
constant if one exists. `Enum.IsDefined` returns false for that value.
Include a bit outside the permitted set when available and verify the
consumer’s outcome for each case. See `src-dotnet-10-enum-tryparse` and
`src-dotnet-10-enum-isdefined`.

## 3. Prefer the smallest architecture that is honest

Do not introduce a backend, queue, event bus, repository abstraction, generic platform package or distributed component solely because it may be useful later.

Likewise, do not keep a local/mock implementation after the product claims durable production behavior if that implementation can create false confidence.

Complexity is justified by a current invariant, verified scale need, security boundary, integration need, operability need or demonstrated reuse.

## 4. Generalization requires consumers

A product-specific implementation SHOULD remain product-specific until another real consumer or strong independent evidence demonstrates a stable reusable boundary.

Do not extract a generic core merely because names can be parameterized.

When reuse emerges, identify:

- what is genuinely common;
- what remains tenant/product/domain policy;
- compatibility/versioning expectations;
- migration path for existing consumers;
- what evidence demonstrates the abstraction is better than duplication.

## 5. Data integrity before convenience

For an owned SQLite format that chooses its encoding, verify the setting before the first schema write and read the written header and text after reopening. An attempted encoding change after creation can be ignored. Verify the actual encoding when choosing the expected receiver. See `src-sqlite-pragma-encoding-initial-database-write`.

When Rust zip pairs two stateful iterators and one can end early, check delivered pairs and each underlying reader's progress separately. A short right input can consume one unmatched left item. Compare completing the zip with stopping immediately after the final expected pair. See `src-rust-195-iterator-zip-unpaired-progress`.

When an existing SQLite inventory reads index_xinfo, verify the key flag on each reported column. Auxiliary columns can appear alongside declared keys. Include a rowid table and an ordinary composite WITHOUT ROWID control and confirm the metadata through the expected row receiver. See `src-sqlite-pragma-index-xinfo-keys`.

When a SQLite report projects distinct values of a nullable unique key, verify stored rows and projected distinct values separately. A `UNIQUE` constraint can admit several NULLs; `SELECT DISTINCT` groups those NULL values into one projected result. Check the non-NULL duplicate rejection if the constraint is part of the data contract. See `src-sqlite-unique-constraints-null-distinct`.

When a SQLite check uses PRAGMA query_only, verify the result on that connection. Read a valid query, the rejection of a write on the configured handle and committed data from a separately authorized writer where that topology is supported. Keep the claim scoped to the SQLite connection and observed rows. See `src-sqlite-pragma-query-only-scope`.

When a Python data contract uses `dataclasses.replace()`, verify the replacement's derived values at the consumer. Fields declared with `init=False` are initialized by the new object's construction logic when applicable. Check the result if the source instance changed such a field after construction, and verify any rejected attempt to pass it explicitly. See `src-python-312-dataclasses-replace-init-false`.

Where data has operational, financial, legal, security or historical meaning:

- invalid state transitions MUST be rejected rather than silently normalized;
- destructive operations SHOULD be replaced by status/revocation/void/audit semantics when history matters;
- generated identifiers/tokens MUST have documented uniqueness/security requirements;
- idempotency SHOULD be used for retried external or mutation workflows where duplicate effects are harmful;
- migrations MUST be treated as executable changes to production state, not ordinary source edits;
- seed/reset tooling MUST be scoped so Production cannot be reset accidentally.

When an existing .NET contract preserves the supplied UTC offset, test
two values for the same instant with different offsets. Read both back
through the actual consumer and check the local date and time and the
offset. `DateTimeOffset.Equals` compares instants. Use `EqualsExact` or
compare the local value and offset explicitly for this check. If the
consumer keys or deduplicates the records, verify that both survive
where the contract treats them as distinct. Check original text or zone
identity separately when the contract requires it. See
`src-dotnet-10-datetimeoffset-equality`.

When an existing Python consumer uses `datetime` keys to deduplicate by
instant, exercise both occurrences of a repeated local time. Use aware
values with the same `tzinfo` object and distinct `fold` values. They
can compare equal and share a dictionary key even when their UTC instants
differ. Check the exact records the consumer keeps with its instant keys,
for example by converting both values to UTC before comparison. Include
an unambiguous control. If the contract preserves the local occurrence,
verify that separately after conversion back to the intended zone. See
`src-python-312-datetime-fold-comparison` and `src-python-312-zoneinfo-fold`.

When an existing calendar groups records by ISO week, verify the ISO
week-numbering year and week together at the consumer. Dates in late
December can belong to the next ISO year, and early January dates can
belong to the previous one. Include both boundaries and a midyear
control, then compare the exact week labels and record membership.
If the consumer reconstructs dates, verify the round trip from ISO year,
week and weekday to the original date. See `src-python-312-date-isocalendar`
and `src-dotnet-10-isoweek`.

When an existing Python caller shields a separately owned task, keep the
task referenced and verify its actual terminal receipt. Exercise caller
cancellation with the producer still pending, its later delivery and
producer-origin cancellation. Compare an ordinary await. The caller can
receive CancelledError while the shielded work remains active. Check
delivery or durable readback at the owner wherever the operation makes that
claim. See `src-python-312-asyncio-shield-ownership`.

When a PostgreSQL Serializable operation already retries SQLSTATE `40001` (`serialization_failure`), start a fresh transaction and rerun the reads and application logic that choose statements and values. Use a controlled conflict that changes a read-dependent decision. Check the committed outcome and the failure reported when the caller reaches its attempt limit. If the operation triggers an external effect, verify that retrying an aborted attempt cannot duplicate it. Record delivery separately from the database commit. [PostgreSQL §13.5](https://www.postgresql.org/docs/19/mvcc-serialization-failure-handling.html).

When checking SQLite connection setup that promises foreign-key enforcement,
read back `PRAGMA foreign_keys` on the connection that performs the write.
SQLite leaves the setting unchanged when a transaction is already open,
even if the assignment reports no error. If the driver can start a
transaction during setup, compare that order with setup before the
transaction. In an isolated fixture with an immediate foreign key, check
whether a missing-parent insert is rejected and which rows a separate
connection sees after rollback. See `src-sqlite-foreign-keys` §2.

When related SQLite keys use different collations or affinities, exercise
the actual foreign-key constraint and the query that reads the relationship.
SQLite uses the parent key's collation for text and applies the parent key's
affinity to the child value for the constraint comparison. Check the exact
child value stored after acceptance and the values delivered to the consumer.
Include a known match and a value that the configured parent rejects. See
`src-sqlite-foreign-keys` §1.

When an existing SQLite transaction uses deferred foreign keys, verify
enforcement on the tested connection before starting the transaction.
Use a fixture where a write succeeds with an unresolved reference. Observe
the rejected `COMMIT` and whether the transaction remains open. Read the
committed rows from a separate connection after the failed commit and again
after the application's supported repair and successful commit or rollback.
Record the statement result and committed result separately. See
`src-sqlite-foreign-keys` §§2 and 4.2.

When an IndexedDB workflow reports an `add()` or `put()` as saved, read
the key from `request.result` in its `success` handler. Record the
transaction's terminal `complete` or `abort` event. A successful request
can belong to a transaction that later aborts and rolls back its writes.
In a fixture, abort after a request succeeds and let a matching transaction
complete in a separate run. After each terminal event, read the affected
keys and values in a fresh transaction and check what the consumer sees.
See `src-w3c-indexeddb-2-transaction-lifetime`, sections 2.7.1 and 5.4–5.5.

When a Python 3.12 SQLite write uses `executescript()` with earlier work
still pending, verify the configured `autocommit` mode. Under
`LEGACY_TRANSACTION_CONTROL`, the call commits the pending transaction
before the script starts. Use an earlier pending write, a script that fails
after a successful statement, and a successful script followed by commit.
Read the exact rows from a separate connection before the script, after
the error and after the caller's rollback. Include a script-local `BEGIN`
where used to check which earlier work was already committed. With an
existing transaction under `autocommit=False`, a script without transaction
statements does not implicitly commit it. See `src-python-312-sqlite-executescript`.

When a SQLite workflow deletes a parent and its children in one deferred
foreign-key transaction, test the declared `ON DELETE` action with an
initially valid pair. With `RESTRICT`, deleting the parent first fails
while the child references it. With `NO ACTION`, the parent delete can
succeed and leave a reference that must be resolved before commit. Check
both rows after the parent delete and after the transaction ends. Use a
child-first deletion as a control. See `src-sqlite-foreign-keys` §4.3.

When an existing SQLite reconciliation tests whether known keys are
absent from an exclusion list, include a matching key, a nonmatch, an
empty list and a list with `NULL`. A `NULL` on the right of `NOT IN` can
make a nonmatch evaluate to `NULL`, which `WHERE` drops. Compare
the exact reported keys with the known fixtures. If a `NULL` exclusion
means no key, verify a correlated `NOT EXISTS` or an explicit non-null
filter on the exclusion set against that contract. If candidate keys can
be `NULL`, verify their agreed handling separately. See
`src-sqlite-null-membership` §§8 and 10 and
[SQLite's `WHERE` filtering](https://www.sqlite.org/lang_select.html#whereclause).

When an existing SQLite report counts changed column values, include an
`UPDATE` that selects a row already holding the assigned value. Verify the
completed statement's count and any `RETURNING` rows. Compare the exact keys
and values before and after successful commit. The statement count can
include the row whose value stayed the same. Read any promised trigger
effects separately. See `src-sqlite-direct-change-count` and the
[limits of `RETURNING`](https://www.sqlite.org/lang_returning.html#limitations_and_caveats).

When a SQLite `UPDATE OF` trigger must record an update, verify the recorded
key and the old and new values after assigning the watched column and after
an unrelated update. SQLite accepts unknown names in the trigger's column
list and ignores them. A valid name in that list matches an assignment in
`SET` even when the value stays the same. If the contract requires a value
change, test the `WHEN` condition with an equal assignment and, for a
nullable column, transitions to and from `NULL`. The predicate
`OLD.label IS NOT NEW.label` distinguishes those transitions. See `src-sqlite-trigger-update-of`.

When a SQLite reader uses `PRAGMA data_version` to decide whether to refresh
its data, compare successive readings on that same connection. Commit a
change on a second connection and check that the reader sees a different
version and the expected keys and values. Then commit a change on the
reader's own connection and verify how its own write reaches the consumer
while the version stays the same. Roll back a write on the second connection
and check that the reader's version and rows stay the same. See `src-sqlite-pragma-data-version`.

When a SQLite reader supports cancellation through a progress handler,
interrupt an ordered query after the consumer has received a few known
rows. Compare that prefix and the terminal `SQLITE_INTERRUPT` with a run
that exhausts the cursor. Check how the consumer reports the partial
result. Remove the test handler and verify the next query on the same
connection. If the same mechanism can interrupt a write inside an explicit
transaction, check whether the transaction is still open and which earlier
writes remain before retrying. See `src-python-312-sqlite-progress-handler`
and `src-sqlite-interrupted-operation`.

When an existing SQLite multi-row statement can hit a uniqueness constraint,
check what remains after an error under the chosen conflict algorithm. `ABORT`
backs out changes made by that statement and keeps work from earlier statements
in the transaction. `FAIL` can leave changes made before the conflict in the
failed statement pending. Put the conflict between two otherwise valid rows in
an isolated fixture. Record the error and pending rows, then use a separate
connection to verify which rows are visible before and after the workflow's
intended commit or rollback. See `src-sqlite-conflict-algorithms`.

When an existing SQLite parent write must preserve its dependent rows,
test an actual key conflict with foreign keys enabled and existing children.
On a uniqueness conflict, `INSERT OR REPLACE` can delete the old parent
before inserting its replacement, applying `ON DELETE CASCADE`. An
`ON CONFLICT ... DO UPDATE` that updates non-key values can preserve the
children. Both statements can return the same parent and direct change
count. Read the parent and expected child rows from a separate connection
after commit. Where the workflow relies on rollback, also read back the
original rows after rollback. See `src-sqlite-conflict-algorithms`,
`src-sqlite-foreign-keys` §4.3, `src-sqlite-upsert` and
`src-sqlite-direct-change-count`.

In existing SQLite workflows that use nested savepoints, observe the
writer's transaction state and read the committed values from a separate
connection after a successful `RELEASE`. An inner `RELEASE` leaves the
enclosing transaction open. Exercise outer rollback of the released changes
and confirm visibility after a successful outer `COMMIT` on a separate
run. Where a `SAVEPOINT` starts the transaction, releasing it commits if
that release closes the outermost transaction. See `src-sqlite-savepoints`
§§2–3.

When an existing SQLite WAL operation reads before writing in the same
transaction, use a separate connection to commit a change that alters the
write decision. Record the extended result when the read transaction tries
to write. After `SQLITE_BUSY_SNAPSHOT`, check that the open transaction
still reads its old snapshot. For a supported retry, verify that it ends the
stale transaction, repeats the reads and recomputes the decision in a fresh
transaction. Check the committed result from the separate connection. See
`src-sqlite-wal-snapshot-isolation`.

For APIs that already use `If-Match` on writes, check the current
representation after normal request checks and before mutation effects.
Concrete entity tags match only when both are strong and their opaque values
are identical. `*` checks whether a current representation exists.
Verify the documented response behavior and confirm a rejected precondition
adds no mutation effects. If the API acknowledges an already-applied change,
verify it adds no second effect. To establish lost-update protection, verify
that the version check remains effective at the authoritative commit boundary.
Use authorized competing writes with the same starting strong tag and inspect
the final persisted state and durable effects.
See `src-rfc-9110` §§8.8.3.2, 13.1.1 and 13.2.1.

For APIs that already use `If-None-Match: *` for create-if-absent writes,
verify absence of a current representation at the authoritative create
boundary after normal request checks. For an otherwise valid write with a
failed condition, verify `412 (Precondition Failed)`. With authorized
competing creates for the same target, inspect the final representation and
durable effects. When the fixture starts without a current representation
and a create request succeeds, verify exactly one committed creation and its
intended effects, even if both clients previously observed absence. When the
target already has a
current representation, verify zero new creations and preservation of that
representation and its durable effects.
See `src-rfc-9110` §§13.1.2 and 13.2.

When an existing CSV export promises a record count or record set, parse the
completed file using its declared delimiter, quoting and header rules.
A quoted field can span physical lines. Compare the parsed records and
representative field values with the promised data after accounting for the
header. Include a multiline field when the contract permits one. Record
which consumer parsed the file when compatibility with that consumer is
part of the claim. See `src-rfc-4180-csv-records` §§2–3 for the common CSV
form and its header convention.

When a Python CSV importer promises one value per named column, check
name uniqueness before mapping the rows with `csv.DictReader`. Use the
actual names, whether taken from a header or supplied explicitly. Repeated
names can cause a later column to replace an earlier value. A short row
can also apply `restval` to a repeated name. Exercise distinct values, a
short row and a valid unique-column control, and verify which rows reach
the consumer. See `src-python-312-csv-dictreader-fields` and `src-cpython-3122-csv-dictreader-zip`.

When a PowerShell `Export-Csv` handoff writes a new file with specific
columns, check the header against the properties of the first input object. Properties found
only on later objects can be omitted from the file. Export the same records
in both orders and read the header and field values with the intended
importer. If the columns must stay fixed, verify an explicit projection of
the required properties, including a value present only on a later record.
See `src-powershell-51-export-csv-first-object` and `src-powershell-76-export-csv-first-object`.

When a PowerShell CSV handoff uses `Export-Csv -UseCulture`, check the
producer culture and the actual separator at the receiver. Both commands'
`-UseCulture` reads the current culture. If the file crosses locale
boundaries, verify the agreed `-Delimiter` explicitly. Include quoted values
containing separators and read the named properties and field values after
import. A completed default import can still return a different shape.
See `src-powershell-51-export-csv-use-culture` and
`src-powershell-51-import-csv-use-culture` for 5.1, and
`src-powershell-76-export-csv-use-culture` and
`src-powershell-76-import-csv-use-culture` for 7.6.

When an existing `.gz` import or export permits concatenated gzip members,
verify the promised output with the intended consumer. Use two members with
distinct content. Check that the consumer reads through the end of the final
member and produces the combined data in order. With an incomplete final
member, distinguish any records already emitted from successful completion
of the whole file. Check the consumer's documented handling of partial
results. See `src-rfc-1952-gzip-members` §§2.2–2.3.

When a Python consumer relies on a read that preserves a missing key,
exercise both the missing and populated cases. A defaultdict get call
follows ordinary get behavior, while subscript lookup can invoke the factory
and store a new value. Check the actual map and the effect of explicit
initialization. See `src-python-312-defaultdict-read-init`.

## 6. Schema and authorization are part of architecture

When the data platform supports server-side constraints or row/data policies, use them where they materially protect invariants or tenant/user isolation.

When a SQLite query returns a few ordered rows and computes a costly value
only for display, count evaluations with a deterministic fixture function.
Compare the original query with one that applies the function to the rows
selected by an `ORDER BY` and `LIMIT` subquery. Fully read both results
and compare their values and order, including a tie at the cutoff with an
explicit tie-breaker. Record the indexes and query plans. An ordering index
can already limit calls in the original query, and the outer query may still
sort. Measure latency separately if the claim concerns elapsed time.
See `src-sqlite-deferred-result-projection` section 12.1.

When a Python SQLite caller requires rows from a DML statement, exercise its
actual driver and transaction. The Python 3.12 documentation describes
discarded results for executemany(). On the tested CPython 3.12.2 with
SQLite 3.43.1, a single returning input delivered a row and a later batch
binding raised InterfaceError after the first write was visible inside the
transaction. Record the driver's terminal outcome and the committed state
from a separate connection. Include an explicit rollback control and compare
fully consumed per-input execute() where the contract requires returned
rows. See `src-python-312-sqlite-executemany-returning`,
`src-cpython-3122-sqlite-executemany-loop`.

When a SQLite reader promises finite pages, validate the requested
length under its page contract before binding it to `LIMIT`. SQLite
treats a negative limit as unbounded. Exercise a negative value, zero
where allowed and the maximum accepted length. For valid inputs,
compare ordered row identities and counts at the requested offset.
For rejected inputs, verify that the consumer stops before issuing the
query.
See `src-sqlite-select-limit-finite-scope`.

When an existing SQLite query uses a CTE materialization hint, compare
it with the same query without the hint on the supported engine and schema.
Check the exact result rows and any promised order, then inspect the observed
plan and measure the work relevant to the claim. `AS MATERIALIZED` can
fence off flattening and predicate push-down. SQLite can still materialize
a CTE declared `AS NOT MATERIALIZED`. Exercise selective filters and, when
used, repeated references. Fewer evaluations of one expression can coexist
with more work elsewhere in the statement. See
`src-sqlite-cte-materialization-hints` §4.

When an existing SQLite recursive query uses `UNION` to suppress repeats,
check the identity of the complete recursive row. Adding depth to a node
ID can keep the same node at several depths because those rows differ.
Exercise repeated edges and a cycle with an explicit bound in the recursive
term when using depth. Compare the exact node-only result with the exact
node and depth pairs. If the consumer promises one row per node, verify
its final result against that contract. See
`src-sqlite-recursive-union-row-identity` §3.

When an existing SQLite result promises an order within `group_concat`,
verify the exact sequence with tied sort keys, a stable tie-breaker and
relevant null cases. An outer `ORDER BY` orders the result rows. SQLite
3.44.0 added `ORDER BY` after the last aggregate argument to order its
inputs. If a consumer builds the sequence from explicitly sorted rows,
test its final output on the supported SQLite version. Check counts
separately when they are part of the contract. `count(*)` includes all
input rows. `count(label)` and `group_concat(label, ...)` skip null labels.
See `src-sqlite-aggregate-order` and
`src-sqlite-344-aggregate-order-introduction`.

When a SQLite report promises a particular row for each group's maximum,
test a unique maximum and two rows tied for the maximum. With a single
built-in `max()`, a row ID selected as a bare column can come from either
tied row. Check the ID and maximum the consumer receives. If the contract
specifies a tie-breaker, apply it when selecting the row and verify the
expected ID under both tested access orders. See `src-sqlite-bare-aggregate-maximum`.

When an existing SQLite grouped count must keep parents with no eligible
children, test a parent with no children, a parent with only filtered-out
children and a parent with an eligible child whose payload is null. A
`LEFT JOIN` supplies a row with null child columns for an unmatched parent.
Make the child count depend on a non-null child key and verify the exact
reported groups and counts. An eligible-child predicate applied after the
join can remove a zero-child group. Check its placement against the report
contract. See `src-sqlite-left-join-null-extension` and
`src-sqlite-aggregate-order` §3.

When SQLite reconciliation must preserve duplicate occurrences, include
two relations with identical distinct rows and total counts but different
counts for individual keys. `EXCEPT` removes duplicates from its result,
so differences can still be empty in both directions. Compare grouped
counts or signed occurrence deltas using the contract's key and null
semantics. Include a balanced reorder and a changed-key control, then
read the exact discrepant keys and counts.
See `src-sqlite-compound-select-except` §3.

When an existing SQLite result requires an exact integer total, verify
`sum()` at the signed limits and read the result with a consumer that
preserves the full integer. For all-integer or null input, `sum()` can
report intermediate overflow even when the exact final sum fits. Include
empty and all-null controls. Without non-null inputs, `sum()` returns
`NULL` and `total()` returns `0.0`. `total()` uses floating-point
arithmetic. Check the result type and value against the existing contract.
See `src-sqlite-aggregate-order` §3,
[`sum(X)` and `total(X)`](https://www.sqlite.org/lang_aggfunc.html#sumunc).

When an existing SQLite query relies on an expression index, compare
the expression in `CREATE INDEX` with the query's actual `WHERE` or
`ORDER BY` term. SQLite matches the expression apart from minor syntax
differences. For an index on `x+y`, test a query using `y+x` separately
even when the integer results agree. Compare the exact ordered results
and observed index use on the supported runtime and representative
parameters. Recheck after a representative write when the application
updates an indexed value. Use `EXPLAIN QUERY PLAN` as diagnostic
evidence. See `src-sqlite-expression-index-matching` and
`src-sqlite-explain-query-plan`.

When a SQLite keyset query promises `NULLS LAST` on a nullable leading sort
key, test a page ending just before the first `NULL` and another ending
inside the `NULL` group. Even with a unique tie-breaker, a row-value `>`
comparison can yield SQL `NULL`, so the `WHERE` clause skips that row.
Follow the actual cursor through the final empty page. Compare the ordered
IDs with the same filtered, unpaged query on one snapshot, including the
remaining IDs within the `NULL` group. See `src-sqlite-row-values` §2.1
and `pat-api-contract-evolution`.

When a SQLite `ANY` column must preserve the exact spelling of an
identifier, check whether the table is `STRICT` and what type the driver
binds. Use two distinct text spellings of the same number, including
leading zeros, and an integer binding as a control. After a successful
commit, read back the stored values and `typeof(column)` from another
connection. In an ordinary table, `ANY` can convert both text spellings
to the same integer. In a `STRICT` table, `ANY` preserves the text it
receives. See `src-sqlite-strict-any` §3.

When a SQLite unique partial index allows at most one eligible row per
key, start with two rows that share a non-null key outside the index
predicate. Make one eligible, then try to make the other eligible while
the first still qualifies. Record how the configured write handles the
conflict and read back both row IDs and states. Test the handoff by moving
the first row out of scope before admitting the second. Verify which row
qualifies after commit. See `src-sqlite-unique-partial-index` §2.1.

When an existing SQLite contract depends on case-insensitive text equality,
verify the collation used by the lookup and any uniqueness constraint. The
built-in `NOCASE` folds ASCII letters only. Test ASCII case pairs, non-ASCII
case pairs and canonically equivalent spellings when those inputs matter.
Record which inserts the constraint accepts and which rows an indexed lookup
returns after commit. Check any separate normalization rule on the actual
input and lookup paths. See `src-sqlite-built-in-collation` §7.

When verifying an existing SQLite `CHECK` on nullable inputs, include a
passing value, a failing value and an input that makes the expression
`NULL` if it can yield that result. A numeric zero violates the check.
A `NULL` result does not. If the contract distinguishes an omitted value
from an explicit `NULL`, test both against the schema's default and any
`NOT NULL` constraint. Record which writes failed and why, then read back
the resulting rows. See `src-sqlite-create-table-constraints` §§3.2, 3.7–3.8.

When an existing JavaScript handoff uses `JSON.stringify()` for optional
fields, compare the encoded member names and array positions with the
values the receiver decodes. An object member with `undefined` is omitted
under ordinary serialization. An array element with `undefined` or an
empty position with no inherited value becomes `null` at that index.
Include explicit `null`, a missing member and any supported zero, false
or empty text controls. Verify the receiver's declared interpretation.
See `src-ecma262-json-stringify` §25.5.4.

Client filters and hidden routes MUST NOT be the sole protection for sensitive data.

Provider-specific mechanisms such as PostgreSQL constraints, RLS, Supabase policies or equivalent remain repo-local implementation choices.

When an existing display receives exact decimal strings, verify the
localized integer and fraction through the actual formatting operation.
Compare direct `Intl.NumberFormat.formatToParts()` input with prior `Number`
conversion using a fixture beyond integer precision and one ordinary amount.
Check signs and currency parts where the product relies on them. Keep
authoritative arithmetic and its rounding policy in the existing data owner.
See `src-ecma402-intl-mathematical-value`,
`src-ecma402-format-to-parts-decimal`.

## 7. Environment-specific architecture is allowed

Demo, local, Preview, QA and Production MAY intentionally use different components when the difference is explicit and cannot be mistaken for production equivalence.

Use `pol-truthful-engineering` and `pat-capability-environment-integrity`.

## 8. Durable architecture decisions

Record a repo-local ADR/decision when a choice changes long-lived boundaries, source-of-truth ownership, persistence strategy, security model, integration contract, deployment topology, compatibility obligations or costly future migration.

Do not create ADRs for routine implementation detail.

## 9. Definition of done

An architecture/data change is complete when:

- authoritative owners are clear;
- invariants are enforced at an appropriate boundary;
- failure and retry semantics are understood;
- migrations/data transformations have a verification path where applicable;
- mock/demo/production differences are explicit;
- premature reusable abstractions were avoided or justified;
- durable decisions are recorded when future contributors would otherwise need to rediscover them.

## Agent context contract

```json agent-context
{
  "units": [
    {
      "id": "architecture-authoritative-owner",
      "type": "decision-question",
      "text": "What is the authoritative source of truth for each durable concern changed by this task?",
      "source": "std-architecture-data-integrity-baseline",
      "covers": ["data-loss"],
      "activate_when": ["capability:persistence", "operation:mutation", "operation:migration"],
      "force": "must",
      "phase": ["planning"],
      "priority": 92
    },
    {
      "id": "architecture-migrations-are-production-state",
      "type": "constraint",
      "text": "Treat migrations as executable changes to production state rather than ordinary source edits.",
      "source": "std-architecture-data-integrity-baseline",
      "covers": ["data-loss"],
      "activate_when": ["operation:migration", "state:migration"],
      "force": "must",
      "phase": ["planning", "implementation", "verification"],
      "priority": 100
    },
    {
      "id": "architecture-migration-verification",
      "type": "verification",
      "text": "Verify the migration or data transformation path when the change alters durable state.",
      "source": "std-architecture-data-integrity-baseline",
      "covers": ["data-loss"],
      "activate_when": ["operation:migration", "state:migration"],
      "force": "must",
      "phase": ["verification"],
      "priority": 100
    },
    {
      "id": "architecture-generalization-needs-evidence",
      "type": "constraint",
      "text": "Keep product-specific implementations local until another real consumer or strong evidence demonstrates a stable reusable boundary.",
      "source": "std-architecture-data-integrity-baseline",
      "covers": ["compatibility"],
      "activate_when": ["intent:create", "intent:modify"],
      "force": "should",
      "phase": ["planning"],
      "priority": 35
    }
  ]
}
```
