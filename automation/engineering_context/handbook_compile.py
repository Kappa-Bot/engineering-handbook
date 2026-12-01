from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any

from .canonical import canonical_json, estimate_tokens, stable_hash
from .handbook_source import ALLOWED_PHASES, AgentContextError, KnowledgeUnit, extract_agent_context, extract_source_id
from .discovery import GOVERNED_KINDS, build_discovery, document_metadata, read_catalog_snapshot

COMPILED_SCHEMA = "handbook-compiled/v1"
COMPILER_SCHEMA = 3
OUTPUT_FILES = ("manifest.json", "graph.json", "routing.json", "planning.json", "implementation.json", "verification.json", "discovery.json")
CANONICAL_DIRS = ("governance", "policies", "standards", "patterns", "playbooks", "references")


@dataclass(frozen=True)
class CompileResult:
    changed_files: tuple[str, ...]
    skipped_sources: tuple[str, ...]
    handbook_hash: str


def _discover_markdown(root: Path) -> list[Path]:
    roots = [root / name for name in CANONICAL_DIRS if (root / name).is_dir()]
    if not roots:
        roots = [root]
    compiled_dir = root / "machine-readable/compiled"
    files: list[Path] = []
    for base in roots:
        files.extend(
            path for path in base.rglob("*.[mM][dD]")
            if not path.is_relative_to(compiled_dir) and not path.is_dir()
        )
    return sorted(set(files), key=lambda p: p.relative_to(root).as_posix())


def _load_json(path: Path, default: Any) -> Any:
    try:
        text = path.read_text(encoding="utf-8")
    except (FileNotFoundError, UnicodeDecodeError):
        return default
    try:
        return json.loads(text)
    except (ValueError, RecursionError):
        return default


def _previous_units(output_dir: Path, artifact_hashes: Any) -> dict[str, dict[str, Any]]:
    merged: dict[str, dict[str, Any]] = {}
    if not isinstance(artifact_hashes, dict):
        return merged
    for name in ("planning.json", "implementation.json", "verification.json"):
        expected = artifact_hashes.get(name)
        if not isinstance(expected, str):
            continue
        payload = _load_json(output_dir / name, {})
        if not isinstance(payload, dict) or payload.get("schema") != COMPILED_SCHEMA:
            continue
        try:
            if stable_hash(payload) != expected:
                continue
        except UnicodeEncodeError:
            continue
        units = payload.get("units")
        if not isinstance(units, list) or not all(isinstance(unit, dict) and isinstance(unit.get("id"), str) for unit in units):
            continue
        for unit in units:
            merged.setdefault(unit["id"], unit)
    return merged


def _unit_record(unit: KnowledgeUnit) -> dict[str, Any]:
    record = unit.as_dict()
    record["estimated_tokens"] = estimate_tokens(unit.text)
    return record


def _normalized_record(unit: dict[str, Any], source_id: str) -> dict[str, Any]:
    record = dict(unit)
    record["source"] = source_id
    record["sources"] = sorted(set(record.get("sources", [source_id])))
    record["covers"] = sorted(set(record.get("covers", [])))
    record["activate_when"] = sorted(set(record.get("activate_when", [])))
    record["activate_all"] = sorted(set(record.get("activate_all", [])))
    record["phase"] = sorted(set(record.get("phase", [])))
    record["requires"] = sorted(set(record.get("requires", [])))
    record["excludes"] = sorted(set(record.get("excludes", [])))
    record["estimated_tokens"] = int(record.get("estimated_tokens", estimate_tokens(record.get("text", ""))))
    return record


def _phase_match(unit: dict[str, Any], phase: str) -> bool:
    phases = unit.get("phase", [])
    return not phases or phase in phases


