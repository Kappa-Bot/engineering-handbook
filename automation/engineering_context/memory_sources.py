"""Explicit, read-only adapters for Handbook artifacts and the sealed local Genesis ledger."""
from __future__ import annotations

from collections import defaultdict
from hashlib import sha256
from pathlib import Path
import re

from .canonical import load_json_with_unique_members, stable_hash
from .discovery import SCHEMA as DISCOVERY_SCHEMA
from .handbook_compile import verified_compiled_payloads
from .memory_contract import Node, Projection, relation

MINDSET = "mindset"
MINDSET_INDEX_SOURCE = "mindset:compiled-index"
GENESIS = "genesis"
GENESIS_SCOPE = "local.genesis"
PUBLIC_SCHEMA = "melodiq-memory/public-catalog/v1"
HEX = re.compile(r"[0-9a-f]{64}\Z")
COMMIT = re.compile(r"[0-9a-f]{40}\Z")
RECORD_KEY = re.compile(r"[a-z0-9][a-z0-9-]{0,135}\Z")
MAX_DISCOVERY = 8 * 1024 * 1024
MAX_LEDGER = 16 * 1024 * 1024

KINDS = {
    "policy": "procedural", "standard": "procedural", "playbook": "procedural",
    "governance": "procedural", "pattern": "procedural", "template": "procedural",
    "decision": "decisional", "implementation-plan": "prospective",
    "agent-execution-profile": "working", "predicate": "procedural",
    "trigger": "procedural", "context-unit": "procedural", "topic": "semantic",
    "verification-asset": "experimental", "generated-artifact": "metamemory",
}


def clipped(value: str, budget: int) -> str:
    return value.encode("utf-8")[:budget].decode("utf-8", errors="ignore").strip()


def pinned_bytes(path: Path, expected: str, maximum: int) -> bytes:
    if not HEX.fullmatch(expected) or not path.is_file() or path.stat().st_size > maximum:
        raise ValueError("invalid pinned memory input")
    with path.open("rb") as stream:
        raw = stream.read(maximum + 1)
    if len(raw) > maximum or sha256(raw).hexdigest() != expected:
        raise ValueError("memory input digest differs from the selected pin")
    return raw


def mindset_index(root: Path, *, expected: str | None = None) -> dict:
    """Load an explicitly pinned projection or the verified canonical compiler output."""
    location = root / "machine-readable" / "compiled"
    if expected:
        raw = pinned_bytes(location / "discovery.json", expected, MAX_DISCOVERY)
        index = load_json_with_unique_members(raw.decode("utf-8"), label="memory discovery index")
    else:
        artifacts, issues = verified_compiled_payloads(root, location)
        if issues:
            raise ValueError("canonical memory source compilation is stale")
        index = artifacts["discovery.json"]
    if index.get("schema") != DISCOVERY_SCHEMA:
        raise ValueError("unsupported memory discovery snapshot")
    actual = stable_hash({key: value for key, value in index.items() if key != "index_hash"})
    if index.get("index_hash") != actual:
        raise ValueError("memory discovery index identity differs")
    return index


def _lifecycle(status: str | None) -> str:
    if status in {None, "active", "accepted"}:
        return "active"
    if status in {"draft", "proposed"}:
        return "proposed"
    return "historical"


