---
id: pb-quality-release-review
kind: playbook
status: active
owner: engineering
version: "0.13"
applies_to:
  - release-reviews
  - ci-cd-changes
  - high-risk-changes
sources:
  - src-python-312-repeated-warning-criteria
  - src-python-312-mock-default-side-effect-dispatch
  - src-python-312-mock-iterable-side-effects
  - src-python-312-unittest-mock-contiguous-calls
  - src-powershell-51-select-string-allmatches
  - src-powershell-76-select-string-allmatches
  - src-python-312-asyncmock-await-receipt
  - src-nist-ssdf-11
  - src-github-deployment-environments
  - src-csharp-multicast-delegate-invocation-results
  - src-microsoft-powershell-native-redirection
  - src-ecc
  - src-git-shallow-history
  - src-git-merge-base
  - src-git-checkout-line-endings
  - src-git-hash-object-filters
last_verified: 2026-11-22
review_due: 2027-02-05
---

# Quality and Release Review

Use when a change modifies test strategy, CI, migrations, deployment, production configuration or a business-critical flow.

## 1. State acceptance risks

List the small set of failures that would make the change unacceptable.

Identify the actual review scope: accepted base/merge-base, candidate commit and any staged, unstaged or untracked work included in acceptance. `HEAD~1` is not a universal substitute for a branch's full change set. Keep unrelated pre-existing work separate and do not remove it to simplify verification.

When release acceptance depends on Git ancestry, record the exact base and
candidate commit IDs and whether the checkout is shallow. An exit status of
`1` from `git merge-base --is-ancestor` can reflect a truncated parent path
even when both commits resolve. If the shallow boundary could affect the
decision, check the same pair in an authorized checkout with the relevant
history, or deepen the relevant history when approved. Leave the ancestry
claim unverified until the needed history is available and the check is
observed. See `src-git-shallow-history` and `src-git-merge-base`.

## 2. Map evidence and cadence

Use `pat-risk-based-verification-matrix`.

For each risk, select:

- cheapest reliable evidence;
- required environment;
- the narrowest cadence/trigger that still runs before the protected decision;
- any material CI/provider cost introduced by that cadence.

Do not turn every required release check into an every-push check.

## 3. Separate build from deployment

Answer independently:

- did source checks pass?
- was an artifact/build produced?
- was the intended commit deployed?
- did the target environment accept the deployment?
- did post-deploy smoke/health pass?
- were manual/native gates executed?

When a release packages files from a Git checkout and promises exact
bytes, identify the expected representation for the delivered file.
With `text eol=crlf`, a clean checkout can contain CRLF while the
approved blob contains LF. A path-aware `git hash-object` can still
match that blob after line-ending conversion. Read the delivered file
as the consumer does and compare its raw byte digest with the approved
representation. If CRLF is part of the delivery contract, use the
expected CRLF bytes for that comparison. See
`src-git-checkout-line-endings` and `src-git-hash-object-filters`.

## 4. Review persistent changes

If schema/data changes:

- identify migrations;
- confirm target;
- verify compatibility assumptions;
- define recovery/forward-fix;
- ensure seed/reset is not production release setup.

## 5. Review environment boundaries

Confirm that Preview/QA/Production secrets/config do not silently inherit from the wrong scope.

For public discoverability changes, apply `std-public-web-discoverability-baseline`
and the launch playbook's built/hosted HTTP matrix. Review Link targets,
representation/cache separation, private negatives and exact release identity.
DNS-AID requires independent DNS/service evidence only when applicable.

Do not print secret values to prove they exist.

## 6. Review CI economics before expanding automation

For every automatic workflow affected by the change, answer:

- what events trigger it (`push`, PR, schedule, manual, release, etc.)?
- can the same effective commit trigger overlapping runs?
- which failure class does each job catch that another job does not?
- what did recent representative runs actually take?
- what is the repository's high-frequency CI latency/cost budget?
- is `cancel-in-progress` or equivalent enabled where superseded work has no value?
- are timeouts explicit?
- can documentation-only or unrelated changes take a near-zero-cost path?
- are database startup, full builds, browser installation, E2E/visual suites or remote checks being charged on every push without distinct value?
- would an explicit milestone/release workflow preserve the evidence with much lower frequency?

If recent runs are available, use observed timings rather than estimates. Compare before/after when the purpose of the change is cost or latency reduction.

Do not preserve expensive CI because “it is safer” without identifying the distinct risk it catches. Safety is evidence coverage, not job count.

## 7. Review test, script and workflow lifecycle

Before adding automation, look for existing assets that can be extended or replaced.

Remove or consolidate when appropriate:

- duplicate tests covering the same failure class;
- tests for removed product paths;
- one-off release/import/repair scripts with no current caller or runbook;
- obsolete fixtures/helpers used only by deleted tests;
- workflows whose trigger or consumer no longer exists;
- historical automation retained only as an archive.

