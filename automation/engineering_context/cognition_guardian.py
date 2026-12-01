"""Evaluate scoped, owner-supplied receipts. No check is executed by this module.

The request selects observations and rules by ID. Only a separate, authorized
resolver may attach a structured `receipt` to an evidence record. A document
citation or a measurement supplied by the requester cannot certify an outcome.
"""
from __future__ import annotations

from .canonical import stable_hash
from .cognition_contracts import fields, identifier, label, number, rows
from .memory_contract import when


CHANNELS = {
    "performance": "pat-performance-budgeting",
    "security": "std-security-identity-baseline",
    "integrity": "std-architecture-data-integrity-baseline",
    "privacy": "std-privacy-data-handling-baseline",
    "reliability": "std-production-operability-baseline",
    "quality": "std-testing-release-quality-baseline",
    "accessibility": "std-ui-ux-quality-baseline",
    "ux": "std-ui-ux-quality-baseline",
    "pwa": "std-web-pwa-baseline",
    "legal": "std-public-website-legal-trust-baseline",
}
CONTEXT = ("environment", "method", "coverage")
OWNERS = {"owner", "canonical"}
OBSERVERS = OWNERS | {"evidence"}
PROOF_FIELDS = ("id", "owner", "source", "revision", "locator")


def _receipt(evidence, ref, scope, authorities):
    source = evidence.get(ref, {})
    if (source.get("scope") != scope or source.get("status") != "CURRENT"
            or source.get("authority") not in authorities or source.get("verification") != "observed"
            or not all(isinstance(source.get(k), str) and source[k] for k in PROOF_FIELDS)):
        return {}
    data = source.get("receipt")
    return data if isinstance(data, dict) else {}


def _matches(receipt, expected):
    return all(receipt.get(key) == value for key, value in expected.items())


def _count(value):
    if type(value) is not int or not 1 <= value <= 10**9:
        raise ValueError("invalid number of measured samples")
    return value


def _measurement(observed, threshold):
    """Return whether a typed, sufficiently covered threshold was crossed."""
    for key in ("metric", "unit"):
        label(observed.get(key), 120)
    if not _matches(threshold, {key: observed[key] for key in (*CONTEXT, "metric", "unit")}):
        return {"status": "UNVERIFIED", "reason": "measurement_contract_differs"}
    samples = _count(observed.get("samples"))
    minimum = _count(threshold.get("min_samples"))
    if samples < minimum:
        return {"status": "UNVERIFIED", "reason": "insufficient_samples", "samples": samples,
                "min_samples": minimum}
    value, limit = number(observed.get("value")), number(threshold.get("limit"))
    operator = threshold.get("operator")
    if operator not in ("min", "max"):
        raise ValueError("unknown threshold operator")
    crossed = value > limit if operator == "max" else value < limit
    return {"status": "FINDING" if crossed else "WITHIN_BOUND", "value": value, "limit": limit,
            "operator": operator, "metric": observed["metric"], "unit": observed["unit"], "samples": samples,
            "min_samples": minimum}


