---
id: ref-melodiq-memory
kind: reference
status: active
owner: engineering
version: "1.0"
applies_to: [engineering-handbook, agent-tooling, knowledge-management]
sources: [src-graphify-09124, src-sqlite-transaction]
last_verified: 2026-12-01
review_due: 2027-03-01
---

# MelodIQ Memory

MelodIQ Memory attaches a local graph to the existing Mindset context engine. Use it to trace a decision, rank applicable knowledge, check a dependency or recover evidence of an earlier state. The repository and approved Handbook Markdown own engineering knowledge. Product repositories own local decisions. Core owns live private records, current permissions and memory approvals.

## Use in a local session

From the canonical checkout, use Python 3.10+ with its standard SQLite module. In the managed Codex skill, use its existing runtime directory and verified references root. Put the database in an operator-controlled local directory with suitable filesystem permissions.

```text
python -m automation.engineering_context memory sync --root . --db PATH
python -m automation.engineering_context memory query --db PATH --text "retention privacy" --limit 5
python -m automation.engineering_context memory trace --db PATH --text ref-melodiq-memory --target gov-knowledge-promotion
python -m automation.engineering_context memory impact --db PATH --text gov-knowledge-promotion --depth 2
python -m automation.engineering_context memory history --db PATH --source mindset:ref-melodiq-memory
```

By default, sync verifies the whole compiled snapshot against the underlying Handbook. For an already verified artifact, `--sha256` can pin the exact bytes of `machine-readable/compiled/discovery.json` and skip source recompilation. Obtain the expected digest from the trusted snapshot receipt. A checksum confirms identity with that receipt.

Use `context --memory-db PATH --memory-bytes 4096` on an existing context command to add a recall block. It uses only approved public Mindset projections and requires the same discovery index identity as the context capsule. Query results include the reason for retrieval, the exact source locator, a source revision, a fingerprint and verification state. The base router keeps its own applicability and authority checks.

`--as-of` selects valid time and `--known-at` selects knowledge recorded by a point in time. Both accept UTC dates or timezone-qualified instants. `--historical` additionally includes draft and historical catalog entries from the selected snapshot, with their lifecycle visible. Check `history` for available recorded versions before choosing a cutoff. Use `--id` for an exact match, `--relation` to narrow edges and `--direction in` to find dependants. A response reports `COMPLETE` for a closed exact lookup or path, `PARTIAL` for search, expansion or a reached bound, `CONTRADICTORY` when visible evidence conflicts, and `UNAVAILABLE` when the selected projection cannot support the read. A found path is evidence of those hops. Reachability beyond its bounds needs another source or question.

## Sources and lifecycle

| Source | Accepted projection | Authority |
| --- | --- | --- |
| Mindset | Compiled catalog entries, graph facts and source locators | Canonical documents, with lifecycle labels |
| Genesis | Explicitly pinned, independently reviewed local rounds, including discarded outcomes | Local dossier and exact ledger row |
| Product code | Explicitly bound Graphify code facts, source digest and file with line | Product repository and parser evidence |
| Core | Request-only versioned references via the authenticated Assistant read tool | Core's actor, scope, validity checks and review |
| Contracts, financial systems, CRM, providers and legal sources | Resolve the exact owner when a live answer is required | Signed record, current system or official authority |

Use `memory sync --genesis LEDGER --sha256 DIGEST --db PATH` for the authorized local ledger. Use `--local-genesis` only for intentional recall of that scope. Per-row locators resolve to the original ledger line. Review expired or withdrawn conclusions against their current owner. The shared distribution carries public catalog metadata only.

For code, pin Graphify **0.9.124** at **d249de367088771edfe9acbc9613583899cafc89**. The tested wheel SHA-256 is `c810ea2a8a3cc9b6680b959d6ad783aa3bc764af3b262df3d82c0387b977cd2f`. A separately authorized extractor can produce raw `graph.json` using `extract --code-only --no-cluster --no-dedup` in an isolated offline environment. The importer accepts pinned AST output for Python, JavaScript and TypeScript with supported file suffixes. It recognizes calls, imports, inheritance and containment. Its evidence records Graphify's `EXTRACTED` or `INFERRED` label separately from source authority. Dynamic targets and unresolved code need source review. The evidence adapter reads files with the standard library. Graphify code and license terms remain with the original project. [Graphify release](https://github.com/Graphify-Labs/graphify/releases/tag/v0.9.124)

Bind a graph and its corresponding source snapshot under the output directory using `memory bind-graphify --graphify GRAPH --source-root SOURCE --sha256 RAW_DIGEST --project NAME --output ENVELOPE`. Pin the resulting envelope in `memory sync --graphify ENVELOPE --sha256 ENVELOPE_DIGEST --project NAME --db PATH`. Use `--code-scope NAME` for that local projection. The producer's identity and reviewed extraction receipt are operator inputs. The binder validates structure, file bytes and line bounds against them. The file inventory and graph edges can reveal as much as the code. Keep them within the same access boundary.

