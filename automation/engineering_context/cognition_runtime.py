"""Request-bound execution against Core's existing staged internal draft action."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import asdict, dataclass
import re
from typing import Protocol

from .canonical import canonical_json, stable_hash
from .memory_contract import now, when
from .memory_federation import CORE_READ_TOOL, SCOPE_FIELDS, core_uuid

CORE_ACTION_TOOL = "platform.sales_assistant_action"
CORE_OPERATION = "save_internal_draft"
CORE_PLAN_OPERATION = "stage_document_draft"
IDEMPOTENCY_KEY = re.compile(r"[A-Za-z0-9._~-]{1,128}\Z")
DIGEST = re.compile(r"[a-f0-9]{64}\Z")


def _uuid(value) -> str:
    return core_uuid(value).lower()


def _version(value) -> int:
    if type(value) is not int or not 1 <= value <= 2**53 - 1:
        raise ValueError("invalid Core version")
    return value


@dataclass(frozen=True)
class StagedDraft:
    actor: str
    tenant: str
    scope_kind: str
    scope_id: str | None
    environment: str
    plan_id: str
    plan_version: int
    preview_digest: str
    apply_key: str

    def fingerprint(self) -> str:
        for value in (self.actor, self.tenant, self.plan_id):
            if _uuid(value) != value:
                raise ValueError("use the canonical lowercase Core action identifier")
        if self.scope_kind not in SCOPE_FIELDS or (self.scope_id is None) != (self.scope_kind == "workspace"):
            raise ValueError("invalid selected Core scope")
        if self.scope_id is not None:
            if _uuid(self.scope_id) != self.scope_id:
                raise ValueError("use the canonical lowercase Core action scope")
        if self.scope_kind == "tenant" and self.scope_id != self.tenant:
            raise ValueError("Core tenant and selected scope differ")
        if (self.environment not in {"development", "test", "staging", "production"} or
                not DIGEST.fullmatch(self.preview_digest) or not IDEMPOTENCY_KEY.fullmatch(self.apply_key)):
            raise ValueError("unrecognized Core action binding")
        if _version(self.plan_version) == 2**53 - 1:
            raise ValueError("the Core action plan version cannot advance")
        return stable_hash({"operation": CORE_OPERATION, **asdict(self)})


@dataclass(frozen=True)
class Admission:
    """Current authorization supplied by the owning, authenticated session."""
    binding: str
    level: str
    starts_at: str
    expires_at: str
    valid_sources: bool
    permitted: bool
    paused: bool
    revoked: bool
    maximum_effects: int
    incremental_cost_minor: int
    delegation: str | None = None

    def allows(self, binding: str, checked: str) -> bool:
        return (
            self.binding == binding and self.permitted is True and self.valid_sources is True
            and self.paused is False and self.revoked is False
            and when(self.starts_at) <= checked < when(self.expires_at)
            and type(self.maximum_effects) is int and self.maximum_effects == 1
            and type(self.incremental_cost_minor) is int and self.incremental_cost_minor == 0
            and ((self.level == "A3" and self.delegation is None) or
                 (self.level == "A4" and self.delegation is not None and bool(_uuid(self.delegation))))
        )


class OwnerSession(Protocol):
    """The host binds a single authenticated client, actor, scope and environment."""

    def tools(self) -> frozenset[str]: ...

    def admit(self, intent: StagedDraft) -> Admission | None: ...

    def invoke(self, name: str, arguments: dict) -> dict: ...


def _admitted(owner: OwnerSession, intent: StagedDraft, binding: str, clock) -> Admission | None:
    authorization = owner.admit(intent)
    if type(authorization) is Admission and authorization.allows(binding, when(clock())):
        return authorization
    return None


def _body(result: dict, clock) -> tuple[dict, str]:
    if (result["state"] != "available" or result["source_kind"] != "CANONICAL_PLATFORM"
            or when(result["observedAt"]) > when(clock())
            or len(canonical_json(result).encode("utf-8")) > 16384):
        raise ValueError("Core result is unavailable")
    return result["data"], _uuid(result["correlationId"])


def _plan(owner: OwnerSession, intent: StagedDraft, clock) -> tuple[dict, str]:
    query = {"query": {"name": "get_action", "plan": {"id": intent.plan_id}}}
    body, correlation = _body(owner.invoke(CORE_READ_TOOL, query), clock)
    if (body["kind"] != "prepared_action" or body["operation"] != CORE_PLAN_OPERATION
            or _uuid(body["plan"]["id"]) != intent.plan_id or body["previewDigest"] != intent.preview_digest
            or body["risk"] != "internal" or body["target"]["kind"] != "document"):
        raise ValueError("Core action plan identity differs")
    _version(body["plan"]["version"])
    return body, correlation


def _receipt(result: dict, clock) -> dict:
    body, correlation = _body(result, clock)
    receipt = body["receipt"]
    if (body["kind"] != "receipt" or receipt["operation"] != CORE_OPERATION
            or receipt.get("state") != "SAVED"
            or when(receipt["committedAt"]) > when(result["observedAt"])):
        raise ValueError("Core did not return a committed internal draft receipt")
    resource = receipt["resource"]
    return {"id": _uuid(receipt["receiptId"]), "correlation_id": correlation,
            "resource": {"id": _uuid(resource["id"]), "version": _version(resource["version"])},
            "committed_at": when(receipt["committedAt"])}


def execute_staged_draft(intent: StagedDraft, owner: OwnerSession, *, resume: bool = False,
                         find_receipt: Callable[[str], dict | None] | None = None, clock=now) -> dict:
    """Read, authorize, apply once and reconcile via the owner's scoped Core session.

    The resumable state belongs to Core and the requesting host. After an
    ambiguous dispatch, use a read-only resume with the same intent and key.
    An authenticated host may look up the original provider envelope by
    binding. A committed plan without that envelope still verifies the effect.
    """
    binding = intent.fingerprint()
    result = {"schema": "melodiq-cognition/core-runtime/v1", "binding": binding,
              "state": "UNAVAILABLE", "operation": CORE_OPERATION, "dispatch": "none"}
    receipt = None
    try:
        if CORE_READ_TOOL not in owner.tools():
            return result
        initial = _admitted(owner, intent, binding, clock)
        if initial is None:
            return result
        plan, correlation = _plan(owner, intent, clock)
        if plan["state"] != "COMMITTED" and not resume:
            if (CORE_ACTION_TOOL not in owner.tools() or plan["state"] != "STAGED"
                    or plan["plan"]["version"] != intent.plan_version
                    or plan["requiredConfirmation"] != "explicit_internal_action"
                    or when(plan["expiresAt"]) <= when(clock())):
                return result | {"state": "HELD", "read_correlation_id": correlation}
            command = {"action": {"kind": CORE_OPERATION, "mode": "from_stage", "planId": intent.plan_id,
                                  "expectedPlanVersion": intent.plan_version}, "idempotencyKey": intent.apply_key}
            confirmation = _admitted(owner, intent, binding, clock)
            if confirmation != initial or when(plan["expiresAt"]) <= when(clock()):
                return result
            result["dispatch"] = "attempted"
            try:
                receipt = _receipt(owner.invoke(CORE_ACTION_TOOL, command), clock)
            except (OSError, KeyError, TypeError, ValueError):
                pass
            if _admitted(owner, intent, binding, clock) is None:
                return result | {"state": "RECONCILE_REQUIRED"}
            plan, correlation = _plan(owner, intent, clock)
        if _admitted(owner, intent, binding, clock) is None:
            return result | {"state": "RECONCILE_REQUIRED"} if result["dispatch"] == "attempted" else result
        if plan["state"] == "COMMITTED" and plan["plan"]["version"] == intent.plan_version + 1:
            resource = {"id": _uuid(plan["target"]["id"]), "version": _version(plan["expectedVersion"])}
            receipt_status = "OBSERVED" if receipt else "UNAVAILABLE"
            if receipt is None and find_receipt is not None:
                try:
                    cached = find_receipt(binding)
                    if cached is not None:
                        matched = _receipt(cached, clock)
                        if matched["resource"] == resource:
                            receipt, receipt_status = matched, "RECONCILED"
                        else:
                            receipt_status = "MISMATCH"
                except (OSError, KeyError, TypeError, ValueError):
                    receipt_status = "UNVERIFIED"
                if _admitted(owner, intent, binding, clock) is None:
                    return result | {"state": "RECONCILE_REQUIRED"} if result["dispatch"] == "attempted" else result
            if receipt and receipt["resource"] != resource:
                return result | {"state": "RECONCILE_REQUIRED"}
            return result | {"state": "VERIFIED", "read_correlation_id": correlation, "resource": resource,
                             "receipt": receipt, "receipt_status": receipt_status}
        if resume or result["dispatch"] == "attempted":
            return result | {"state": "RECONCILE_REQUIRED", "read_correlation_id": correlation}
    except (OSError, KeyError, TypeError, ValueError):
        if result["dispatch"] == "attempted":
            return result | {"state": "RECONCILE_REQUIRED"}
    return result
