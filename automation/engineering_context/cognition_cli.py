"""Opt-in local Cognition operations in the existing engineering-context CLI."""
from __future__ import annotations

from contextlib import nullcontext
from pathlib import Path

from .canonical import load_json_with_unique_members
from .cognition_contracts import (
    Deadline, INPUT_BYTES, OPS, Request, current, describe, fields, identifier, identities, label, result, rows,
)
from .cognition_evidence import recall, resolve, same_authorized_revision, visible_reference
from .memory_contract import Access, RELATIONS

RECEIPT_OPERATIONS = frozenset({"assess", "learn", "reason", "simulate", "prioritize"})


def _impact(payload: dict, store, access: Access) -> dict:
    fields(payload, {"subject"}, {"target", "depth", "direction", "relations"})
    subject = identifier(payload["subject"])
    target = identifier(payload["target"]) if "target" in payload else None
    depth = payload.get("depth", 2)
    if type(depth) is not int or not 1 <= depth <= 4:
        raise ValueError("invalid impact depth")
    relations = identities(payload.get("relations", ["depends_on", "requires"]), 8)
    if not relations or set(relations) - RELATIONS:
        raise ValueError("invalid impact relationships")
    direction = payload.get("direction", "in")
    if direction not in {"in", "out"}:
        raise ValueError("invalid impact direction")
    if store is None:
        return {"status": "UNAVAILABLE"}
    return store.query(subject, exact_only=True, access=access, target=target, direction=direction,
                       depth=depth, relations=relations, limit=8, byte_budget=6144)


def _prepare(payload: dict, evidence: dict) -> dict:
    fields(payload, {"objective", "operation", "required"}, {"states"})
    objective = label(payload["objective"])
    operation = identifier(payload["operation"])
    required = identities(payload["required"])
    unresolved = [ref for ref in required if not current(evidence, ref)]
    stages = [label(stage, 256) for stage in rows(payload.get("states", []), 8)]
    return {"status": "HELD" if not required or unresolved else "OWNER_AUTHORIZATION_REQUIRED",
            "level": "A2", "objective": objective, "requested_operation": operation,
            "prerequisites": required, "missing": unresolved, "suggested_stages": stages,
            "authority": "owner_session_required"}


def evaluate(request: Request, store=None, *, access: Access = Access(), receipt_reader=None) -> dict:
    """Run only the selected A0–A2 operation; owner execution is a separate interface."""
    deadline = Deadline.start(request.max_ms)
    evidence = {}
    operation = request.operation
    read_receipt = receipt_reader if operation in RECEIPT_OPERATIONS else None
    if store is not None:
        store.db.set_progress_handler(deadline.expired, 2000)
    try:
        for ref in request.references:
            if deadline.expired():
                return result(request, {"status": "ABSTAINED", "reason": "time_budget"}, {})
            evidence[ref.key] = resolve(store, ref, access, include_excerpt=operation == "recall",
                                        receipt_reader=read_receipt)
        if operation == "recall":
            fields(request.payload, set())
            output = recall(evidence)
        elif operation == "impact":
            output = _impact(request.payload, store, access)
        elif operation in {"reason", "simulate"}:
            from .cognition_reasoning import reason

            output = reason(request.payload, evidence, simulation=operation == "simulate")
        elif operation == "prioritize":
            from .cognition_executive import prioritize

            output = prioritize(request.payload, evidence)
        elif operation == "assess":
            from .cognition_guardian import assess

            output = assess(request.payload, evidence)
        elif operation == "learn":
            from .cognition_learning import learn

            output = learn(request.payload, evidence)
        else:
            output = _prepare(request.payload, evidence)
        if store is not None and (len(request.references) > 1 or read_receipt is not None):
            for ref in request.references:
                if deadline.expired():
                    return result(request, {"status": "ABSTAINED", "reason": "time_budget"}, {})
                if not same_authorized_revision(evidence[ref.key], resolve(store, ref, access)):
                    return result(request, {"status": "ABSTAINED", "reason": "source_changed_during_operation"}, {})
    except Exception:
        if deadline.expired():
            return result(request, {"status": "ABSTAINED", "reason": "time_budget"}, {})
        raise
    finally:
        if store is not None:
            store.db.set_progress_handler(None, 0)
    if deadline.expired():
        return result(request, {"status": "ABSTAINED", "reason": "time_budget"}, {})
    issues = {key: row["status"] for key, row in evidence.items() if not current(evidence, key)}
    status = output.get("status", "UNAVAILABLE")
    output["metacognition"] = {
        "unresolved_sources": issues,
        "selected_sources": len(evidence),
        "proof": "owner_evidence_required" if issues else "selected_scope",
        "review_required": status in {"ABSTAINED", "HELD", "RECOMMENDED", "PROPOSED", "OWNER_AUTHORIZATION_REQUIRED",
                                      "OWNER_REVIEW_REQUIRED", "INSUFFICIENT_EVIDENCE", "FINDINGS"},
    }
    return result(request, output, {key: visible_reference(row) for key, row in evidence.items()})


