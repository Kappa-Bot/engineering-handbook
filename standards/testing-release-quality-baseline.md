---
id: std-testing-release-quality-baseline
kind: standard
status: active
owner: engineering
version: "0.32"
applies_to:
  - application-repositories
  - services
  - releaseable-products
sources:
  - src-python-312-unittest-assert-raises-regex-search
  - src-python-312-unittest-assertlogs-scope
  - src-python-312-unittest-subtest-result-count
  - src-python-312-mock-patch-dict-restoration
  - src-python-312-unittest-setup-cleanups
  - src-python-312-mock-patch-consumer-binding
  - src-dotnet-10-ziparchive-dispose
  - src-nist-ssdf-11
  - src-owasp-asvs-500
  - src-github-deployment-environments
  - src-github-actions-pull-request-tested-source
  - src-git-rev-parse-commit-peeling
  - src-github-actions-workflow-run-attempt
  - src-github-actions-workflow-attempt-jobs
  - src-python-312-unittest-expected-failure
  - src-python-312-unittest-filter
  - src-cpython-3122-unittest-result-exit
  - src-playwright-test-retry-outcomes
  - src-microsoft-process-waitforexit
  - src-microsoft-robocopy-exit-codes
  - src-gnu-bash-pipeline-status
  - src-rust-std-bufwriter-finalization
  - src-node-24-execfile-output-limit
  - src-node-24-child-process-close
  - src-python-312-subprocess-text-mode
  - src-python-312-popen-communicate-timeout
  - src-python-312-exitstack-pop-all
  - src-microsoft-powershell-measure-command
  - src-microsoft-powershell-get-filehash-stream
  - src-microsoft-powershell-process-jobs
  - src-microsoft-powershell-deserialized-output
  - src-typescript-tsconfig-emission
  - src-python-312-package-resources
  - src-microsoft-expand-archive-force
  - src-postgresql-16-concurrent-indexes
  - src-postgresql-16-index-progress
last_verified: 2026-11-22
review_due: 2027-03-03
---

# Testing and Release Quality Baseline

## Purpose

Define the minimum evidence discipline for code changes, CI and releases without prescribing one test framework, one CI provider or one universal pipeline.

The objective is to match evidence to risk, keep build/test/deployment claims distinct, and prevent verification machinery from becoming a disproportionate operational cost.

## 1. Test the failure class, not the tool

Use the cheapest layer that can reliably catch the relevant defect.

Typical layers:

- pure/domain/unit tests for deterministic logic and invariants;
- component/module tests for local integration and interaction;
- database/policy tests for schema, constraints, authorization and migrations;
- integration tests for boundary contracts;
- end-to-end tests for critical user/business journeys;
- accessibility/visual/responsive tests where UI risk exists;
- synthetic/production smoke checks for deployed behavior.

No repository is required to implement every layer. The chosen set MUST reflect the actual failure risks.

## 2. Critical invariants require automated regression where practical

Rules involving money, permissions, tenant isolation, history, scheduling conflicts, entitlements, destructive actions, migrations or externally retried mutations SHOULD have automated regression coverage at the authoritative boundary.

Happy-path-only coverage is insufficient for permission/integrity-sensitive behavior.

## 3. Clean and reproducible setup

When a test requires an exact exception message, include a longer incorrect
message containing the intended phrase. assertRaisesRegex uses
regular-expression search. Verify the intended exception type and the matching
rule against the exact positive case, the longer message and an ordinary
successful call.
See `src-python-312-unittest-assert-raises-regex-search`.

When a test uses assertLogs as a delivery receipt, verify the captured logger
name, severity and message. Compare the selected logger with a propagating
child, an unrelated logger and an event below the threshold. Include the
actual assertion result when no eligible record is received.
See `src-python-312-unittest-assertlogs-scope`.

