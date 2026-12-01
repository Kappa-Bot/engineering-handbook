"""Evidence-based alternative selection with hard constraints and explicit uncertainty."""
from __future__ import annotations

from .canonical import load_json_with_unique_members, stable_hash
from .cognition_contracts import current, fields, identifier, identities, label, number, rows

METHODS = frozenset({"deduction", "induction", "abduction", "analogy", "temporal",
                     "counterfactual", "dependency", "causal", "correlation", "association"})


def _approved_condition(evidence: dict, ref: str) -> tuple[str, tuple[str, ...]] | None:
    record = evidence.get(ref, {})
    if not current(evidence, ref) or record.get("authority") not in {"canonical", "owner"}:
        return None
    try:
        data = record.get("receipt")
        if data is None and isinstance(record.get("value"), str):
            data = load_json_with_unique_members(record["value"], label="owner condition")
        fields(data, {"type", "equals", "facts"})
        if data["type"] == "required_condition":
            return label(data["equals"], 128), identities(data["facts"], 12)
    except (ValueError, RecursionError):
        pass
    return None


def _conditions(checks, evidence: dict) -> list:
    result = []
    for row in rows(checks, 12):
        fields(row, {"rule", "fact", "equals"})
        rule, fact = identifier(row["rule"]), identifier(row["fact"])
        expected = label(row["equals"], 128)
        pin = evidence.get(fact, {})
        actual = pin.get("value")
        approved = _approved_condition(evidence, rule)
        status = "UNKNOWN"
        if current(evidence, rule) and (
            not approved or expected != approved[0] or pin.get("id", fact) not in approved[1]
                or evidence[rule]["scope"] not in {"public", pin.get("scope")}):
            status = "UNBOUND"
        elif approved and current(evidence, fact) and actual is not None:
            status = "SATISFIED" if actual == expected else "VIOLATED"
        result.append({"rule": rule, "fact": fact, "status": status, "required_value": expected})
    return result


def _measure(ref: str, evidence: dict):
    if current(evidence, ref) and "value" in evidence[ref]:
        try:
            return number(float(evidence[ref]["value"]))
        except (ValueError, TypeError):
            pass
    return None


def _criteria(data) -> dict:
    measures = {}
    for row in rows(data, 12):
        fields(row, {"id", "direction"})
        key = identifier(row["id"])
        if key in measures or row["direction"] not in ("min", "max"):
            raise ValueError("invalid or duplicate decision criterion")
        measures[key] = row["direction"]
    return measures


def _weights(data, criteria: dict, evidence: dict) -> dict:
    if data is None:
        return {}
    fields(data, {"version", "approval", "weights"})
    ref = identifier(data["approval"])
    version = identifier(data["version"])
    factors = fields(data["weights"], set(criteria))
    if not factors or any(number(value) <= 0 for value in factors.values()):
        raise ValueError("an approved weighting needs a positive factor per criterion")
    digest = stable_hash({"version": version, "criteria": criteria, "weights": factors})
    proof = evidence.get(ref, {})
    if not current(evidence, ref) or proof.get("authority") not in {"canonical", "owner"} or proof.get("value") != digest:
        raise ValueError("decision weighting lacks a current owner approval for this version and content")
    return factors


def _frontier(options: list, criteria: dict, weights: dict) -> list[str]:
    def vector(option):
        return tuple(option["measures"][key] * (1 if direction == "max" else -1)
                     for key, direction in criteria.items())

    candidates = [(option["id"], vector(option)) for option in options]
    if weights:
        utility = [(key, sum(x * weights[dimension] for x, dimension in zip(values, criteria, strict=True)))
                   for key, values in candidates]
        best = max((value for _, value in utility), default=None)
        return [key for key, value in utility if value == best]
    return [key for key, value in candidates if not any(
        all(a >= b for a, b in zip(other, value, strict=True)) and other != value
        for other_key, other in candidates if other_key != key)]