def _evaluate(check, evidence, scope, revision, as_of):
    fields(check, {"channel", "subject", "observation_ref"}, {"rule_ref", "exception_ref", "prior_ref"})
    channel, subject, ref = (identifier(check[k]) for k in ("channel", "subject", "observation_ref"))
    if channel not in CHANNELS:
        raise ValueError("unsupported Guardian channel")
    for key in ("rule_ref", "exception_ref", "prior_ref"):
        if key in check:
            identifier(check[key])
    out = {"channel": channel, "standard": CHANNELS[channel], "subject": subject, "status": "UNVERIFIED"}
    common = {"channel": channel, "subject": subject, "revision": revision}
    obs = _receipt(evidence, ref, scope, OBSERVERS)
    expected_type = "measurement" if channel == "performance" else "control"
    if not _matches(obs, common | {"type": expected_type}):
        return out | {"reason": "current_bound_observation_required"}
    try:
        context = {key: label(obs.get(key), 160) for key in CONTEXT}
    except ValueError:
        return out | {"reason": "missing_measurement_context"}
    out.update(context, observation_ref=ref)
    if channel == "performance":
        rule = _receipt(evidence, check.get("rule_ref"), scope, OWNERS)
        if not _matches(rule, common | {"type": "threshold"}):
            return out | {"reason": "current_owner_threshold_required"}
        try:
            result = _measurement(obs, rule)
        except ValueError:
            return out | {"reason": "invalid_measurement_or_threshold"}
        out.update(result, rule_ref=check["rule_ref"])
    else:
        if "rule_ref" in check:
            raise ValueError("rule_ref is only supported for performance thresholds")
        outcome = obs.get("outcome")
        if outcome not in ("PASS", "FAIL"):
            return out | {"reason": "control_outcome_unverified"}
        out["status"] = "CONTROL_PASSED" if outcome == "PASS" else "FINDING"
    if out["status"] == "FINDING":
        proofs = {field: {k: evidence[out[field]][k] for k in PROOF_FIELDS}
                  for field in ("observation_ref", "rule_ref") if field in out}
        finding = {k: v for k, v in out.items() if k not in proofs}
        out["fingerprint"] = stable_hash({"scope": scope, "revision": revision, "finding": finding, "proofs": proofs})
        if "prior_ref" in check:
            prior = _receipt(evidence, check["prior_ref"], scope, OBSERVERS)
            binding = common | context | {"type": "prior_finding", "fingerprint": out["fingerprint"]}
            if _matches(prior, binding):
                out["prior_ref"] = check["prior_ref"]
    if out["status"] == "FINDING" and "exception_ref" in check:
        exception = _receipt(evidence, check["exception_ref"], scope, OWNERS)
        binding = common | context | {"type": "exception", "fingerprint": out["fingerprint"]}
        if _matches(exception, binding):
            try:
                start = when(label(exception.get("valid_from"), 64))
                end = when(label(exception.get("valid_until"), 64))
                resolved = when(label(evidence[check["exception_ref"]].get("resolved_at"), 64))
            except (ValueError, OverflowError):
                pass
            else:
                if start <= as_of < end and start <= resolved < end:
                    return out | {"status": "EXCEPTED_FINDING", "exception_ref": check["exception_ref"],
                                  "valid_until": end, "resolved_at": resolved}
        out["exception"] = "NOT_APPLICABLE"
    return out


def assess(payload: dict, evidence: dict) -> dict:
    """Return evidence-limited findings for the selected scope and revision."""
    fields(payload, {"scope", "revision", "as_of", "checks"})
    scope, revision = identifier(payload["scope"]), identifier(payload["revision"])
    as_of = when(label(payload["as_of"], 64))
    checks = rows(payload["checks"], 16)
    results = {}
    for check in checks:
        row = _evaluate(check, evidence, scope, revision, as_of)
        # Two aliases of the same proof count once. Missing refs retain separate gaps.
        identity = dict(check)
        outcome = dict(row)
        # Historical association annotates the finding even if another alias arrived first.
        identity.pop("prior_ref", None)
        outcome.pop("prior_ref", None)
        for field in ("observation_ref", "rule_ref", "exception_ref"):
            if field in row:
                proof = evidence[row[field]]
                identity[field] = [proof[k] for k in PROOF_FIELDS]
                outcome.pop(field)
        key = stable_hash([identity, outcome])
        first = results.setdefault(key, row)
        if "prior_ref" in row:
            first.setdefault("prior_ref", row["prior_ref"])
    statuses = {row["status"] for row in results.values()}
    if "FINDING" in statuses:
        status = "FINDINGS"
    elif not statuses or "UNVERIFIED" in statuses:
        status = "INSUFFICIENT_EVIDENCE"
    elif "EXCEPTED_FINDING" in statuses:
        status = "SCOPED_EXCEPTIONS"
    else:
        status = "SCOPED_CLEAR"
    return {"status": status, "scope": scope, "revision": revision, "as_of": as_of,
            "checks": list(results.values()), "duplicates": len(checks) - len(results),
            "unverified": sum(r["status"] == "UNVERIFIED" for r in results.values()),
            "coverage": "requested_checks_only"}