When a Python test reports parameter cases with `subTest()`, record the failed
subtest and any later cases reached alongside the parent test count. One test
method can run several subtests. A failing subtest can leave `testsRun` at one
while the overall run fails and later subtests still produce receipts.
See `src-python-312-unittest-subtest-result-count`.

When a release test temporarily changes environment variables with
`patch.dict()`, read only the dedicated fixture keys in a child started during
the scope and in another child started after it. Include a replaced key and a
newly added key. If the test relies on restoration after an exception,
exercise that exit and compare the later child's values with the original
fixture state.
See `src-python-312-mock-patch-dict-restoration`.

If a Python `unittest` fixture acquires resources in `setUp`, register each
successful acquisition with `addCleanup` when its release must survive a later
setup failure. Exercise that failure and check the recorded error, which test
phases ran and which resources closed. Registered cleanups run in reverse
order even when setup fails before `tearDown` can run.
See `src-python-312-unittest-setup-cleanups`.

Automated verification SHOULD start from a known state.

Where setup/seed/migrations are part of the product:

- setup SHOULD be repeatable/idempotent where practical;
- test data MUST be non-production;
- reset/seed commands MUST be prevented from targeting Production accidentally;
- lockfiles/frozen dependency installation SHOULD be used where the ecosystem supports them.

When a release promises that a reused directory contains exactly the files in
the new ZIP after `Expand-Archive -Force`, test two fixture releases. Change
one file, add one, and omit one from the earlier release. Extract the new ZIP
over the earlier extraction and into a separate empty directory. Compare the
relative paths and file hashes the consumer sees in each with the new release
inventory. `-Force` can overwrite the changed file while the omitted file
remains in the reused directory. See `src-microsoft-expand-archive-force`.

When a Python release supports running a `.pyz` application that reads bundled
package data, run that entry point from a working directory outside the source
tree. Check the bytes the application reads against the expected ZIP member.
A resource present in the archive may be unreadable through a filesystem path
beside `__file__`. Compare the unpacked entry point and check how the packaged
application reports an omitted resource. See `src-python-312-package-resources`.

## 3A. Local SQL test containers: one bounded container per product

**Owner-approved cross-repository rule (2026-10-20).** For local database/integration testing, each Kappa-Bot vertical or independently tested platform product (including MelodIQ Core if it needs a database) MUST use **at most one local Docker test container**. This is a limit, not a requirement to create one. Every branch, agent, suite and repeated run of that product MUST reuse its single approved container. Prefer running products' database suites sequentially, with only the currently tested product's container active.

**Inventory and reuse before creating anything.**

- Inspect the Docker daemon, container identities/labels, owner, stopped/running state, images, ports, volumes and backups. Reuse the existing compatible product-owned container; do not replace, recreate, rename or repurpose it. Unknown ownership or incompatibility is a BLOCKED gate, not permission to delete.
- Default to **one minimal PostgreSQL container** with only the SQL extensions genuinely required by the product. Run application servers, Node, Playwright and orchestration on the host where feasible. Multiple isolated *test databases/schemas inside the same PostgreSQL process* may support fresh/upgrade/replay; no new container is allowed for each suite or branch.
- **MUST NOT** clone, replicate, replace, extend or run more containers for that product: no database replicas, sidecars, Docker Compose multi-service startup, automatic Testcontainers siblings, full Supabase local stacks, ancillary Redis/mail/storage/proxy containers or extra per-worker environments. Guard commands that implicitly start such containers; if they cannot be constrained, do not execute them.
- Use a previously approved, compatible minimal image. No speculative image build/upgrade/pull, privileged mode, public database exposure or restart policy. Restrict ports to loopback when needed, and impose the smallest verified bounded CPU, memory, connection and storage budgets sufficient for real tests. Exact image/extensions and limits are repo-local. Do not increase resources, add services or weaken assertions just to manufacture PASS.
- Preserve existing Docker volumes, backups, snapshots and user-owned data. **Never** remove/prune/replace Docker resources, use customer/Production data, attach unknown existing volumes, or create an unapproved remote/paid test environment.
- Run cheap non-DB gates before startup, avoid empty polling, perform SQL/integration testing at the narrowest justified cadence, and serialize conflicting workloads rather than starting copies. Preserve real concurrency verification through separate connections within the single database server.
- **Stop the single authorized container on completion, failure or abort**, using a reliable `finally`/exit guard scoped to this task's owned container; verify it is stopped. Do not delete it or stop unrelated containers. Preserve evidence and the existing named volumes/backups. Record container identity, whether reused/created, SQL gates actually run, resource measurements where available, and final stopped state.
- If a mandatory SQL/migration/RLS or integration gate cannot run correctly inside this one-container topology, report **BLOCKED** with the exact missing capability. A mock, Production SQL, another container or a wider stack is NOT an acceptable fallback. Request a narrowly scoped decision only if an alternative is genuinely required.