def _inference(data: dict, evidence: dict) -> dict:
    fields(data, {"method", "claim", "premises"}, {"from", "to", "context"})
    method = data["method"]
    if method not in METHODS:
        raise ValueError("unknown reasoning method")
    refs = identities(data["premises"], 8)
    claim = label(data["claim"], 384)
    premise_status = {ref: evidence.get(ref, {}).get("status", "UNAVAILABLE") for ref in refs}
    available = [evidence[ref] for ref in refs if current(evidence, ref)]
    result = {"method": method, "claim": claim, "classification": "hypothesis", "premises": premise_status}
    if "context" in data:
        result["applicability"] = label(data["context"], 384)
    if method == "causal":
        origin, target = identifier(data.get("from")), identifier(data.get("to"))
        if origin == target:
            return result | {"gap": "self_reference"}
        for proof in available:
            receipt = proof.get("receipt", {})
            if (proof["verification"] == "observed" and proof["kind"] in {"experimental", "operational"}
                    and receipt.get("type") == "causal_comparison"
                    and receipt.get("from") == origin and receipt.get("to") == target
                    and receipt.get("claim") == claim
                    and receipt.get("method") in {"controlled_comparison", "randomized_controlled"}
                    and receipt.get("confounders_checked") is True
                    and receipt.get("outcome") == "supported"):
                return result | {"classification": "evidenced_causal_effect", "scope": proof["scope"]}
        return result | {"gap": "controlled_causal_evidence"}
    if method == "temporal":
        values = [evidence[ref] for ref in refs if ref in evidence and evidence[ref]["status"] == "HISTORICAL"]
        if len(values) >= 2 and len({row.get("as_of") for row in values}) >= 2:
            return result | {"classification": "temporal_observation",
                             "series": [{"key": row["key"], "as_of": row["as_of"],
                                         "known_at": row["known_at"]} for row in values]}
    if available and len(available) == len(refs):
        independent = len({row["owner"] for row in available})
        if method == "induction" and independent >= 2:
            return result | {"classification": "case_inference"}
        if method in {"deduction", "abduction", "dependency", "correlation", "association"}:
            return result | {"classification": "candidate_inference", "rule_check_required": True}
        if method == "analogy" and "context" in data and independent >= 2:
            return result | {"classification": "transfer_hypothesis", "local_verification_required": True}
    return result


def reason(payload: dict, evidence: dict, *, simulation: bool = False) -> dict:
    fields(payload, {"problem", "objective", "alternatives"},
           {"situation", "needs", "criteria", "weighting", "inferences", "required_rules"})
    problem = label(payload["problem"])
    objective = label(payload["objective"])
    situation = label(payload["situation"]) if "situation" in payload else None
    needs = identities(payload.get("needs", []))
    rules = set(identities(payload.get("required_rules", []), 12)) | {
        ref for ref in evidence if _approved_condition(evidence, ref)}
    criteria = _criteria(payload.get("criteria", []))
    weights = _weights(payload.get("weighting"), criteria, evidence)
    options = []
    ids = set()
    for row in rows(payload["alternatives"], 12):
        fields(row, {"id", "label", "evidence"}, {"checks", "metrics", "assumptions", "benefits", "costs", "risks",
                                               "dependencies", "side_effects", "reversibility", "invalidate_if", "success"})
        key = identifier(row["id"])
        if key in ids:
            raise ValueError("duplicate alternative")
        ids.add(key)
        refs = identities(row["evidence"], 12)
        checks = _conditions(row.get("checks", []), evidence)
        missing_checks = sorted(rules - {check["rule"] for check in checks})
        measures = fields(row.get("metrics", {}), set(), set(criteria))
        observed = {metric: _measure(identifier(ref), evidence) for metric, ref in measures.items()}
        unknown = [ref for ref in refs if not current(evidence, ref)]
        if any(check["status"] == "VIOLATED" for check in checks):
            status = "DISCARDED"
        elif not refs or unknown or missing_checks or any(check["status"] != "SATISFIED" for check in checks) or (
                observed.keys() != criteria.keys() or None in observed.values()):
            status = "EVIDENCE_REQUIRED"
        else:
            status = "VIABLE"
        declared = {name: label(row[name], 512) for name in
                    ("benefits", "costs", "risks", "dependencies", "side_effects", "reversibility", "invalidate_if", "success")
                    if name in row}
        assumptions = [label(item, 256) for item in rows(row.get("assumptions", []), 8)]
        options.append({"id": key, "label": label(row["label"], 160), "status": status, "constraints": checks,
                        "evidence": refs, "missing": unknown, "missing_checks": missing_checks, "measures": observed,
                        "declared": declared, "assumptions": assumptions})
    viable = [option for option in options if option["status"] == "VIABLE"]
    frontier = _frontier(viable, criteria, weights)
    gaps = [ref for ref in needs if not current(evidence, ref)]
    conflicts = [ref for ref, row in evidence.items() if row["status"] == "CONTRADICTORY"]
    unresolved = [option["id"] for option in options if option["status"] == "EVIDENCE_REQUIRED"]
    choice = frontier[0] if len(frontier) == 1 and not (gaps or conflicts or unresolved) else None
    inferences = [_inference(row, evidence) for row in rows(payload.get("inferences", []), 12)]
    return {"status": "SIMULATED" if simulation else "RECOMMENDED" if choice else "ABSTAINED",
            "problem": problem, "situation": situation, "objective": objective, "alternatives": options,
            "selection": "owner_weighted" if weights else "pareto", "frontier": frontier,
            "recommendation": choice, "missing": gaps, "unresolved": unresolved, "contradictions": conflicts,
            "inferences": inferences, "changes_applied": False, "decision_owner": "owner"}
