"""Pure proposal and review of contextual learning. The governance owner decides promotion."""
from __future__ import annotations

from .canonical import stable_hash
from .cognition_contracts import fields, identifier, identities, label, number
from .memory_contract import when


GOVERNANCE = "gov-knowledge-promotion"
SCHEMA = "melodiq-cognition/learning-candidate/v1"
KINDS = {"lesson", "negative", "routing"}
PIN_FIELDS = ("source", "revision", "locator", "owner", "scope", "authority", "verification", "kind")
CANDIDATE_FIELDS = {"id", "kind", "subject", "statement", "context", "transfer_when", "sources", "expires_at"}


def _pin(evidence, ref, scope):
    row = evidence.get(ref, {})
    if (row.get("status") != "CURRENT" or row.get("scope") not in {scope, "public"}
            or row.get("authority") not in {"canonical", "owner", "evidence", "derived"}
            or row.get("verification") not in {"observed", "owner_asserted"}
            or not all(isinstance(row.get(k), str) and row[k] for k in PIN_FIELDS)):
        return None
    return {"id": ref, **{k: row[k] for k in PIN_FIELDS}}


def _definition(candidate):
    fields(candidate, CANDIDATE_FIELDS, {"exclude_when"})
    if identifier(candidate["kind"]) not in KINDS:
        raise ValueError("unsupported learning kind")
    sources = sorted(identities(candidate["sources"], 8))
    required = sorted(identities(candidate["transfer_when"], 12))
    excluded = sorted(identities(candidate.get("exclude_when", []), 12))
    if not sources or not required or set(required).intersection(excluded):
        raise ValueError("learning needs sources and consistent transfer conditions")
    return {"id": identifier(candidate["id"]), "kind": candidate["kind"], "subject": identifier(candidate["subject"]),
            "statement": label(candidate["statement"], 768), "context": identifier(candidate["context"]),
            "sources": sources, "transfer_when": required, "exclude_when": excluded,
            "expires_at": when(label(candidate["expires_at"], 64))}


def _observations(definition, evidence, scope):
    kind, observations = definition["kind"], []
    for ref in definition["sources"]:
        row = evidence[ref]
        receipt = row.get("receipt", {})
        if (row["scope"] != scope or row["verification"] != "observed" or not isinstance(receipt, dict)
                or receipt.get("subject") != definition["subject"] or receipt.get("context") != definition["context"]):
            continue
        if kind == "negative" and row["kind"] == "inhibitory" and receipt.get("type") == "discard":
            observations.append({"source_ref": ref, "disposition": "DISCARDED_IN_CONTEXT",
                                 "reason": label(receipt.get("reason"), 512)})
        if kind == "routing" and receipt.get("type") == "routing_trial":
            base, trial = number(receipt.get("baseline")), number(receipt.get("candidate"))
            direction, samples = receipt.get("better"), receipt.get("samples")
            if direction not in ("lower", "higher") or type(samples) is not int or not 1 <= samples <= 10**9:
                raise ValueError("invalid bounded routing comparison")
            improved = trial < base if direction == "lower" else trial > base
            observations.append({"source_ref": ref, "disposition": "SCOPED_GAIN" if improved else "NO_GAIN",
                                 "baseline": base, "candidate": trial, "better": direction, "samples": samples,
                                 "metric": identifier(receipt.get("metric")), "unit": label(receipt.get("unit"), 64),
                                 "method": label(receipt.get("method"), 160), "routing_owner": "std-agent-runtime-routing"})
    return observations


def _make(definition, scope, created_at, evidence):
    pins = [_pin(evidence, ref, scope) for ref in definition["sources"]]
    if any(pin is None for pin in pins):
        return None
    return {"schema": SCHEMA, "scope": scope, "created_at": created_at, "definition": definition,
            "source_pins": pins, "observations": _observations(definition, evidence, scope)}


def _decision(status, reason, **extra):
    return {"status": status, "reason": reason, "governance": GOVERNANCE, "policy_effect": "none", **extra}


def _read_time(row):
    try:
        return when(label(row.get("resolved_at"), 64))
    except (ValueError, OverflowError):
        return None