This is a **local test-resource/lifecycle rule**, not a Production runtime architecture rule. SQL correctness, durability, tenant isolation, release compatibility and genuine performance evidence remain mandatory when applicable; one-container budgeting does not waive them.

## 4. CI is a metered hot path

Automatic CI consumes wall-clock time, runner quota, provider capacity and developer attention. Treat that cost as part of the engineering design, not as free infrastructure.

Repositories SHOULD define an explicit latency/cost expectation for the high-frequency push/PR path when CI usage is metered, quota-limited or operationally significant. The exact budget is repository-local; the Handbook does not impose one universal duration.

Before adding or expanding an automatic job, establish:

- the material failure class it catches;
- why a cheaper existing layer cannot catch that failure reliably;
- how often the trigger is expected to fire;
- expected or measured wall-clock/runtime cost;
- whether the same commit is already verified by another trigger or environment;
- whether the evidence belongs on every push, only on affected changes, or only at release time.

Do not run expensive layers on every push merely because they exist. Full builds, local database startup, browser-engine installation, broad E2E/visual matrices, remote integration checks, deterministic seeding and deployment verification belong on the automatic hot path only when they provide distinct evidence that is worth their frequency and cost.

Prefer, where applicable:

- one small automatic source-quality job over several setup-heavy jobs;
- change/path classification when a gate is relevant only to a subset of files;
- a near-zero-cost documentation-only path;
- `cancel-in-progress` or equivalent for superseded runs;
- explicit job timeouts;
- safe dependency/tool caching when it materially reduces cost without hiding freshness problems;
- explicit/manual release workflows for expensive environment-specific verification.

Avoid paying for both pull-request and push workflows over the same effective commit unless those runs prove genuinely different acceptance boundaries.

After changing CI, inspect real run timing rather than assuming the optimization worked. A workflow that is logically smaller but still violates the repository's budget remains an unresolved operational defect.

When comparing CI latency, identify the workflow, triggering event, tested
revision and run attempt. Use the recorded timestamps to separate run creation
to first job start from first job start to last job finish. Keep each job's
duration when jobs overlap. Attribute a delay to the runner queue only with
queue-specific evidence. If the trigger time or workflow completion time is
unavailable, name the observed boundaries. A last-update timestamp alone cannot
establish workflow completion. Verify any billed usage separately. For GitHub
Actions, see `src-github-actions-workflow-run-attempt` and
`src-github-actions-workflow-attempt-jobs`.

## 5. Verification cadence is part of evidence design

The cheapest reliable evidence and the correct cadence are separate decisions.

A repository MAY use different gates at different frequencies, for example:

```text
high-frequency push/PR
  → hygiene / lint / type/domain tests

scope-dependent local or milestone verification
  → build / database / integration / browser / visual

explicit QA/Production release
  → migration / remote config / deployment / smoke / rollback evidence
```

This is not permission to skip required evidence. It is a requirement to run expensive evidence at the narrowest cadence that still protects the risk before acceptance or release.

