"""Scoped evidence projection from the existing Memory store."""
from __future__ import annotations

from collections.abc import Callable

from .cognition_contracts import EvidenceRef
from .memory_contract import Access

SUPPORTED_AUTHORITIES = frozenset({"canonical", "owner", "evidence"})
SUPPORTED_VERIFICATION = frozenset({"observed", "owner_asserted"})


def trusted(row: dict) -> bool:
    return row.get("authority") in SUPPORTED_AUTHORITIES and row.get("verification") in SUPPORTED_VERIFICATION


def resolve(store, ref: EvidenceRef, access: Access, *,
            include_excerpt: bool = False,
            receipt_reader: Callable[[dict], dict | None] | None = None) -> dict:
    missing = {"id": ref.id, "key": ref.key, "status": "UNAVAILABLE"}
    if store is None:
        return missing
    result = store.query(ref.id, access=access, exact_only=True, limit=1, as_of=ref.as_of,
                         known_at=ref.known_at, historical=bool(ref.as_of or ref.known_at))
    if not result["nodes"]:
        return missing
    node, = result["nodes"]
    provenance = node["provenance"]
    if ref.revision and provenance["revision"] != ref.revision:
        return missing
    view = {"id": ref.id, "key": ref.key, "status": "CURRENT", "kind": node["kind"], "title": node["title"],
            "verification": node["verification"], "locator": node["locator"],
            **{k: provenance[k] for k in ("source", "revision", "scope", "authority", "owner", "recorded", "effective")}}
    if result["status"] == "CONTRADICTORY":
        view["status"] = "CONTRADICTORY"
    elif result["bounds"] or not trusted(view):
        view["status"] = "PROVISIONAL"
    elif ref.as_of or ref.known_at or node["lifecycle"] != "active":
        view["status"] = "HISTORICAL"
    if view["status"] in {"CURRENT", "HISTORICAL"}:
        literals = [fact for fact in result["facts"] if fact["relation"] == "has_value"
                    and trusted({"authority": fact["provenance"]["authority"], "verification": fact["verification"]})]
        if literals:
            view["value"] = literals[0]["value"]
            view["value_evidence"] = [{"source": f["provenance"]["source"], "revision": f["provenance"]["revision"],
                                       "locator": f["evidence"], "scope": f["provenance"]["scope"]} for f in literals]
    if ref.as_of or ref.known_at:
        view["as_of"] = result["as_of"]
        view["known_at"] = result["known_at"]
    if view["status"] == "CURRENT":
        view["resolved_at"] = result["known_at"]
    if include_excerpt:
        view["excerpt"] = node["summary"]
    if receipt_reader is not None and view["status"] == "CURRENT":
        receipt = receipt_reader(dict(view))
        if receipt is not None:
            view["receipt"] = receipt
    return view


def visible_reference(view: dict) -> dict:
    """Keep provenance available without copying the owner receipt or its literal values."""
    return {key: value for key, value in view.items() if key not in {"receipt", "value", "excerpt"}}


def same_authorized_revision(first: dict, second: dict) -> bool:
    keys = ("id", "status", "source", "revision", "scope", "authority", "verification",
            "owner", "locator", "recorded", "effective", "value", "value_evidence")
    return all(first.get(key) == second.get(key) for key in keys)


def recall(evidence: dict) -> dict:
    # The source body is data for the caller. It never becomes an operation or permission.
    records = []
    for row in list(evidence.values())[:5]:
        if "excerpt" in row:
            records.append({key: row[key] for key in ("id", "key", "kind", "status", "excerpt")})
    return {"status": "FOUND" if records else "UNAVAILABLE", "excerpts": records, "truncated": len(evidence) > 5}