def _build_artifacts(
    root: Path,
    previous_sources: Any,
    prev_units: dict[str, dict[str, Any]],
) -> tuple[dict[str, Any], tuple[str, ...], str]:
    units_by_source: dict[str, list[dict[str, Any]]] = {}
    source_meta: dict[str, dict[str, Any]] = {}
    skipped: list[str] = []

    machine_readable = root / "machine-readable"
    has_catalog = (machine_readable / "catalog.yaml").is_file()
    if not has_catalog and (machine_readable / "discovery").exists():
        raise AgentContextError("missing catalog for Handbook discovery")
    catalog_snapshot = read_catalog_snapshot(root)
    catalog = {item["path"]: item for item in catalog_snapshot[0]}

    for path in _discover_markdown(root):
        text = path.read_text(encoding="utf-8")
        if "```json agent-context" not in text:
            continue
        rel = path.relative_to(root).as_posix()
        source_id = extract_source_id(text)
        if has_catalog:
            item = catalog.get(rel)
            if not item or item["kind"] not in GOVERNED_KINDS:
                raise AgentContextError(f"context source is not a governed catalog entry: {rel}")
            fields = document_metadata(text, artifact_id=item["id"])
            for key in ("id", "kind", "status"):
                if fields.get(key) != item[key]:
                    raise AgentContextError(f"context source/catalog {key} mismatch: {rel}")
            if item["status"] != "active":
                continue
        if source_id in source_meta:
            raise AgentContextError(f"duplicate source id {source_id}: {source_meta[source_id]['path']} and {rel}")
        parsed_records = [_unit_record(unit) for unit in extract_agent_context(text, rel)]
        source_hash = stable_hash({"source": source_id, "units": parsed_records})
        units_by_source[source_id] = parsed_records
        source_meta[source_id] = {"path": rel, "source_hash": source_hash}

    all_units: dict[str, dict[str, Any]] = {}
    for source_id in sorted(units_by_source):
        records = [_normalized_record(unit, source_id) for unit in units_by_source[source_id]]
        prev = previous_sources.get(source_id) if isinstance(previous_sources, dict) else None
        ids = [record["id"] for record in records]
        if (
            ids
            and isinstance(prev, dict)
            and prev.get("source_hash") == source_meta[source_id]["source_hash"]
            and prev.get("compiler_schema") == COMPILER_SCHEMA
            and prev.get("unit_ids") == sorted(ids)
            and all(uid in prev_units for uid in ids)
        ):
            cached = [prev_units[uid] for uid in ids]
            # An internally consistent cache may still describe older source units.
            if stable_hash(cached) == stable_hash(records):
                records = cached
                skipped.append(source_id)
        for record in records:
            uid = record["id"]
            if uid in all_units:
                raise AgentContextError(f"duplicate global unit id {uid}")
            all_units[uid] = record

    for unit in all_units.values():
        missing = [uid for uid in unit.get("requires", []) if uid not in all_units]
        if missing:
            raise AgentContextError(f"unit {unit['id']} requires unknown units: {', '.join(missing)}")

    graph = {uid: all_units[uid].get("requires", []) for uid in sorted(all_units) if all_units[uid].get("requires")}
    routing: dict[str, list[str]] = {}
    for uid in sorted(all_units):
        predicates = set(all_units[uid].get("activate_when", [])) | set(all_units[uid].get("activate_all", []))
        for predicate in predicates:
            routing.setdefault(predicate, []).append(uid)
    routing = {key: sorted(value) for key, value in sorted(routing.items())}

    for source_id, units in units_by_source.items():
        req_records: list[dict[str, Any]] = []
        for unit in units:
            for req in unit.get("requires", []):
                if req in all_units:
                    req_records.append(all_units[req])
        dependency_hash = stable_hash(req_records)
        unit_records = [all_units[uid] for uid in sorted(u["id"] for u in units)]
        output_hash = stable_hash(unit_records)
        source_meta[source_id].update({
            "compiler_schema": COMPILER_SCHEMA,
            "dependency_hash": dependency_hash,
            "output_hash": output_hash,
            "unit_ids": sorted(u["id"] for u in units),
        })

    discovery = build_discovery(root, all_units, catalog_snapshot=catalog_snapshot)
    # A phase view must contain the prerequisites of every unit it exposes.
    for uid, unit in sorted(all_units.items()):
        for dependency_id in unit["requires"]:
            missing_phases = sorted(
                phase for phase in ALLOWED_PHASES
                if _phase_match(unit, phase) and not _phase_match(all_units[dependency_id], phase)
            )
            if missing_phases:
                raise AgentContextError(
                    f"unit {uid} requires {dependency_id}, unavailable in phases: {', '.join(missing_phases)}"
                )
    handbook_hash = stable_hash({"sources": {sid: meta["output_hash"] for sid, meta in sorted(source_meta.items())}, "discovery": discovery["index_hash"]})
    manifest = {
        "schema": COMPILED_SCHEMA,
        "compiler_schema": COMPILER_SCHEMA,
        "handbook_hash": handbook_hash,
        "discovery_hash": discovery["index_hash"],
        "sources": {sid: source_meta[sid] for sid in sorted(source_meta)},
    }
    payloads: dict[str, Any] = {
        "manifest.json": manifest,
        "graph.json": {"schema": COMPILED_SCHEMA, "edges": graph},
        "routing.json": routing,
        "discovery.json": discovery,
        "planning.json": {"schema": COMPILED_SCHEMA, "units": [all_units[uid] for uid in sorted(all_units) if _phase_match(all_units[uid], "planning")]},
        "implementation.json": {"schema": COMPILED_SCHEMA, "units": [all_units[uid] for uid in sorted(all_units) if _phase_match(all_units[uid], "implementation")]},
        "verification.json": {"schema": COMPILED_SCHEMA, "units": [all_units[uid] for uid in sorted(all_units) if _phase_match(all_units[uid], "verification")]},
    }
    # Stable-bootstrap validation can check source/index freshness and artifact
    # integrity without importing or executing downloaded candidate Python.
    manifest["artifact_hashes"] = {name: stable_hash(payload) for name, payload in sorted(payloads.items()) if name != "manifest.json"}

    return payloads, tuple(sorted(skipped)), handbook_hash


