"""Read-only, request-bound federation through the existing Core MCP tool."""
from __future__ import annotations

from collections.abc import Callable, Collection, Mapping
from uuid import RFC_4122, UUID

from .memory_contract import now, when

CORE_READ_TOOL = "platform.sales_assistant_read"
SCOPE_FIELDS = {"workspace": None, "tenant": "tenantId", "conversation": "conversationId",
                "project": "projectId", "prospect": "leadId"}
VERSIONED_EVIDENCE = frozenset({
    "lead", "tenant", "conversation", "contact", "followup", "assignment", "artifact",
    "decision", "document", "template", "clause", "offer", "ratebook", "memory", "project",
})
OBSERVED_EVIDENCE = frozenset({
    "gmail_thread", "gmail_message", "sheet_row", "approved_reference", "operator_observation", "receipt",
})
RESULT_SCHEMA = "melodiq-memory/core-reference/v1"


def core_uuid(value: str) -> str:
    if not isinstance(value, str):
        raise ValueError("invalid Core reference identifier")
    parsed = UUID(value)
    if (str(parsed) != value.lower() or (parsed.int not in {0, 2**128 - 1} and
            (parsed.variant != RFC_4122 or not 1 <= parsed.version <= 8))):
        raise ValueError("invalid Core reference identifier")
    return value


def request(scope: Mapping[str, str], advertised: Collection[str]) -> dict | None:
    if CORE_READ_TOOL not in advertised:
        return None
    kind = scope.get("kind")
    if kind not in SCOPE_FIELDS:
        raise ValueError("select an explicit Core Assistant scope")
    field = SCOPE_FIELDS[kind]
    expected = {"kind", field} if field else {"kind"}
    if set(scope) != expected:
        raise ValueError("Core Assistant scope does not match the selected kind")
    exact = {"kind": kind, field: core_uuid(scope[field])} if field else {"kind": kind}
    return {"tool": CORE_READ_TOOL, "arguments": {"query": {"name": "explain_context", "scope": exact}}}


def _version(number: int) -> int:
    if type(number) is not int or not 1 <= number <= 2**53 - 1:
        raise ValueError("invalid Core reference version")
    return number


def _evidence(row: dict) -> dict:
    kind = row["kind"]
    expected = {"kind", "id", "observedAt"}
    if kind in VERSIONED_EVIDENCE or "version" in row:
        expected.add("version")
    if kind not in VERSIONED_EVIDENCE | OBSERVED_EVIDENCE or set(row) != expected:
        raise ValueError("unsupported Core reference kind")
    result = {"kind": kind, "id": core_uuid(row["id"]), "observedAt": when(row["observedAt"])}
    if "version" in row:
        result["version"] = _version(row["version"])
    return result


def read_references(scope: Mapping[str, str], *, advertised: Collection[str],
                    invoke: Callable[[str, dict], dict], authorized: Callable[[dict], bool], clock=now) -> dict:
    """Consume references in this request through a caller-owned authenticated transport.

    The caller supplies the live scope check and its MCP tool inventory. This
    adapter neither constructs identity nor caches, indexes or repackages Core data.
    """
    unavailable = {"schema": RESULT_SCHEMA, "status": "UNAVAILABLE", "source": "core"}
    prepared = request(scope, advertised)
    if prepared is None:
        return unavailable
    selected = prepared["arguments"]["query"]["scope"]
    try:
        if authorized(dict(selected)) is not True:
            return unavailable
        result = invoke(prepared["tool"], {"query": {"name": "explain_context", "scope": dict(selected)}})
        if result["state"] != "available" or result["source_kind"] != "CANONICAL_PLATFORM":
            return unavailable
        body = result["data"]
        if body["kind"] != "context_explanation" or body["scope"] != selected:
            return unavailable
        sources = body["sourceRefs"]
        rules = body["ruleRefs"]
        conflicts = body["conflicts"]
        if (not isinstance(sources, list) or not isinstance(rules, list) or not isinstance(conflicts, list)
                or len(sources) > 12 or len(rules) > 12 or len(conflicts) > 8
                or any(not isinstance(item, str) or not item.strip() or len(item) > 500 or "\x00" in item
                       for item in conflicts)):
            return unavailable
        observed = when(result["observedAt"])
        checked = when(clock())
        if observed > checked:
            return unavailable
        sources = [_evidence(row) for row in sources]
        if any(set(row) != {"id", "version"} for row in rules):
            return unavailable
        rules = [{"id": core_uuid(row["id"]), "version": _version(row["version"])} for row in rules]
        if any(source["observedAt"] > checked for source in sources):
            return unavailable
        correlation = {"correlation_id": core_uuid(result["correlationId"])} if "correlationId" in result else {}
        if authorized(dict(selected)) is not True:
            return unavailable
    except (OSError, KeyError, TypeError, ValueError, AttributeError):
        return unavailable
    return {"schema": RESULT_SCHEMA, "status": "PARTIAL", "source": "core",
            "scope": selected, "observedAt": observed, "sourceRefs": sources, "ruleRefs": rules,
            "moreInCore": bool(conflicts), "persistence": "request_only",
            "reviewOwner": "core"} | correlation
