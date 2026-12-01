---
id: pat-source-of-truth-boundaries
kind: pattern
status: active
owner: engineering
version: "0.7"
applies_to:
  - data-backed-products
  - integrated-systems
sources:
  - src-microsoft-powershell-76-switch-loop-receipt
  - src-microsoft-powershell-76-convertfrom-stringdata-escapes
  - src-python-312-csv-dialect-strict
  - src-ecma262-set-intersection-order
  - src-dotnet-10-datatable-getchanges-copy
  - src-rust-195-from-utf8-lossy-replacement
  - src-nist-ssdf-11
last_verified: 2026-08-15
review_due: 2027-02-15
---

# Source-of-Truth Boundaries

## Intent

Prevent contradictory application state by assigning clear ownership to durable concerns.

## Pattern

For each concern, define:

```text
Concern
  → authoritative owner
  → derived/replicated representations
  → write path
  → read path
  → reconciliation/failure behavior
```

Examples:

- identity may be owned by an identity provider while the app stores a local profile snapshot;
- billing may be owned by a payment provider while the app stores normalized entitlement state;
- operational records may be owned by the application database while analytics/search indexes are derived;
- deployment truth belongs to the deployment platform/environment, not to a successful build alone.

When a Rust product displays bytes using String::from_utf8_lossy, preserve
the original bytes wherever identity or exact recovery matters. Compare
valid UTF-8 with two distinct invalid byte sequences that yield the same
replacement rendering. Verify the strict decode and the actual display value
under the intended policy. See `src-rust-195-from-utf8-lossy-replacement`.

## Rules of thumb

When a PowerShell `switch` processes several inputs, verify which cases actually deliver output after `continue` or `break`. Include input that matches more than one case and read the outer receiver after the `switch` completes. See `src-microsoft-powershell-76-switch-loop-receipt`.

When PowerShell settings read through `ConvertFrom-StringData` include backslashes, verify both the declared source spelling and the decoded value the consumer receives. Use an ordinary unchanged value and an escaped literal backslash as controls. See `src-microsoft-powershell-76-convertfrom-stringdata-escapes`.

When a Python CSV import requires the parser to reject malformed quoted input, verify the chosen dialect and the receiver's actual result. Exercise a known bad record under the supported strict setting and an ordinary valid quoted record. Preserve the observed parser error or accepted rows as the actual admission receipt. See `src-python-312-csv-dialect-strict`.

When JavaScript `Set.prototype.intersection()` feeds an ordered presentation or delivery, verify the actual result iteration order as well as membership. With ordinary Sets the smaller operand determines the visited member order. Equal sizes use the receiver's order. Apply an explicit ordering step when a separate contract defines the sequence. See `src-ecma262-set-intersection-order`.

When a .NET handoff uses `DataTable.GetChanges`, identify the table whose
change state the receiver reads. Capture the changed rows, then compare that
copy with the original after a local reject or `AcceptChanges`. Inspect the
values and `RowState` in both. If the contract also requires durable
persistence, verify that separately at its owner.
See `src-dotnet-10-datatable-getchanges-copy`.

- One concern can have multiple representations but SHOULD have one authoritative owner for each decision.
- A cache MUST NOT silently become the write authority.
- A replicated snapshot MUST have a refresh/reconciliation story when staleness can change a decision.
- External-source webhooks/events SHOULD be idempotent where retries are possible.
- Privileged administrative writes SHOULD be distinguishable from user-scoped writes.
- Do not read one field as a proxy for a richer canonical state when the proxy can become stale or ambiguous.

## When not to use

Do not invent extra layers for purely local state that has no realistic divergence risk.

The purpose is clarity, not mandatory indirection.