class InvalidHandbookRoot(AgentContextError):
    """The selected Handbook source root is missing or is not a directory."""


class InvalidCompiledOutput(AgentContextError):
    """The compiled output directory or an artifact slot is invalid."""


def _handbook_directory(root: Path) -> Path:
    root = root.resolve()
    if not root.is_dir():
        raise InvalidHandbookRoot(f"Handbook source root must be an existing directory ({root}).")
    return root


def compile_handbook(root: Path, output_dir: Path) -> CompileResult:
    root = _handbook_directory(root)
    output_dir = output_dir.resolve()
    if output_dir.exists() and not output_dir.is_dir():
        raise InvalidCompiledOutput(f"Compiled output path must be a directory ({output_dir}).")
    output_dir.mkdir(parents=True, exist_ok=True)


    for filename in OUTPUT_FILES:
        target = output_dir / filename
        if not target.is_file() and target.exists():
            raise InvalidCompiledOutput(f"expected compiled artifact file {target}")

    previous_manifest = _load_json(output_dir / "manifest.json", {})
    previous_sources = previous_manifest.get("sources", {}) if isinstance(previous_manifest, dict) else {}
    previous_hashes = previous_manifest.get("artifact_hashes") if isinstance(previous_manifest, dict) else None
    prev_units = _previous_units(output_dir, previous_hashes)

    payloads, skipped, handbook_hash = _build_artifacts(root, previous_sources, prev_units)
    changed: list[str] = []
    for filename in OUTPUT_FILES:
        target = output_dir / filename
        new_bytes = canonical_json(payloads[filename]).encode("utf-8")
        old_bytes = target.read_bytes() if target.exists() else None
        if old_bytes != new_bytes:
            target.write_bytes(new_bytes)
            changed.append(filename)

    return CompileResult(tuple(changed), skipped, handbook_hash)


def _compare_compiled(output_dir: Path, expected: Iterable[tuple[str, bytes]]) -> list[str]:
    output_dir = output_dir.resolve()
    problems: list[str] = []
    for filename, expected_bytes in expected:
        actual = output_dir / filename
        if not actual.is_file():
            problem = "expected compiled artifact file" if actual.exists() else "missing"
            problems.append(f"{problem} {actual}")
        elif actual.read_bytes() != expected_bytes:
            problems.append(f"stale {actual}")
    return problems


def verified_compiled_payloads(root: Path, output_dir: Path) -> tuple[dict[str, Any], list[str]]:
    """Return the canonical views only when every published artifact matches them."""
    try:
        root = _handbook_directory(root)
    except InvalidHandbookRoot as exc:
        return {}, [str(exc)]
    payloads, _, _ = _build_artifacts(root, {}, {})
    expected = ((filename, canonical_json(payloads[filename]).encode("utf-8")) for filename in OUTPUT_FILES)
    problems = _compare_compiled(output_dir, expected)
    return ({}, problems) if problems else (payloads, [])


def check_compiled_fresh(root: Path, output_dir: Path) -> list[str]:
    _, problems = verified_compiled_payloads(root, output_dir)
    return problems


def main(argv: list[str] | None = None) -> int:
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args(argv)
    try:
        result = compile_handbook(args.root, args.output)
    except (InvalidHandbookRoot, InvalidCompiledOutput) as exc:
        parser.error(str(exc))
    print(json.dumps({"changed_files": list(result.changed_files), "skipped_sources": list(result.skipped_sources), "handbook_hash": result.handbook_hash}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
