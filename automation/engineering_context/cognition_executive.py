"""Dependency and capacity planning over explicit owner evidence."""
from __future__ import annotations

from decimal import Decimal
import re

from .cognition_contracts import current, fields, identifier, identities, label, rows
from .cognition_reasoning import _conditions, _criteria, _frontier, _measure, _weights

WORK_STATES = frozenset({"PROPOSED", "APPROVED", "IN_PROGRESS", "BLOCKED", "VERIFIED", "REJECTED", "CANCELLED"})
QUANTITY = re.compile(r"[0-9]{1,12}(?:\.[0-9]{1,6})?\Z")


def _quantity(evidence: dict, ref: str) -> Decimal | None:
    value = evidence.get(ref, {}).get("value")
    if current(evidence, ref) and isinstance(value, str) and QUANTITY.fullmatch(value):
        return Decimal(value)
    return None


def _goal(data: dict, evidence: dict) -> dict:
    fields(data, {"id", "outcome", "measure", "owner"}, {"incompatible_with", "constraints", "milestones"})
    ref = identifier(data["owner"])
    return {"id": identifier(data["id"]), "outcome": label(data["outcome"], 384),
            "indicator": label(data["measure"], 256), "owner_ref": ref,
            "owner_status": "SUPPORTED" if current(evidence, ref) else "UNAVAILABLE",
            "constraints": list(identities(data.get("constraints", []), 12)),
            "incompatible_with": list(identities(data.get("incompatible_with", []), 12)),
            "milestones": [label(x, 256) for x in rows(data.get("milestones", []), 8)]}


def _initiative(data: dict, evidence: dict, goal: dict, capacity: dict, criteria: dict) -> tuple[dict, dict | None]:
    fields(data, {"id", "goal", "status_ref", "dependencies", "evidence", "resources"},
           {"metrics", "checks", "commitments", "risks", "due_ref"})
    task = identifier(data["id"])
    state_ref = identifier(data["status_ref"])
    state = evidence.get(state_ref, {}).get("value") if current(evidence, state_ref) else None
    phase = state if state in WORK_STATES else "UNVERIFIED"
    deps = list(identities(data["dependencies"], 16))
    refs = identities(data["evidence"], 12)
    resources = fields(data["resources"], set(), set(capacity))
    demand = {resource: _quantity(evidence, identifier(ref)) for resource, ref in resources.items()}
    metrics = fields(data.get("metrics", {}), set(), set(criteria))
    scores = {metric: _measure(identifier(ref), evidence) for metric, ref in metrics.items()}
    checks = _conditions(data.get("checks", []), evidence)
    gaps = [ref for ref in refs if not current(evidence, ref)]
    missing_checks = sorted(set(goal["constraints"]) - {check["rule"] for check in checks})
    commitment_refs = identities(data.get("commitments", []), 8)
    item = {"id": task, "goal": goal["id"], "observed_phase": phase, "status_ref": state_ref,
            "dependencies": deps, "commitments": [{"ref": ref, "status": evidence.get(ref, {}).get("status", "UNAVAILABLE")}
                                                   for ref in commitment_refs],
            "risks": [label(x, 256) for x in rows(data.get("risks", []), 8)], "measures": scores,
            "checks": checks, "missing_checks": missing_checks, "missing_refs": gaps, "disposition": "CANDIDATE"}
    if "due_ref" in data:
        ref = identifier(data["due_ref"])
        item["due"] = {"reference": ref, "status": evidence.get(ref, {}).get("status", "UNAVAILABLE")}
    if phase == "VERIFIED":
        item["disposition"] = "COMPLETE"
    elif phase in {"BLOCKED", "REJECTED", "CANCELLED", "IN_PROGRESS"}:
        item["disposition"] = "OWNER_STATE"
    elif any(check["status"] == "VIOLATED" for check in checks):
        item["disposition"] = "RESTRICTED"
    elif (phase == "UNVERIFIED" or goal["owner_status"] != "SUPPORTED" or not refs or gaps or missing_checks
          or any(check["status"] != "SATISFIED" for check in checks) or demand.keys() != capacity.keys()
          or None in demand.values() or None in capacity.values() or None in scores.values()
          or scores.keys() != criteria.keys()):
        item["disposition"] = "EVIDENCE_REQUIRED"
    return item, demand if item["disposition"] == "CANDIDATE" else None


