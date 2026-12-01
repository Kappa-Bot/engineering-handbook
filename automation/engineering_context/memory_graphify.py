"""Read a pinned code-only Graphify artifact without invoking Graphify."""
from __future__ import annotations

from collections import defaultdict
from hashlib import sha256
from pathlib import Path, PurePosixPath
import re

from .canonical import load_json_with_unique_members, stable_hash
from .memory_contract import Node, Projection, relation
from .memory_sources import clipped, pinned_bytes

GRAPHIFY_SCHEMA = "melodiq-memory.graphify-evidence-panel.v1"
GRAPHIFY_VERSION = "0.9.124"
GRAPHIFY_COMMIT = "d249de367088771edfe9acbc9613583899cafc89"
GRAPHIFY_WHEEL = "c810ea2a8a3cc9b6680b959d6ad783aa3bc764af3b262df3d82c0387b977cd2f"
MODE = "extract --code-only --no-cluster --no-dedup"
RAW_KEYS = {"nodes", "edges", "hyperedges", "input_tokens", "output_tokens", "multigraph"}
CODE_SUFFIX = {".py", ".js", ".jsx", ".ts", ".tsx"}
RELATION_MAP = {"imports": "depends_on", "imports_from": "depends_on", "calls": "calls",
                "inherits": "inherits", "contains": "contains"}
ORIGIN_KEYS = ("source_file", "source_location")
LINE = re.compile(r"L([1-9][0-9]{0,6})\Z")
PROJECT = re.compile(r"[a-z0-9][a-z0-9-]{0,47}\Z")
INPUT_LIMIT = 8 * 1024 * 1024
SOURCE_BYTES_LIMIT = 32 * 1024 * 1024


def _inside(root: Path, portable: str) -> Path:
    relative = PurePosixPath(portable)
    if (relative.as_posix() != portable or relative.is_absolute() or "\\" in portable or ":" in portable
            or ".." in relative.parts or not relative.parts):
        raise ValueError("unapproved Graphify input location")
    value = root / relative
    for part in (value, *value.parents):
        if part == root:
            break
        if part.is_symlink() or part.exists() and getattr(part.lstat(), "st_file_attributes", 0) & 0x400:
            raise ValueError("Graphify inputs must be ordinary paths")
    if not value.resolve().is_relative_to(root):
        raise ValueError("Graphify input leaves its evidence directory")
    return value


def _read_pinned(root: Path, data: dict, key: str) -> bytes:
    raw = pinned_bytes(_inside(root, data[key]), data["sha256"], INPUT_LIMIT)
    if len(raw) != data["bytes"]:
        raise ValueError("Graphify input length differs from its manifest")
    return raw


def _verify_artifact(graph: dict, pin: dict) -> None:
    if (set(graph) != RAW_KEYS or set(pin["raw_keys"]) != RAW_KEYS
            or pin["raw_schema_version"] is not None
            or any(type(graph[key]) is not int or graph[key] != 0 for key in ("input_tokens", "output_tokens"))
            or graph["hyperedges"] != []):
        raise ValueError("unexpected Graphify code-only artifact format")


def bind_graphify(raw_file: Path, source_root: Path, output: Path, expected: str, project: str) -> dict:
    """Build a reproducible manifest over an explicitly selected Graphify result."""
    if not PROJECT.fullmatch(project):
        raise ValueError("invalid code scope")
    root = output.parent.resolve()
    raw_path = raw_file.absolute().relative_to(root).as_posix()
    sources_path = source_root.absolute().relative_to(root).as_posix()
    tree = _inside(root, sources_path)
    raw = pinned_bytes(_inside(root, raw_path), expected, INPUT_LIMIT)
    graph = load_json_with_unique_members(raw.decode("utf-8"), label="raw Graphify graph")
    pin = {"producer": "graphifyy", "version": GRAPHIFY_VERSION, "commit": GRAPHIFY_COMMIT,
           "wheel_sha256": GRAPHIFY_WHEEL, "mode": MODE, "path": raw_path, "sha256": expected,
           "bytes": len(raw), "raw_keys": sorted(graph), "raw_schema_version": None, "source_root": sources_path}
    _verify_artifact(graph, pin)
    if len(graph["nodes"]) > 16000 or len(graph["edges"]) > 64000:
        raise ValueError("Graphify artifact exceeds local import budgets")
    paths = sorted({row["source_file"] for key in ("nodes", "edges") for row in graph[key]})
    if len(paths) > 3000 or len({name.casefold() for name in paths}) != len(paths):
        raise ValueError("ambiguous or oversized Graphify source inventory")
    sources = {}
    line_counts = {}
    total = 0
    for path in paths:
        if PurePosixPath(path).suffix not in CODE_SUFFIX:
            raise ValueError("unsupported Graphify source type")
        with _inside(tree, path).open("rb") as stream:
            content = stream.read(min(INPUT_LIMIT, SOURCE_BYTES_LIMIT - total) + 1)
        total += len(content)
        if len(content) > INPUT_LIMIT or total > SOURCE_BYTES_LIMIT:
            raise ValueError("Graphify source proof exceeds the byte budget")
        sources[path] = {"path": path, "bytes": len(content), "sha256": sha256(content).hexdigest()}
        line_counts[path] = len(content.decode("utf-8").splitlines())

    def evidence(row: dict, keys: tuple[str, ...]) -> dict:
        selected = {key: row[key] for key in (*keys, *ORIGIN_KEYS)}
        selected.update(origin=row["_origin"], source_sha256=sources[row["source_file"]]["sha256"])
        _verified_location(row, selected, sources, line_counts)
        return selected

    return {"schema": GRAPHIFY_SCHEMA, "scope": "code." + project, "artifact": pin, "sources": list(sources.values()),
            "nodes": [evidence(row, ("id", "label", "file_type")) for row in graph["nodes"]],
            "edges": [evidence(row, ("source", "target", "relation", "confidence")) for row in graph["edges"]]}