def _review(payload, evidence, scope, as_of):
    draft = fields(payload["candidate"], {"schema", "scope", "created_at", "definition", "source_pins",
                                          "observations", "digest"})
    fingerprint = identifier(draft["digest"])
    unsigned = {k: v for k, v in draft.items() if k != "digest"}
    if draft["schema"] != SCHEMA or draft["scope"] != scope or stable_hash(unsigned) != fingerprint:
        raise ValueError("learning candidate scope, version or digest differs")
    definition = _definition(draft["definition"])
    created = when(label(draft["created_at"], 64))
    if as_of < created or as_of >= definition["expires_at"]:
        return _decision("INACTIVE", "outside_candidate_validity")
    current = _make(definition, scope, created, evidence)
    if current is None or current != unsigned:
        return _decision("WITHHELD", "source_unavailable_changed_or_withdrawn")
    for ref in definition["sources"]:
        resolved = _read_time(evidence[ref])
        if resolved is None:
            return _decision("WITHHELD", "current_resolution_time_required")
        if not created <= resolved < definition["expires_at"]:
            return _decision("INACTIVE", "outside_candidate_validity")
    context = identifier(payload["context"])
    conditions = set(identities(payload["conditions"], 16))
    if not set(definition["transfer_when"]) <= conditions or set(definition["exclude_when"]) & conditions:
        return _decision("WITHHELD", "transfer_conditions_unsatisfied")
    if definition["kind"] == "routing" and (not current["observations"] or
            any(o["disposition"] != "SCOPED_GAIN" for o in current["observations"])):
        return _decision("WITHHELD", "routing_gain_unverified")
    if definition["kind"] == "negative" and not current["observations"]:
        return _decision("WITHHELD", "discard_cause_unverified")
    basis = current["source_pins"]
    confirmed = []
    for ref in identities(payload["review_refs"], 8):
        item = evidence.get(ref, {})
        if item.get("status") == "CONTRADICTORY" and item.get("scope") in {scope, "public"}:
            return _decision("WITHHELD", "contradictory_review")
        pin = _pin(evidence, ref, scope)
        if (not pin or pin["scope"] != scope or pin["authority"] not in {"owner", "evidence", "canonical"}
                or pin["verification"] != "observed"):
            continue
        receipt = item.get("receipt", {})
        if not isinstance(receipt, dict) or receipt.get("digest") != fingerprint:
            continue
        resolved = _read_time(item)
        if resolved is None:
            return _decision("WITHHELD", "current_resolution_time_required")
        if not created <= resolved < definition["expires_at"]:
            return _decision("INACTIVE", "outside_candidate_validity")
        if (receipt.get("type") == "withdrawal" and pin["authority"] in {"owner", "canonical"}
                and pin["owner"] in {original["owner"] for original in basis}):
            return _decision("INACTIVE", "owner_withdrew_candidate")
        if receipt.get("type") != "corroboration" or receipt.get("context") != context:
            continue
        if receipt.get("outcome") == "contradicted":
            return _decision("WITHHELD", "contradictory_review")
        if receipt.get("outcome") != "confirmed":
            continue
        if all(pin["owner"] != other["owner"] and pin["source"] != other["source"]
               and pin["locator"] != other["locator"] for other in basis):
            confirmed.append(ref)
    if not confirmed:
        return _decision("WITHHELD", "independent_current_corroboration_required")
    return _decision("OWNER_REVIEW_REQUIRED", "evidence_prepared_for_governance", digest=fingerprint,
                     review_refs=sorted(confirmed), context=context)


def learn(payload: dict, evidence: dict) -> dict:
    """Propose a digest-bound candidate or review it against newly resolved evidence."""
    if not isinstance(payload, dict) or payload.get("operation") not in ("propose", "review"):
        raise ValueError("unsupported learning operation")
    reviewing = payload["operation"] == "review"
    required = {"operation", "scope", "as_of", "candidate"}
    fields(payload, required | ({"context", "conditions", "review_refs"} if reviewing else set()))
    scope, as_of = identifier(payload["scope"]), when(label(payload["as_of"], 64))
    if reviewing:
        return _review(payload, evidence, scope, as_of)
    definition = _definition(payload["candidate"])
    if definition["expires_at"] <= as_of:
        return _decision("INACTIVE", "outside_candidate_validity")
    draft = _make(definition, scope, as_of, evidence)
    if draft is None:
        return _decision("WITHHELD", "current_source_required")
    return _decision("PROPOSED", "context_limited_proposal", candidate=draft | {"digest": stable_hash(draft)})