A platform build performed by the deployment provider does not automatically require a second full CI build on every push; a second build is justified only when it catches a distinct failure earlier or more reliably.

## 6. Test portfolios have a lifecycle

Test count is not a quality objective by itself. Permanent tests SHOULD remain mapped to current product risks and current consumers.

When a release check uses `python -m unittest -k`, record the selected test
names, skips and process exit code. In CPython 3.12.2, a filter that selects
no tests exits with code 5. A selected method skipped by the runner can
count toward the reported total and exit successfully without running its
body. For a required check, verify which test ran and the result it delivered.
Exercise unmatched, skipped, passing and failing selections in a fixture.
See `src-python-312-unittest-filter` and `src-cpython-3122-unittest-result-exit`.

When a Python release suite uses `unittest.expectedFailure`, retain the
named result and the process exit code. A failing marked test body can leave
the suite successful. A passing marked body is an unexpected success and
makes the suite unsuccessful. A setup error remains a fixture error.
Compare these three paths with an ordinary passing test before using the
suite result as evidence that the required behavior ran and passed.
See `src-python-312-unittest-expected-failure`.

Delete, merge or replace tests when:

- stronger lower-level coverage now proves the same invariant;
- a product path or consumer no longer exists;
- the test preserves implementation history rather than current behavior;
- several cases duplicate the same failure class without meaningful additional coverage;
- setup cost is disproportionate to the distinct risk being protected.

Repositories MAY define a permanent test budget or layer allocation when growth has become a recurring cost problem. A budget MUST NOT be evaded by moving functional assertions into custom runners or scripts.

## 7. Scripts, workflows and verification helpers need current consumers

A script, workflow, fixture generator or verification helper SHOULD have an identifiable current caller or operator procedure.

One-off migration/import/repair helpers SHOULD be removed after their purpose is complete unless a current runbook or recurring operation still depends on them. Do not keep automation merely because it once helped a release.

When a helper is retained for recovery, the recovery path and safety boundary SHOULD remain discoverable from current documentation.

When a PowerShell verification helper uses a local process-backed
`Start-Job`, compare the direct producer output with the objects its caller
gets from `Receive-Job`. Check the expected order, field values and field
types. A completed job can deliver a deserialized snapshot with intact
fields and no producer-defined method. If the receiver relies on a method
or a parameter typed to the original class, invoke the receiver with the
job output and verify its result. See `src-microsoft-powershell-process-jobs`
and `src-microsoft-powershell-deserialized-output`.

When a PowerShell verification helper uses `Measure-Command` and promises
both a duration and result objects, check what reaches the consumer. The
cmdlet consumes the measured block’s success output and returns a
`TimeSpan`. To keep both from one invocation, assign the result objects
to a variable inside the measured block, then pass them to the consumer
and check their types and values. If the timing claim includes the
consumer’s work, run it inside the measured block and verify its outcome.
See `src-microsoft-powershell-measure-command`.

When a PowerShell release helper uses `Get-FileHash -InputStream` on a
seekable file stream, verify which bytes its checksum covers. In a fixture
with a known prefix and suffix, read the prefix, record the position, and
compare the resulting digest with the expected suffix digest. Check the
ending position. Hashing again at EOF yields the digest of empty input.
For a whole-file claim, compare the helper's digest with the expected
whole-file digest and a fresh read from byte zero, such as
`Get-FileHash -LiteralPath` on the unchanged fixture with the same algorithm.
See `src-microsoft-powershell-get-filehash-stream`.

When a Node.js verification helper uses `execFile()` to capture output,
check the callback error and the captured data before accepting a
subprocess receipt. Exercise a below-limit success, a nonzero exit and
output beyond the configured `maxBuffer`. The limit is measured in
bytes. Verify how the helper reports the affected stream and handles
any partial data, including a prefix that still parses. Check successful
output against the complete data the consumer expects. See
`src-node-24-execfile-output-limit`.