def mindset_projections(index: dict, *, observed: str, effective: str) -> list[Projection]:
    documents = {doc["id"]: doc for doc in index["documents"]}
    graph = {node["id"]: node for node in index["nodes"]}
    aliases = defaultdict(list)
    for topic in index["topics"]:
        for artifact in topic["artifacts"]:
            aliases[artifact].extend(topic["aliases"])
    facts = defaultdict(list)
    for edge in index["edges"]:
        source = graph[edge["from"]]
        locator = source.get("path") or "machine-readable/compiled/discovery.json#" + edge["from"]
        evidence = locator
        if (doc := documents.get(edge["from"])) and doc["source_hash"]:
            evidence = locator + "@" + doc["source_hash"]
        predicate = "contradicts" if edge["type"] == "conflicts" else edge["type"]
        facts[edge["from"]].append(relation(edge["from"], predicate, edge["to"], evidence))
    result = []
    for identity, data in sorted(graph.items()):
        doc = documents.get(identity)
        lifecycle = _lifecycle(data.get("status"))
        location = data.get("path") or "machine-readable/compiled/discovery.json#" + identity
        view = (doc or data)
        label = view.get("title") or identity
        if doc:
            keys = sorted(doc["terms"], key=lambda word: (-doc["terms"][word], word))[:96]
            note = f'{doc["status"]}. {doc["excerpt"]}'
            if doc["source_hash"]:
                location += "@" + doc["source_hash"]
        else:
            keys = []
            note = f'Knowledge graph entry of type {data["type"]}.'
        records = tuple(clipped(word, 160) for word in (*aliases[identity][:20], *keys))
        record = Node(identity, KINDS.get(data["type"], "relational"), clipped(label, 256),
                      clipped(note, 1080), location, records,
                      "owner_asserted" if lifecycle == "active" else "unverified", lifecycle=lifecycle)
        links = tuple(facts[identity])
        revision = stable_hash({"catalog_entry": data, "document_hash": view.get("source_hash"),
                                "node": record.__dict__, "relations": [edge.__dict__ for edge in links]})
        result.append(Projection(f"mindset:{identity}", MINDSET, revision, "mindset", "public",
                                 "public", "canonical", observed, effective, (record,), links))
    marker = Node("memory:mindset-index", "metamemory", "Verified Mindset discovery projection",
                  f'{len(documents)} catalog documents, {len(graph)} graph entities and {len(index["edges"])} registered relations.',
                  "machine-readable/compiled/discovery.json", verification="observed")
    result.append(Projection(MINDSET_INDEX_SOURCE, MINDSET, index["index_hash"], "mindset", "public",
                             "public", "canonical", observed, effective, (marker,)))
    return result


def public_catalog(index: dict) -> dict:
    """Package verified public catalog metadata, independent of the local store."""
    nodes = {
        row["id"]: {"kind": KINDS.get(row["kind"], "relational"),
                    "title": row["title"], "status": row["status"],
                    "path": row["path"], "sha256": row["source_hash"]}
        for row in index["documents"] if row["source_hash"]
    }
    edges = defaultdict(list)
    for row in index["edges"]:
        if row["from"] in nodes and row["to"] in nodes:
            predicate = "contradicts" if row["type"] == "conflicts" else row["type"]
            edges[row["from"]].append([predicate, row["to"]])
    for identity, outgoing in edges.items():
        nodes[identity]["relations"] = sorted(outgoing)
    return {"schema": PUBLIC_SCHEMA, "index_hash": index["index_hash"],
            "scope": "public", "records": nodes}


def genesis_projections(path: Path, expected: str, *, observed: str, effective: str) -> list[Projection]:
    """Project reviewed outcomes, with the original content left in its local dossier."""
    lines = pinned_bytes(path, expected, MAX_LEDGER).splitlines()
    if not 1 <= len(lines) <= 1000:
        raise ValueError("invalid Genesis inventory")
    records = []
    for seq, line in enumerate(lines, start=1):
        row = load_json_with_unique_members(line.decode("utf-8"), label="Genesis round")
        round_id = f"{seq:04d}"
        review = row.get("independent_review")
        if (row.get("round") != round_id or row.get("generation") != (seq - 1) // 50 + 1
                or not isinstance(review, dict) or review.get("status") != "PASS"
                or not COMMIT.fullmatch(row.get("result_sha", ""))):
            raise ValueError("Genesis round or evidence does not match the sealed sequence")
        outcome = row.get("outcome")
        if outcome not in {"accepted", "discarded"}:
            raise ValueError("Genesis projection requires a conclusive independently reviewed outcome")
        candidate = row.get("work_key", "")
        tokens = candidate.replace("-", " ") if isinstance(candidate, str) and RECORD_KEY.fullmatch(candidate) else ""
        summary = " ".join((f"Disposition {outcome}.", clipped(row["decision"], 400), clipped(row["learning"], 480)))
        identity = "genesis:" + round_id
        revision = "sha256:" + sha256(line).hexdigest()
        node = Node(identity, "inhibitory" if outcome == "discarded" else "experimental",
                    f"Genesis {round_id}" + (f" · {tokens}" if tokens else ""), summary,
                    f"genesis:rounds.jsonl#L{seq}@{revision}",
                    (outcome, row["result_sha"]), "observed")
        records.append(Projection(identity, GENESIS, revision, "genesis-ledger", GENESIS_SCOPE,
                                  "scoped", "evidence", observed, effective, (node,)))
    return records