def _receipt_reader(path: Path, expected: str):
    from .memory_sources import pinned_bytes

    raw = pinned_bytes(path, expected, INPUT_BYTES)
    data = fields(load_json_with_unique_members(raw.decode("utf-8"), label="Cognition receipts"), {"schema", "receipts"})
    if data["schema"] != "melodiq-cognition/local-receipts/v1":
        raise ValueError("unsupported Cognition receipt inventory")
    receipts = {}
    for row in rows(data["receipts"], 24):
        fields(row, {"id", "source", "revision", "receipt"})
        key = tuple(identifier(row[name]) for name in ("id", "source", "revision"))
        if key in receipts or not isinstance(row["receipt"], dict):
            raise ValueError("ambiguous Cognition receipt")
        receipts[key] = row["receipt"]
    return lambda evidence: receipts.get(tuple(evidence[key] for key in ("id", "source", "revision")))


def add_cognition_command(sub, emit) -> None:
    command = sub.add_parser("cognition", help="Run an explicit local Cognition request (A0–A2)")
    entry = command.add_mutually_exclusive_group(required=True)
    entry.add_argument("--request", type=Path)
    entry.add_argument("--contract", choices=("all", *sorted(OPS)), help="Read the public versioned contract")
    command.add_argument("--db", type=Path, help="Reuse an existing Mindset Memory projection")
    command.add_argument("--local-genesis", action="store_true", help="Include the operator's separately scoped local Genesis")
    command.add_argument("--code-scope", action="append", default=[], help="Select a projected code scope")
    command.add_argument("--receipts", type=Path, help="Explicitly selected owner-verified local evidence")
    command.add_argument("--receipts-sha256", help="Trusted digest from the receipt producer")
    command.add_argument("--pretty", action="store_true")

    def run(args) -> int:
        if args.contract is not None:
            emit(describe(args.contract), args.pretty)
            return 0
        import sqlite3

        from .memory_cli import _access
        from .memory_store import MemoryStore

        try:
            if bool(args.receipts) != bool(args.receipts_sha256):
                raise ValueError("receipts require an explicit pinned digest")
            with args.request.open("rb") as stream:
                request = Request.decode(stream.read(INPUT_BYTES + 1))
            receipt_reader = (_receipt_reader(args.receipts, args.receipts_sha256)
                              if args.receipts and request.operation in RECEIPT_OPERATIONS else None)
            with (MemoryStore(args.db) if args.db else nullcontext()) as store:
                response = evaluate(request, store, access=_access(args), receipt_reader=receipt_reader)
        except (OSError, sqlite3.Error):
            emit({"status": "UNAVAILABLE", "reason": "storage_or_evidence_unavailable"}, args.pretty)
            return 2
        except (ValueError, KeyError, TypeError, RecursionError, AttributeError):
            emit({"status": "INVALID", "reason": "invalid_cognition_request_or_contract"}, args.pretty)
            return 2
        emit(response, args.pretty)
        return 0

    command.set_defaults(func=run)