When a Python verification helper captures command output for a byte-exact
artifact, compare the bytes delivered to the consumer with a fixture that
uses the required line endings. Include a control with the same text and
different line endings. Subprocess text mode converts CRLF and CR to LF
on stdout and stderr. Re-encoding the captured text can therefore change
the artifact. Use a binary capture for the byte comparison. See
`src-python-312-subprocess-text-mode`.

When a Python helper uses `Popen.communicate(timeout=...)`, hold a test
child after it flushes known output and observe both the timeout and the
child's actual state. If the helper lets the child finish or stops it
explicitly, check the follow-up `communicate()` output on both streams.
Verify the exact captured content, final exit status and any promised
completion marker separately. Include a child that finishes without the
timeout. See `src-python-312-popen-communicate-timeout`.

When a Python verification helper transfers cleanup of acquired files
with `ExitStack.pop_all()`, keep the returned stack under the receiving
owner. Read the expected bytes after the original stack exits. Verify
that closing the returned stack runs the registered cleanup once in
reverse order, including when its consumer fails. Include a later
acquisition failure before the transfer and check that the original
stack closes files it already opened. See `src-python-312-exitstack-pop-all`.

When a Node.js verification helper captures streams from a spawned command,
record the direct child’s status at `exit`. A descendant can still write
to inherited stdout or stderr after that event. In a bounded fixture,
hold its final marker until the direct child exits, then let it write and
finish. At `close`, check the ordered bytes the consumer received on each
required stream against its expected output. If the consumer forwards
those bytes asynchronously, verify that delivery separately.
See `src-node-24-child-process-close`.

When a .NET verification helper collects child process output through
asynchronous handlers, record the exit code and completion of each required
stream separately. A finite `Process.WaitForExit(timeout)` can return `true`
while a handler still has output to record. In a local test, have the child emit its final
stdout or stderr line. Pause the parent handler after it receives that line
and let the child exit before the handler records it. Check the expected line and
end of each required stream within the helper's existing time budget. If
that budget expires, report the observed process outcome and identify which
output remains unverified. See `src-microsoft-process-waitforexit`.

When a Windows release helper uses Robocopy, record its native exit code.
`1` can indicate a successful copy. `2` and `3` can report extra destination
files, respectively without and with files copied. A code of `8` or higher
reports at least one failure. Check the promised paths at the destination
and compare their hashes when the release requires exact bytes. A rerun can
return `0` while a file outside the copy selection is still missing. If the
release promises an exact inventory, check for extra files as well. See
`src-microsoft-robocopy-exit-codes`.

When an existing Bash verification step pipes output through `tee` or
another final sink, make an earlier stage fail after writing controlled
output. Record the pipeline status and each stage's result before a later
command replaces `PIPESTATUS`. By default the pipeline reports the last
command's status. With `pipefail`, it reports the rightmost nonzero status,
if any. Check the wrapper's reported result and the actual delivered bytes
separately. Include a run where all stages succeed. See
`src-gnu-bash-pipeline-status`.

When a verification step builds JavaScript with `tsc` for a downstream
consumer, record the compiler exit status and which files that invocation
emitted. A type error can produce a nonzero exit and fresh JavaScript.
With `noEmitOnError` enabled, a failed build can leave an earlier file
at the expected path. Exercise a valid build and a type error in disposable
output directories, including one with a known previous build. Read or load
the expected output through the consumer and check which revision it sees.
See `src-typescript-tsconfig-emission`.

When an existing Rust verification helper writes through `BufWriter`,
exercise a sink error after the helper has accepted buffered data. Record
what an explicit `flush()` reports and which bytes the sink received.
Dropping the writer attempts to send buffered data and ignores errors
from that attempt. Check whether the helper surfaces a write failure
before it reports delivery. Include an ordinary successful flush and
readback. Verify any promised crash durability separately. See
`src-rust-std-bufwriter-finalization`.