def _verified_location(raw: dict, recorded: dict, file_pins: dict, line_counts: dict) -> tuple[str, str]:
    source, location = (raw[name] for name in ORIGIN_KEYS)
    line = LINE.fullmatch(location) if isinstance(location, str) else None
    if (source not in line_counts or not line or int(line[1]) > line_counts[source]
            or raw.get("_origin") != "ast" or recorded["origin"] != "ast"
            or recorded["source_sha256"] != file_pins[source]["sha256"]
            or any(raw[k] != recorded[k] for k in ORIGIN_KEYS)):
        raise ValueError("unverified Graphify origin or file location")
    return source, location


def graphify_projections(envelope_file: Path, expected: str, project: str, *,
                         observed: str, effective: str) -> list[Projection]:
    if not PROJECT.fullmatch(project):
        raise ValueError("invalid code scope")
    envelope_file = envelope_file.resolve()
    envelope = load_json_with_unique_members(
        pinned_bytes(envelope_file, expected, INPUT_LIMIT).decode("utf-8"), label="Graphify envelope")
    scope = "code." + project
    if envelope.get("scope") != scope:
        raise ValueError("Graphify evidence is pinned to a different local scope")
    pin = envelope["artifact"]
    if (envelope.get("schema"), pin["producer"], pin["version"], pin["commit"], pin["wheel_sha256"], pin["mode"]) != (
            GRAPHIFY_SCHEMA, "graphifyy", GRAPHIFY_VERSION, GRAPHIFY_COMMIT, GRAPHIFY_WHEEL,
            MODE):
        raise ValueError("unsupported or unpinned Graphify producer")
    root = envelope_file.parent
    graph = load_json_with_unique_members(_read_pinned(root, pin, "path").decode("utf-8"), label="raw Graphify graph")
    _verify_artifact(graph, pin)
    if len(graph["nodes"]) > 16000 or len(graph["edges"]) > 64000 or len(envelope["sources"]) > 3000:
        raise ValueError("Graphify artifact exceeds local import budgets")
    source_root = _inside(root, pin["source_root"])
    file_pins = {item["path"]: item for item in envelope["sources"]}
    if (len(file_pins) != len(envelope["sources"])
            or len({name.casefold() for name in file_pins}) != len(file_pins)):
        raise ValueError("ambiguous Graphify source inventory")
    selected = {name: desc for name, desc in file_pins.items() if PurePosixPath(name).suffix in CODE_SUFFIX}
    sizes = [item["bytes"] for item in selected.values()]
    if any(type(size) is not int or not 0 <= size <= INPUT_LIMIT for size in sizes) or sum(sizes) > SOURCE_BYTES_LIMIT:
        raise ValueError("Graphify source proof exceeds the byte budget")
    line_counts = {name: len(_read_pinned(source_root, desc, "path").decode("utf-8").splitlines())
                   for name, desc in selected.items()}

    ownership = {}
    nodes = defaultdict(list)
    for raw, entry in zip(graph["nodes"], envelope["nodes"], strict=True):
        source, loc = _verified_location(raw, entry, file_pins, line_counts)
        if raw["file_type"] != "code" or any(raw[k] != entry[k] for k in ("id", "label", "file_type")):
            raise ValueError("external graph entry differs from its code-only proof")
        if raw["id"] in ownership:
            raise ValueError("ambiguous Graphify symbol identity")
        identity = scope + ":" + stable_hash([source, raw["id"]]).removeprefix("sha256:")
        ownership[raw["id"]] = identity
        locator = f'{source}#{loc}@sha256:{file_pins[source]["sha256"]}'
        nodes[source].append(Node(identity, "relational", clipped(raw["label"], 256),
                                  "Code structure extracted by Graphify from the pinned file.", locator,
                                  (clipped(raw["id"], 160), source), "observed"))

    links = defaultdict(dict)
    for raw, entry in zip(graph["edges"], envelope["edges"], strict=True):
        source, loc = _verified_location(raw, entry, file_pins, line_counts)
        if any(raw[k] != entry[k] for k in ("source", "target", "relation", "confidence")):
            raise ValueError("Graphify relation differs from its code-only proof")
        confidence = raw["confidence"]
        predicate = RELATION_MAP.get(raw["relation"])
        if confidence not in {"EXTRACTED", "INFERRED"} or predicate is None:
            continue
        if raw["source"] not in ownership or raw["target"] not in ownership:
            raise ValueError("Graphify relation has an unresolved endpoint")
        evidence = f'{source}#{loc}@sha256:{file_pins[source]["sha256"]} Graphify {GRAPHIFY_VERSION} {confidence}'
        edge = relation(ownership[raw["source"]], predicate, ownership[raw["target"]], evidence,
                        verification="observed" if confidence == "EXTRACTED" else "inferred")
        links[source][edge.id] = edge
    result = []
    for source in sorted(line_counts):
        entries = tuple(sorted(nodes[source], key=lambda row: row.id))
        facts = tuple(sorted(links[source].values(), key=lambda row: row.id))
        if not entries and not facts:
            continue
        revision = stable_hash({"file": file_pins[source]["sha256"], "producer": GRAPHIFY_COMMIT,
                                "nodes": [row.__dict__ for row in entries], "facts": [row.__dict__ for row in facts]})
        identity = scope + ":source:" + stable_hash(source).removeprefix("sha256:")
        result.append(Projection(identity, scope, revision, "graphify", scope, "scoped", "derived",
                                 observed, effective, entries, facts))
    return result
