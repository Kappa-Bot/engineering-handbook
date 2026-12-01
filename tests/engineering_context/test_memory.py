from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from automation.engineering_context.canonical import canonical_json
from automation.engineering_context.memory_cli import contextual_recall
from automation.engineering_context.memory_contract import Access, Fact, Node, Projection, relation
from automation.engineering_context.memory_federation import CORE_READ_TOOL, read_references
from automation.engineering_context.memory_sources import MINDSET_INDEX_SOURCE, genesis_projections, public_catalog
from automation.engineering_context.memory_store import MemoryStore

EARLY = "2026-01-03"
LATE = "2026-02-05"
FUTURE = "2026-04-04"
ALPHA = Access(frozenset({"team.alpha"}))
BETA = Access(frozenset({"team.beta"}))


def source(name, *nodes, facts=(), revision="r1", scope="public", at=EARLY, expires=None, collection="test"):
    return Projection(name, collection, revision, "synthetic", scope, "public" if scope == "public" else "scoped",
                      "owner", EARLY, at, nodes, facts, expires)


class MemoryStoreTests(unittest.TestCase):
    def setUp(self):
        area = TemporaryDirectory(prefix="melodiq-memory-")
        self.addCleanup(area.cleanup)
        self.path = Path(area.name) / "projection.sqlite"
        self.time = EARLY
        self.db = MemoryStore(self.path, writable=True, clock=lambda: self.time)
        self.addCleanup(self.db.__exit__)

    def test_bitemporal_correction_expiry_and_retirement(self):
        old = source("doc", Node("rule:gate", "procedural", "Prior", valid_until=FUTURE))
        self.assertEqual(self.db.sync([old])["added"], 1)
        self.time = LATE
        corrected = replace(old, revision="r2", nodes=(replace(old.nodes[0], title="Corrected"),))
        self.assertEqual(self.db.sync([corrected])["changed"], 1)
        prior = self.db.query("rule:gate", as_of=EARLY, known_at=EARLY)
        current_knowledge = self.db.query("rule:gate", as_of=EARLY)
        self.assertEqual(prior["nodes"][0]["provenance"]["revision"], "r1")
        self.assertEqual(current_knowledge["nodes"][0]["provenance"]["revision"], "r2")
        self.assertEqual(self.db.query("rule:gate", as_of=FUTURE)["status"], "UNAVAILABLE")
        self.assertEqual(self.db.sync([], collection="test", effective_at=LATE)["retired"], 1)
        self.assertEqual(self.db.query("rule:gate")["status"], "UNAVAILABLE")
        self.assertEqual(self.db.query("rule:gate", as_of=EARLY)["nodes"][0]["title"], "Corrected")
        history = self.db.history("doc")
        self.assertEqual([x["revision"] for x in history["versions"]], ["withdrawn", "r2", "r1"])
        self.assertTrue(history["versions"][0]["withdrawn"])
        self.assertEqual(self.db.history("doc", limit=1)["status"], "PARTIAL")

    def test_retirement_cancels_previously_recorded_future_versions(self):
        scheduled = source("plan", Node("plan:alpha", "prospective", "Plan Alpha"), at=FUTURE)
        self.db.sync([scheduled])
        self.time = LATE
        self.assertTrue(self.db.withdraw("plan", effective_at=LATE))
        self.assertFalse(self.db.withdraw("plan", effective_at=LATE))
        self.assertEqual(self.db.query("plan:alpha", as_of=FUTURE)["status"], "UNAVAILABLE")
        self.assertEqual(self.db.query("plan:alpha", as_of=FUTURE, known_at=EARLY)["status"], "COMPLETE")
        self.assertEqual(self.db.sync([scheduled])["changed"], 1)
        self.assertEqual(self.db.query("plan:alpha", as_of=FUTURE)["status"], "COMPLETE")

    def test_same_revision_uses_canonical_time_and_stable_order(self):
        node = Node("a", "temporal", "One", valid_from=EARLY)
        other = Node("b", "temporal", "Two")
        initial = source("doc", node, other)
        self.db.sync([initial])
        reordered = replace(initial, nodes=(other, replace(node, valid_from="2026-01-03T01:00:00+01:00")))
        self.assertEqual(initial.fingerprint(), reordered.fingerprint())
        self.assertEqual(self.db.sync([reordered])["unchanged"], 1)
        altered = replace(initial, nodes=(replace(node, title="Changed"), other))
        with self.assertRaisesRegex(ValueError, "bound to different content"):
            self.db.sync([altered])
        self.assertEqual(self.db.query("a")["nodes"][0]["title"], "One")

    def test_each_endpoint_and_derived_path_require_authorization(self):
        a = Node("public:anchor", "semantic", "Iris Root")
        b = Node("private:bridge", "relational", "Iris Bridge")
        c = Node("public:target", "relational", "Target")
        self.db.sync([source("a", a, c)])
        self.assertEqual(self.db.query("public:missing", exact_only=True)["status"], "UNAVAILABLE")
        self.assertEqual(self.db.query("public:missing")["status"], "PARTIAL")
        before = self.db.query("iris", direction="in", depth=3)
        depend = relation(b.id, "depends_on", a.id, "code.py#L1")
        supports = relation(b.id, "supports", c.id, "code.py#L3")
        self.db.sync([source("b", b, facts=(depend, supports), scope="team.alpha")])
        self.assertEqual(before, self.db.query("iris", direction="in", depth=3))
        blocked = self.db.query(b.id, target=c.id, depth=2, access=BETA)
        self.assertEqual((blocked["status"], blocked["nodes"], blocked["route"]), ("UNAVAILABLE", [], []))
        self.assertEqual(self.db.query(b.id, target=c.id, depth=2, access=ALPHA)["route"][0]["evidence"], "code.py#L3")
        self.assertEqual(self.db.history("b", access=BETA), self.db.history("missing", access=BETA))
        denied_link = source("c", facts=(relation(c.id, "related", b.id, "note.md#L1"),), scope="team.beta")
        with self.assertRaisesRegex(ValueError, "unavailable in the source scope"):
            self.db.sync([denied_link])
        self.assertTrue(self.db.purge("b"))
        self.assertEqual(self.db.query("iris", direction="in", depth=3, as_of=EARLY, access=ALPHA), before)
        self.assertEqual(self.db.db.execute("SELECT COUNT(*) FROM memory_fact").fetchone()[0], 0)
        self.assertEqual(self.db.history("b", access=ALPHA)["status"], "UNAVAILABLE")
        with self.assertRaisesRegex(ValueError, "unavailable for import"):
            self.db.sync([source("b", b, scope="team.alpha")])

    def test_retention_and_historical_proposals(self):
        node = Node("resource:limited", "operational", "Test resource")
        proposal = Node("proposal:pending", "prospective", "Potential rule", verification="hypothesis",
                        lifecycle="proposed")
        self.db.sync([source("retained", node, expires=LATE, scope="team.alpha"), source("proposal", proposal)])
        self.assertEqual(self.db.query(node.id, access=ALPHA)["status"], "COMPLETE")
        self.assertEqual(self.db.query(proposal.id)["status"], "UNAVAILABLE")
        self.assertEqual(self.db.query(proposal.id, historical=True)["nodes"][0]["verification"], "hypothesis")
        self.time = LATE
        self.assertEqual(self.db.query(node.id, access=ALPHA, as_of=EARLY, known_at=EARLY)["status"], "UNAVAILABLE")

    def test_contradictions_distinguish_scopes_relations_and_evidence(self):
        subject = Node("flag:color", "operational", "Color flag")
        other = Node("rule:color", "decisional", "Color decision")
        old = Fact("one", subject.id, "has_value", value="amber", evidence="old.md")
        replacement = Fact("two", subject.id, "has_value", value="jade", evidence="new.md", verification="inferred")
        contradict = relation(other.id, "contradicts", subject.id, "design.md")
        self.db.sync([source("a", subject, other, facts=(old, contradict,)),
                      source("b", facts=(replacement,), scope="team.alpha")])
        self.assertEqual(self.db.query(subject.id)["status"], "COMPLETE")
        result = self.db.query(subject.id, access=ALPHA)
        self.assertEqual(result["status"], "CONTRADICTORY")
        self.assertEqual([x["verification"] for x in result["conflicts"][0]["assertions"]], ["owner_asserted", "inferred"])
        self.assertEqual(self.db.query(subject.id, access=ALPHA, relations=("depends_on",))["facts"], [])
        self.assertEqual(self.db.query(other.id, depth=1, relations=("contradicts",))["status"], "CONTRADICTORY")

    def test_interruption_bad_edges_and_concurrent_idempotent_retries(self):
        snapshot = source("owner:one", Node("node:one", "semantic", "One"))
        with patch.object(self.db, "_insert_facts", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.db.sync([snapshot])
        self.assertEqual(self.db.query("node:one")["status"], "UNAVAILABLE")
        broken = source("owner:two", Node("node:two", "semantic", "Two"),
                        facts=(relation("node:two", "related", "node:missing", "fixture.md"),))
        with self.assertRaises(ValueError):
            self.db.sync([snapshot, broken])
        self.assertEqual(self.db.query("node:one")["status"], "UNAVAILABLE")

        def replay(_):
            with MemoryStore(self.path, writable=True, clock=lambda: EARLY) as db:
                return db.sync([snapshot])

        with ThreadPoolExecutor(max_workers=4) as threads:
            results = list(threads.map(replay, range(8)))
        self.assertEqual(sum(row["added"] for row in results), 1)
        self.assertEqual(sum(row["unchanged"] for row in results), 7)
        self.assertTrue(self.db.integrity()["ok"])

    def test_corrupt_lexical_projection_rebuilds_without_changing_provenance(self):
        record = Node("window:budget", "procedural", "Frame budget", aliases=("Presupuestos de animación",))
        self.db.sync([source("doc", record)])
        found = self.db.query("animacion")["nodes"][0]
        self.db.db.execute("DELETE FROM memory_term")
        self.assertFalse(self.db.integrity()["ok"])
        self.assertEqual(self.db.query("animacion")["status"], "UNAVAILABLE")
        self.assertGreater(self.db.reindex(), 0)
        self.assertTrue(self.db.integrity()["ok"])
        self.assertEqual(self.db.query("animacion")["nodes"][0], found)

    def test_limits_apply_to_high_degree_cycles_and_query_bytes(self):
        nodes = tuple(Node(f"work:{i}", "relational", f"Task {i}") for i in range(150))
        facts = tuple(relation("work:0", "related", n.id, "synthetic.md") for n in nodes[1:])
        facts += tuple(relation(n.id, "related", "work:0", "synthetic.md") for n in nodes[1:])
        self.db.sync([source("large", *nodes, facts=facts)])
        result = self.db.query("work:0", depth=4, limit=20, byte_budget=4096)
        self.assertEqual(result["status"], "PARTIAL")
        self.assertIn("degree_limit", result["bounds"])
        self.assertLessEqual(len(canonical_json(result).encode("utf-8")), 4096)
        self.assertLessEqual(len(result["nodes"]), 20)
        path = self.db.query("work:0", target="work:149", depth=2, byte_budget=512)
        self.assertLessEqual(len(canonical_json(path).encode("utf-8")), 512)
        self.assertIn("degree_limit", path["bounds"])
        with self.assertRaises(ValueError):
            self.db.query("x" * 2049)

    def test_context_is_explicit_and_must_match_the_public_projection(self):
        marker = source(MINDSET_INDEX_SOURCE, Node("memory:mindset-index", "metamemory", "Index"),
                        revision="compiled-a", collection="mindset")
        current = source("governance", Node("ref:policy", "procedural", "Budget rule"), collection="mindset")
        unselected = source("other", Node("private:lookalike", "procedural", "Budget unrelated"))
        self.db.sync([marker, current, unselected])
        good = contextual_recall(self.path, "budget", {"index_hash": "compiled-a"}, [{"id": "ref:policy"}], 4096)
        self.assertEqual([x["id"] for x in good["nodes"]], ["ref:policy"])
        self.assertEqual(good["nodes"][0]["reason"], "mindset_route")
        bad = contextual_recall(self.path, "budget", {"index_hash": "compiled-b"}, [], 4096)
        self.assertEqual(bad["reason"], "canonical_index_differs")

    def test_wrong_sqlite_schema_leaves_other_application_untouched(self):
        path = self.path.with_name("unrelated.sqlite")
        with closing(sqlite3.connect(path)) as other:
            with other:
                other.execute("CREATE TABLE unrelated (id INTEGER)")
        before = path.read_bytes()
        with self.assertRaisesRegex(ValueError, "unsupported or uninitialized"):
            MemoryStore(path, writable=True)
        self.assertEqual(path.read_bytes(), before)


class MemorySourceTests(unittest.TestCase):
    def test_genesis_outcomes_use_unique_row_provenance(self):
        def row(n, outcome):
            return canonical_json({"round": f"{n:04d}", "generation": 1, "result_sha": "a" * 40,
                                   "independent_review": {"status": "PASS"}, "outcome": outcome,
                                   "decision": "Panel evidence", "learning": "Check the relevant fixture."}).encode("utf-8")

        first = row(1, "discarded")
        with TemporaryDirectory() as area:
            path = Path(area) / "rounds.jsonl"
            path.write_bytes(first)
            before = genesis_projections(path, sha256(first).hexdigest(), observed=EARLY, effective=EARLY)
            both = first + row(2, "accepted")
            path.write_bytes(both)
            after = genesis_projections(path, sha256(both).hexdigest(), observed=LATE, effective=LATE)
        self.assertEqual(before[0].fingerprint(), after[0].fingerprint())
        self.assertIn(sha256(first.rstrip(b"\n")).hexdigest(), before[0].nodes[0].locator)
        self.assertEqual([entry.nodes[0].kind for entry in after], ["inhibitory", "experimental"])

    def test_public_projection_carries_metadata_for_present_canonical_documents(self):
        a = {"id": "ref:one", "kind": "reference", "title": "Title", "status": "active",
             "path": "references/one.md", "source_hash": "sha256:example", "excerpt": "Full example"}
        b = dict(a, id="metadata:only", source_hash=None)
        index = {"index_hash": "discovery-id", "documents": [a, b],
                 "edges": [{"from": a["id"], "type": "related", "to": b["id"]}]}
        result = public_catalog(index)
        self.assertEqual((result["scope"], result["index_hash"]), ("public", "discovery-id"))
        self.assertEqual(list(result["records"]), ["ref:one"])
        self.assertNotIn("Full example", canonical_json(result))
        self.assertNotIn("metadata:only", canonical_json(result))


class CoreMemoryReferenceTests(unittest.TestCase):
    def setUp(self):
        self.scope = {"kind": "prospect", "leadId": "11111111-1111-4111-8111-111111111111"}
        self.result = {"state": "available", "source_kind": "CANONICAL_PLATFORM", "observedAt": EARLY,
                       "data": {"kind": "context_explanation", "scope": self.scope,
                                "sourceRefs": [{"kind": "contact", "id": "22222222-2222-4222-8222-222222222222",
                                                "version": 1, "observedAt": EARLY},
                                               {"kind": "followup", "id": "33333333-3333-4333-8333-333333333333",
                                                "version": 2, "observedAt": EARLY}],
                                "ruleRefs": [{"id": "44444444-4444-4444-8444-444444444444", "version": 1}],
                                "conflicts": ["Stay in the provider"]}}
        self.calls = []

    def invoke(self, tool, args):
        self.calls.append((tool, args))
        return self.result

    def read(self, tools=(CORE_READ_TOOL,), authorized=lambda _: True):
        return read_references(self.scope, advertised=tools, invoke=self.invoke, authorized=authorized,
                               clock=lambda: LATE)

    def test_existing_core_contract_projects_only_references(self):
        result = self.read()
        self.assertEqual(self.calls, [(CORE_READ_TOOL, {"query": {"name": "explain_context", "scope": self.scope}})])
        self.assertEqual([ref["kind"] for ref in result["sourceRefs"]], ["contact", "followup"])
        self.assertTrue(result["moreInCore"])
        self.assertEqual(result["persistence"], "request_only")
        self.assertNotIn("Stay in the provider", canonical_json(result))

    def test_missing_tool_and_revocation_during_call_fail_closed(self):
        self.assertEqual(self.read(tools=("platform_sales_work",))["status"], "UNAVAILABLE")
        self.assertEqual(self.read(authorized=lambda _: 1)["status"], "UNAVAILABLE")
        self.assertEqual(self.calls, [])
        accesses = iter((True, False))
        self.assertEqual(self.read(authorized=lambda _: next(accesses))["status"], "UNAVAILABLE")
        self.assertEqual(len(self.calls), 1)

    def test_wrong_scope_version_or_conflict_shape_fails_closed(self):
        original = deepcopy(self.result)
        for field in ("version", "kind", "scope", "conflicts"):
            self.result = deepcopy(original)
            body = self.result["data"]
            if field == "version":
                del body["sourceRefs"][0]["version"]
            elif field == "kind":
                body["sourceRefs"][0]["kind"] = "draft"
            elif field == "scope":
                body["scope"] = {"kind": "workspace"}
            else:
                body["conflicts"] = "Wrong shape"
            with self.subTest(field=field):
                self.assertEqual(self.read()["status"], "UNAVAILABLE")


if __name__ == "__main__":
    unittest.main()