When a .NET release helper constructs a ZIP, close the `ZipArchive` before
handing its bytes to the recipient. Closing an entry and flushing its output
stream can still leave an unfinished package. Compare a snapshot taken at
that boundary with the finalized bytes. Open the delivered archive
independently and read the expected member. Check the underlying stream's
ownership separately if the helper uses `leaveOpen`.
See `src-dotnet-10-ziparchive-dispose`.

## 8. CI evidence is scoped evidence

A green CI result means only that the configured jobs completed successfully for that commit/run.

When an existing CI gate claims exact pull-request candidate verification,
record the job's tested source. Use the resolved checkout commit or the
immutable revision used to obtain the tested source archive. Compare that
revision with the approved candidate independently of the run's head
metadata. On GitHub Actions `pull_request` runs for open, mergeable PRs,
`actions/checkout` with its defaults checks out the PR merge ref. Record the
tested merge SHA and label that result as merge validation. See
`src-github-actions-pull-request-tested-source`.

CI MUST NOT be described as proving:

- remote deployment succeeded, unless deployment was part of the run;
- production configuration is correct, unless verified;
- native-device behavior was tested, unless it was;
- visual correctness, unless rendered evidence was inspected/validated;
- external integrations are live, unless exercised;
- security beyond the controls actually checked.

For a gate that already retries tests, retain the first attempt and retry
outcomes for the exact revision and runner configuration. Report a first-pass
success separately from a success after an initial failure. Record the
runner's classification and the gate result under the repository's existing
policy. For example, Playwright can report a test as flaky after it passes on
retry. See `src-playwright-test-retry-outcomes`.

Apply `pol-truthful-engineering`.

## 9. Release identity and target are explicit

A release/deployment flow SHOULD be able to identify:

- exact source commit/build;
- target environment;
- configuration/secrets scope;
- migrations/data changes;
- deployment result;
- smoke/health evidence;
- rollback/forward-fix path where consequence justifies it.

For higher-risk production promotion, expected commit/SHA or equivalent immutable build identity SHOULD be checked rather than deploying an ambiguous moving branch state.

When a release is pinned to a Git tag and the gate requires an exact commit,
record the raw tag ref and resolve its commit with `git rev-parse --verify`
and the `^{commit}` suffix. Compare the resolved commit with the approved
revision. Test an annotated tag, a lightweight tag and a tag pointing to
a non-commit object. Include two commits with the same tree when source
identity is consequential. Their file contents can agree while their
commits differ. See `src-git-rev-parse-commit-peeling`.

A repository MAY require a cheap successful CI record for the exact release SHA while keeping expensive release evidence outside that automatic workflow. Documentation-only commits SHOULD not be forced through unrelated runtime/browser/database work solely to obtain an exact-SHA quality marker.

## 10. Environment progression

Local, Preview, QA/Staging and Production MAY use different verification depths.

Production promotion SHOULD add evidence for risks that cannot be proven locally, such as:

- remote environment configuration;
- real provider integration;
- migration state;
- environment-specific authorization/secrets;
- deployment health;
- production-safe smoke.

The exact environment names are repo-local.

## 11. Database/migration release safety

When a release changes persistent schema/data:

- migration order and target MUST be explicit;
- compatibility with currently deployed code SHOULD be considered;
- destructive migrations need a deliberate recovery/forward-fix plan;
- Production seeds/resets MUST NOT run as ordinary release setup;
- schema verification SHOULD occur after applying migrations when the platform allows it.

For a PostgreSQL migration using `CREATE INDEX CONCURRENTLY` (including `UNIQUE`), the plan or review must identify the server version and verify that the migration runner issues this statement outside a transaction block. Budget for two table scans, contention with writers, waits for old snapshots, and CPU/I/O load. During an authorized run, `pg_stat_progress_create_index` can identify the active phase and waits. After an attempt, compare the index definition and validity in the catalog with the intended result. A failed build can leave an invalid index that adds write overhead. A unique index that fails during its second scan can continue enforcing uniqueness. Record the remaining state and scope any recovery or retry to the target and authorization already established for it.