def _contested(items: list[dict], goals: dict) -> set[str]:
    present = {row["goal"] for row in items if row["disposition"] in {"CANDIDATE", "COMPLETE"}
               or row["observed_phase"] in {"BLOCKED", "IN_PROGRESS"}}
    pairs = [(g, other) for g in present for other in goals[g]["incompatible_with"] if other in present]
    return {key for pair in pairs for key in pair}


def prioritize(payload: dict, evidence: dict) -> dict:
    fields(payload, {"goals", "initiatives", "capacity"}, {"criteria", "weighting"})
    goals = {}
    for data in rows(payload["goals"], 12):
        goal = _goal(data, evidence)
        if goal["id"] in goals:
            raise ValueError("duplicate objective")
        goals[goal["id"]] = goal
    for goal in goals.values():
        if goal["id"] in goal["incompatible_with"] or set(goal["incompatible_with"]) - goals.keys():
            raise ValueError("incompatible objective is unresolved")
    resources = payload["capacity"]
    if not isinstance(resources, dict) or len(resources) > 8:
        raise ValueError("invalid capacity inventory")
    capacity = {identifier(key): _quantity(evidence, identifier(ref)) for key, ref in resources.items()}
    criteria = _criteria(payload.get("criteria", []))
    weights = _weights(payload.get("weighting"), criteria, evidence)
    items = {}
    demands = {}
    for data in rows(payload["initiatives"], 24):
        goal_id = identifier(data.get("goal")) if isinstance(data, dict) else None
        if goal_id not in goals:
            raise ValueError("initiative requires a known objective")
        row, demand = _initiative(data, evidence, goals[goal_id], capacity, criteria)
        if row["id"] in items:
            raise ValueError("duplicate initiative")
        items[row["id"]] = row
        if demand is not None:
            demands[row["id"]] = demand
    contested = _contested(list(items.values()), goals)
    for row in items.values():
        unresolved = [ref for ref in row["dependencies"] if ref not in items and
                      not (current(evidence, ref) and evidence[ref].get("value") == "VERIFIED")]
        if row["disposition"] == "CANDIDATE":
            if unresolved:
                row.update(disposition="DEPENDENCY_UNAVAILABLE", unresolved=unresolved)
            elif row["goal"] in contested:
                row["disposition"] = "OBJECTIVE_CONFLICT"
    done = {key for key, row in items.items() if row["disposition"] == "COMPLETE"}
    pending = {key for key, row in items.items() if row["disposition"] == "CANDIDATE"}
    stages = []
    remaining = dict(capacity)
    while pending:
        ready = [items[key] for key in sorted(pending) if all(
            dep in done or dep not in items for dep in items[key]["dependencies"])]
        if not ready:
            break
        frontier = set(_frontier(ready, criteria, weights))
        chosen = [row for row in ready if row["id"] in frontier]
        usage = {resource: sum((demands[row["id"]][resource] for row in chosen), Decimal(0))
                 for resource in capacity}
        if any(value > remaining[resource] for resource, value in usage.items()):
            for row in chosen:
                row["disposition"] = "CAPACITY_CONFLICT"
                pending.remove(row["id"])
            continue
        wave = [row["id"] for row in chosen]
        for resource, spent in usage.items():
            remaining[resource] -= spent
        for key in wave:
            items[key]["disposition"] = "PROPOSED_SEQUENCE"
        pending.difference_update(wave)
        done.update(wave)
        stages.append(wave)
    for key in pending:
        frontier = [dep for dep in items[key]["dependencies"] if dep in pending]
        seen = set()
        while frontier and key not in seen:
            dep = frontier.pop()
            if dep not in seen:
                seen.add(dep)
                frontier.extend(node for node in items[dep]["dependencies"] if node in pending)
        items[key]["disposition"] = "DEPENDENCY_CYCLE" if key in seen else "DEPENDENCY_BLOCKED"
    return {"status": "PROPOSED" if stages else "HELD", "approval": "OWNER_REQUIRED",
            "objectives": list(goals.values()), "initiatives": list(items.values()), "waves": stages,
            "objective_conflicts": sorted(contested),
            "unused_capacity": {key: str(value) if value is not None else None for key, value in remaining.items()},
            "binding": "owner_references", "effects_applied": False}