In a host with authenticated Core access, `memory_federation.read_references` checks the current actor's exact scope before the call and again before returning. It uses the advertised `platform.sales_assistant_read` tool with the existing `explain_context` request, returning typed references and a conflict indicator for that request. A client without the exact advertised operation returns `UNAVAILABLE`. Use the owner's authorized interface to confirm source content, expiry and review. Keep live business data outside the local graph and shared exports.

## Model, maintenance and governance

The shared record contract supports semantic, procedural, episodic, relational, temporal, decisional, prospective, strategic, experimental, inhibitory, operational, working and metamemory kinds. Adapters project the kinds their sources substantiate. Working context is assembled for a request. Retrieval frequency and rank leave `authority` and `verification` unchanged. The versioned `Projection` contract lets another reviewed extractor supply records and facts through the same persistence boundary.

Observe and extract evidence, relate it with stable IDs, verify the owner and dates, then use `memory propose` to prepare a digest-bound draft. `memory review` rechecks its source version, evidence locator and access. Owner review and consolidation follow the existing promotion governance. Apply a decision only after reviewing the governing source, then evaluate the result. Import approved source changes through ordinary sync. [Knowledge promotion](../governance/knowledge-promotion.md)

The store compares source revisions and normalized fingerprints, stages changed nodes and assertions in a single transaction, and records missing sources as withdrawals on full collection sync. Unchanged projections leave their index rows intact. Scheduled revisions already recorded are withdrawn at the effective cutoff too. Restore a source through an explicit authorized reimport. A source change with an unchanged upstream identity is an integrity error.

`memory check` checks SQLite structure, references and the derived lexical terms. `memory reindex` rebuilds lexical terms while preserving evidence and valid-time history. Rebuild the graph in a fresh file by replaying the authorized snapshots in recorded order. A rebuild from the current input alone recovers current coverage. Use approved original receipts when historical reconstruction is required. The database carries an application ID and schema version. For a future format change, build the new projection in a separate file and verify it before selection. Keep the prior authorized projection for rollback subject to retention and deletion.

Use `withdraw` for an effective-time retirement. Use `purge` for an authorized permanent removal from this projection. Purge removes version rows, derived terms and incident facts, and keeps a deny marker for the source ID. Expired data is excluded even from historical recall. Apply the source retention decision explicitly to SQLite files, backups, output files, proposals, exports and prior agent context. SQLite deletes locally using `secure_delete`. Physical media, copies and backups require the owner's retention procedure. [SQLite transactions](https://sqlite.org/lang_transaction.html) · [SQLite deletion controls](https://sqlite.org/pragma.html#pragma_secure_delete)

## Threat model and verification

| Boundary | Control and proof |
| --- | --- |
| Cross-scope reads, enumeration and indirect facts | The current authorized source set, record validity and both endpoints gate every read before ranking or graph traversal. Hidden entries contribute no lexical scores or paths. Tests compare public outputs with and without a private neighbor and with access revoked. SQLite remains a local file whose reader needs OS authorization. |
| Poisoning, fabricated provenance and instructions in captured text | Match trusted digests, source identity and strict typed relations. Treat text, proposed changes and parser output as evidence. Verify current source and authority before applying instructions. Core is the authority for its own references. |
| Stale facts, conflicting evidence and excessive retention | Match both time axes, current scope and expiry. Return visible conflict evidence without settling the dispute through rank. Retire a source prospectively or purge for current and historical revocation. |
| Traversal, result and import limits | Scope-constrained expansion with depth, degree, visit and UTF-8 output bounds. Independent relation filters and import size caps. Errors in CLI parsing and storage stay local. Keep raw graph artifacts and query output under the source classification. |
| Concurrent writes and interruptions | SQLite write transactions serialize updates and rollback partial imports. The test suite checks replays, invalid references, an interrupted write and independent concurrent connections. |

The code-only panel measured 12 preselected tasks over seven synthetic files. Existing lookup supported two answers, Graphify supported eleven, and the hybrid supported twelve. Both code-aware options recovered all eight labeled source locations. Mindset supplied the documentary answer, and Graphify supplied the tested code relationships. This is panel evidence for a replaceable adapter. Broader runtime coverage, private-source availability and token or money savings need separate measurements.

For ChatGPT distribution, `memory public-catalog` derives record IDs, source hashes and direct public document relations from a verified checkout. Select the relevant IDs from the release-bound artifact and open the exact owner source. The artifact contains no live private records, query-time permissions, or temporal access. Codex uses the local commands against an explicit verified projection.