Git history is normally the archive. A repository should not pay maintenance or CI cost to keep completed execution machinery alive without a current consumer.

## 8. Run gates

When a release check counts Python warnings, record the active warning filter
and identify repeated instances at the point that captures them. Exercise
repeated emissions at one location, a distinct emission and an explicit
capture-all control before using the received count as evidence.
See `src-python-312-repeated-warning-criteria`.

When a release test uses a mock side effect to select a result, distinguish
DEFAULT from an explicitly returned None. Exercise the configured return value
and any permitted wrapped callable, then verify both the caller-visible values
and which callable actually ran.
See `src-python-312-mock-default-side-effect-dispatch`.

When a release test gives a mock an iterable `side_effect`, compare the call
record with the values and exceptions delivered to the consumer. Exhausting
the iterable raises `StopIteration`. A recorded call can therefore represent
an attempt for which the consumer received no value.
See `src-python-312-mock-iterable-side-effects`.

When a Python release test uses `Mock.assert_has_calls()` to verify a
sequence, compare the assertion with the complete call receipt. With
`any_order=False`, the expected calls must be consecutive, and extra calls may
occur before or after them. Include an interleaved call and a reversed pair to
verify which sequences the handoff accepts.
See `src-python-312-unittest-mock-contiguous-calls`.

When a PowerShell release check counts occurrences with `Select-String`,
distinguish matching lines from the entries in each `MatchInfo.Matches`
collection. Exercise two matches on one line and another on a separate line.
Compare default output with `-AllMatches` and check each reported value and
position before using the count.
See `src-powershell-51-select-string-allmatches` and `src-powershell-76-select-string-allmatches`.

Prefer deterministic cheap gates first, then scope-dependent local/milestone checks, then expensive remote/native checks only where they add distinct evidence.

A healthy decomposition often looks like:

```text
push/PR hot path
  → small source-quality gate

material affected scope
  → build / DB / integration / browser / visual as required

explicit release
  → remote environment / migration / deploy / smoke / rollback evidence
```

The exact commands and budgets remain repository-local.

When a release gate requires every check to pass and invokes a C#
multicast delegate returning a Boolean, inspect the result of each required
check. A normal invocation returns the last delegate's value. With an
earlier false and a later true, the caller can receive true. An unhandled
exception in a delegate also stops the remaining calls. Reverse two
different results and include a throwing middle check in a fixture.
Record which checks ran, their outcomes and the gate's final decision.
See `src-csharp-multicast-delegate-invocation-results`.

When a release check promises that a Python async operation ran, inspect the
await receipt for the expected arguments. Calling `AsyncMock` creates an
awaitable and records a call before anything awaits it. Compare the call
list, the await list and the effect at the receiver. If ordering matters,
create two awaitables and await them in reverse order.
See `src-python-312-asyncmock-await-receipt`.

### Keep a compact evidence ledger

For each material gate, retain enough information in the existing PR/release/task record to reproduce the claim: tested commit (and relevant dirty-tree delta), environment/tool version where material, exact command or named CI job, completion/exit status, result and evidence location. Record the observed time when cadence/cost is being evaluated. An attempted command, partial log, successful wrapper or prior run on different bytes is not a passed gate.

Preserve the original test/build exit status through logging pipelines; a successful `tee`, filter or truncated display must not hide failure. Distinguish `passed`, `failed`, `not run`, `blocked` and `not applicable`. Rerun affected checks after a material fix; label remaining older evidence by its actual revision.

When a release step sends a native command's binary stdout to a file through
PowerShell, test the actual redirection or native-to-native pipeline in each
supported shell version. Compare the resulting file's bytes or digest with
known output from the producer and open it with the intended reader. Record
the native exit status separately. PowerShell 7.4 introduced byte preservation
for these direct paths. With `2>&1`, the combined output is treated as text.
See `src-microsoft-powershell-native-redirection`, Example 7.

Choose security and test gates by risk. A few secret-pattern searches do not replace an appropriate secret/security review, and an upstream recipe's universal coverage percentage is not the repository's acceptance contract.

### Independent review when risk warrants it

Apply `std-agent-runtime-routing` rather than spawning a reviewer for every trivial change or assuming a particular model. Give an independent reviewer the requirements, relevant authority, exact review range, changed artifacts and reproducible evidence. Do not supply the author's verdict as a premise, hide failed checks or substitute a reassuring summary for access to the actual diff. Classify findings by consequence, resolve material findings and check the resulting revision; a second agent's agreement is not a replacement for executed gates.

## 9. Record limitations

A release note/handoff should include unrun or blocked gates that matter.

“CI green” is never a substitute for that disclosure.
