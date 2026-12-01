"""Offline receiver tests based on two short, real Graphify 0.9.124 exports."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from automation.engineering_context.memory_contract import Access
from automation.engineering_context.memory_graphify import graphify_projections
from automation.engineering_context.memory_store import MemoryStore


SCOPE = Access(frozenset({"code.panel"}))
FIRST = "2026-01-01"
SECOND = "2026-02-01"
RAW_PINS = {
    "ship": "8c0ac60b747560ec2792e0c75ac037ddd6f4a5eb460372ba093f7e9df32abfbb",
    "dispatch": "7479939e5579a3f1802b4a62bf35425208cddcf716f81e67dfb6cc39d661606a",
}


def encoded(data):
    return json.dumps(data, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def staged_export(folder, symbol):
    """Reconstruct and check the exact native JSON bytes, without a Graphify dependency."""
    folder.mkdir()
    sources = {"delivery.py": f"def {symbol}():\n    return 'ok'\n".encode()}
    if symbol == "ship":
        sources["obsolete.py"] = b"FLAG = 2\n"
    for name, raw in sources.items():
        (folder / name).write_bytes(raw)
    nodes = []
    for name in sources:
        identity = Path(name).stem
        nodes.append({"id": identity, "label": name, "file_type": "code", "source_file": name,
                      "source_location": "L1", "_origin": "ast"})
        if name == "delivery.py":
            nodes.append({"id": f"delivery_{symbol}", "label": f"{symbol}()", "file_type": "code",
                          "source_file": name, "source_location": "L1", "_callable": True, "_origin": "ast"})
    edges = [{"source": "delivery", "target": f"delivery_{symbol}", "relation": "contains",
              "confidence": "EXTRACTED", "source_file": "delivery.py", "source_location": "L1",
              "weight": 1.0, "_origin": "ast"}]
    graph = {"nodes": nodes, "edges": edges, "hyperedges": [], "input_tokens": 0,
             "output_tokens": 0, "multigraph": False}
    raw = encoded(graph)
    if sha(raw) != RAW_PINS[symbol]:
        raise AssertionError("Fixture bytes differ from the captured native Graphify release")
    (folder / "graph.json").write_bytes(raw)

    def proof(row):
        return {"source_file": row["source_file"], "source_location": row["source_location"],
                "source_sha256": sha(sources[row["source_file"]]), "origin": "ast"}

    artifact = {"producer": "graphifyy", "version": "0.9.124",
                "commit": "d249de367088771edfe9acbc9613583899cafc89",
                "wheel_sha256": "c810ea2a8a3cc9b6680b959d6ad783aa3bc764af3b262df3d82c0387b977cd2f",
                "mode": "extract --code-only --no-cluster --no-dedup",
                "path": f"{symbol}/graph.json", "sha256": sha(raw), "bytes": len(raw),
                "source_root": symbol, "raw_keys": sorted(graph), "raw_schema_version": None}
    return {"schema": "melodiq-memory.graphify-evidence-panel.v1", "id": symbol, "scope": "code.panel",
            "artifact": artifact,
            "sources": [{"path": name, "sha256": sha(source), "bytes": len(source)}
                        for name, source in sources.items()],
            "nodes": [{key: row[key] for key in ("id", "label", "file_type")} | proof(row) for row in nodes],
            "edges": [{key: row[key] for key in ("source", "target", "relation", "confidence")} | proof(row)
                      for row in edges]}


class GraphifyMemoryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / "envelope.json"

    def read(self, envelope, effective=FIRST, expected=None):
        data = encoded(envelope)
        self.path.write_bytes(data)
        return graphify_projections(self.path, expected or sha(data), "panel",
                                    observed=effective, effective=effective)

    def test_pinned_code_is_visible_only_in_its_scope_and_replacement_retires_old_evidence(self):
        first = self.read(staged_export(self.root / "ship", "ship"))
        second = self.read(staged_export(self.root / "dispatch", "dispatch"), SECOND)
        db_path = self.root / "memory.sqlite"
        with MemoryStore(db_path, writable=True, clock=lambda: "2026-03-01") as writer:
            self.assertEqual(writer.sync(first, collection="code.panel", effective_at=FIRST)["added"], 2)
            self.assertEqual(writer.sync(first, collection="code.panel", effective_at=FIRST)["unchanged"], 2)
            ids = {n.title: n.id for projection in first for n in projection.nodes}
            hit = writer.query(ids["delivery.py"], target=ids["ship()"], access=SCOPE,
                               relations=("contains",), depth=1)
            raw = (self.root / "ship" / "delivery.py").read_bytes()
            self.assertEqual(hit["status"], "COMPLETE")
            self.assertEqual([edge["evidence"] for edge in hit["route"]],
                             [f"delivery.py#L1@sha256:{sha(raw)} Graphify 0.9.124 EXTRACTED"])
            self.assertEqual(hit["route"][0]["provenance"]["authority"], "derived")
            change = writer.sync(second, collection="code.panel", effective_at=SECOND)
            self.assertEqual(change, {"added": 0, "changed": 1, "unchanged": 0, "retired": 1})

        with MemoryStore(db_path, clock=lambda: "2026-03-01") as reader:
            for title in ("ship()", "obsolete.py"):
                old_id = ids[title]
                self.assertEqual(reader.query(old_id, target=old_id, access=SCOPE)["status"], "UNAVAILABLE")
                self.assertEqual(reader.query(old_id, target=old_id, as_of=FIRST, access=SCOPE)["status"], "COMPLETE")
            fresh = reader.query("dispatch", access=SCOPE)
            self.assertEqual([n["title"] for n in fresh["nodes"]], ["dispatch()"])
            hidden = reader.query("dispatch", access=Access())
            self.assertEqual(hidden["status"], "UNAVAILABLE")
            self.assertFalse(any(hidden[k] for k in ("nodes", "facts", "route", "conflicts")))
            self.assertNotIn("delivery.py", json.dumps(hidden))

    def test_rejects_unpinned_envelope_producer_and_noncanonical_source_path(self):
        env = staged_export(self.root / "ship", "ship")
        with self.assertRaisesRegex(ValueError, "digest"):
            self.read(env, expected="0" * 64)
        with self.assertRaisesRegex(ValueError, "producer"):
            self.read(env | {"artifact": env["artifact"] | {"version": "0.9.125"}})
        with self.assertRaises(ValueError):
            self.read(env | {"scope": "code.other-panel"})
        with self.assertRaisesRegex(ValueError, "location"):
            self.read(env | {"artifact": env["artifact"] | {"path": "./ship/graph.json"}})
        (self.root / "ship" / "delivery.py").write_bytes(b"def ship():\n    return 'no'\n")
        with self.assertRaisesRegex(ValueError, "digest"):
            self.read(env)