Database startup and exhaustive DB verification are often expensive. Their cost does not justify omitting them when schema/data risk changes; instead, place them in the scope-dependent or release gate that protects the change without charging unrelated pushes.

## 12. Physical/native checks

When acceptance depends on real hardware/browser/PWA/camera/keyboard/printing/device behavior, automation/emulation does not automatically replace physical validation.

Record such checks as `passed`, `failed` or `not run/not performed`.

## 13. Release Definition of Done

A release-relevant change is complete when:

- applicable automated layers pass;
- target/build identity is known;
- migrations/config changes are accounted for;
- critical negative paths are covered;
- remote/native/visual gates are either executed or explicitly unrun;
- no evidence claim exceeds what the gates actually demonstrated;
- verification cadence did not silently omit a required risk boundary merely to reduce CI cost.

When testing a Python consumer's imported dependency with unittest.mock,
patch the binding the consumer actually looks up. Verify calls and returned
behavior with an owned consumer. Include a control where the defining module
is patched after the consumer has already bound the original name. See
`src-python-312-mock-patch-consumer-binding`.

## Agent context contract

```json agent-context
{
  "units": [
    {
      "id": "testing-risk-based-evidence",
      "type": "decision-question",
      "text": "What is the cheapest reliable evidence that catches each material failure class introduced by this change?",
      "source": "std-testing-release-quality-baseline",
      "covers": [],
      "activate_when": ["intent:modify", "intent:release"],
      "phase": ["planning"],
      "priority": 55
    },
    {
      "id": "testing-release-identity",
      "type": "verification",
      "text": "Verify the exact source/build identity and target environment for a production release or deployment.",
      "source": "std-testing-release-quality-baseline",
      "covers": ["availability", "compatibility"],
      "activate_when": ["operation:deployment", "delivery:production"],
      "force": "should",
      "phase": ["verification"],
      "priority": 100
    },
    {
      "id": "testing-migration-release-safety",
      "type": "verification",
      "text": "Verify migration order and target, schema/data result, and relevant compatibility or recovery behavior for persistent-state releases.",
      "source": "std-testing-release-quality-baseline",
      "covers": ["data-loss", "compatibility"],
      "activate_when": ["operation:migration", "state:migration"],
      "force": "should",
      "phase": ["verification"],
      "priority": 96
    },
    {
      "id": "testing-postgres-concurrent-index-evidence",
      "type": "verification",
      "text": "For a PostgreSQL concurrent index build, confirm server version and runner execution outside a transaction block. Account for two table scans, writer and old-snapshot waits, and CPU/I/O load. After an authorized attempt verify the intended index definition and catalog validity. If invalid, assess write overhead and possible continuing uniqueness enforcement after a second-scan failure, and identify the authorized recovery scope.",
      "source": "std-testing-release-quality-baseline",
      "covers": [],
      "activate_when": ["archetype:postgres-concurrent-index"],
      "force": "must",
      "phase": ["planning", "verification"],
      "priority": 96
    },
    {
      "id": "testing-ci-evidence-scope",
      "type": "constraint",
      "text": "A green CI result proves only the configured jobs that actually ran for that commit or run.",
      "source": "std-testing-release-quality-baseline",
      "covers": ["availability"],
      "activate_when": ["surface:ci", "operation:deployment"],
      "force": "must",
      "phase": ["verification"],
      "priority": 88
    },
    {
      "id": "testing-migration-compatibility-plan",
      "type": "decision-question",
      "text": "What compatibility with currently deployed code and recovery or forward-fix behavior must this migration preserve?",
      "source": "std-testing-release-quality-baseline",
      "covers": ["compatibility"],
      "activate_when": ["operation:migration", "state:migration"],
      "force": "should",
      "phase": ["planning"],
      "priority": 96
    }
  ]
}
```
