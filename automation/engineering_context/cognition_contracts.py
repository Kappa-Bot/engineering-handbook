"""The exchange boundary for local Cognition operations."""
from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
from time import monotonic

from .canonical import canonical_json, load_json_with_unique_members
from .memory_contract import IDENTIFIER, when

REQUEST_SCHEMA = "melodiq-cognition/request/v1"
RESULT_SCHEMA = "melodiq-cognition/result/v1"
OPERATIONS = {
    "recall": ("A0", "Knowledge / Memory", "Retrieve identified, scoped and versioned sources"),
    "impact": ("A0", "Memory", "Explain bounded dependency paths and impact"),
    "reason": ("A1", "Reasoning", "Compare evidence, constraints and alternatives"),
    "simulate": ("A1", "Reasoning", "Compare scenarios while retaining their assumptions"),
    "prioritize": ("A1", "Executive", "Sequence initiatives using verified dependencies and capacity"),
    "assess": ("A1", "Guardian", "Evaluate selected risk and quality receipts"),
    "learn": ("A2", "Learning", "Propose or review a governed candidate"),
    "prepare": ("A2", "Runtime", "Prepare a proposal for a separately authorized owner session"),
}
OPS = frozenset(OPERATIONS)
INPUT_BYTES = 32768
MAX_REFS = 24


def describe(operation: str) -> dict:
    selected = OPERATIONS if operation == "all" else {operation: OPERATIONS[operation]}
    return {
        "schema": "melodiq-cognition/public-contract/v1",
        "request_schema": REQUEST_SCHEMA,
        "result_schema": RESULT_SCHEMA,
        "source": "references/melodiq-cognition.md",
        "operations": {key: {"level": level, "owner": owner, "purpose": intent}
                       for key, (level, owner, intent) in selected.items()},
        "limits": {"input_bytes": INPUT_BYTES, "source_references": MAX_REFS,
                   "max_budget_ms": 5000, "max_result_bytes": 32768},
        "effects": "none",
    }


def fields(data, required: set[str], optional: set[str] = frozenset()) -> dict:
    if not isinstance(data, dict) or not required <= data.keys() or data.keys() - (required | optional):
        raise ValueError("unexpected Cognition fields")
    return data


def identifier(value) -> str:
    if not isinstance(value, str) or not IDENTIFIER.fullmatch(value):
        raise ValueError("invalid Cognition identifier")
    return value


def label(value, maximum: int = 1024) -> str:
    if not isinstance(value, str) or not value.strip() or "\x00" in value or len(value.encode("utf-8")) > maximum:
        raise ValueError("invalid Cognition text")
    return value


def rows(value, maximum: int) -> list:
    if not isinstance(value, list) or len(value) > maximum:
        raise ValueError("Cognition array exceeds its limit or has the wrong type")
    return value


def identities(value, maximum: int = MAX_REFS) -> tuple[str, ...]:
    result = tuple(identifier(item) for item in rows(value, maximum))
    if len(set(result)) != len(result):
        raise ValueError("duplicate Cognition identity")
    return result


def number(value):
    if type(value) not in {int, float} or abs(value) > 10**12 or not isfinite(value):
        raise ValueError("invalid bounded Cognition measure")
    return value


def _integer(value, low: int, high: int) -> int:
    if type(value) is not int or not low <= value <= high:
        raise ValueError("invalid Cognition limit")
    return value


@dataclass(frozen=True)
class EvidenceRef:
    id: str
    revision: str | None = None
    as_of: str | None = None
    known_at: str | None = None
    alias: str | None = None

    @property
    def key(self) -> str:
        return self.alias or self.id

    @classmethod
    def parse(cls, body: dict) -> EvidenceRef:
        fields(body, {"id"}, {"revision", "as_of", "known_at", "alias"})
        return cls(identifier(body["id"]), identifier(body["revision"]) if "revision" in body else None,
                   when(label(body["as_of"], 64)) if "as_of" in body else None,
                   when(label(body["known_at"], 64)) if "known_at" in body else None,
                   identifier(body["alias"]) if "alias" in body else None)


@dataclass(frozen=True)
class Request:
    id: str
    operation: str
    references: tuple[EvidenceRef, ...]
    payload: dict
    max_bytes: int
    max_ms: int

    @classmethod
    def parse(cls, body: dict) -> Request:
        fields(body, {"schema", "id", "operation", "payload"}, {"sources", "budget"})
        if body["schema"] != REQUEST_SCHEMA or body["operation"] not in OPS or not isinstance(body["payload"], dict):
            raise ValueError("invalid Cognition request version or operation")
        budget = fields(body.get("budget", {}), set(), {"bytes", "ms"})
        refs = tuple(EvidenceRef.parse(row) for row in rows(body.get("sources", []), MAX_REFS))
        if len({ref.key for ref in refs}) != len(refs):
            raise ValueError("evidence IDs must be unique within an operation")
        return cls(identifier(body["id"]), body["operation"], refs, body["payload"],
                   _integer(budget.get("bytes", 12288), 1024, 32768),
                   _integer(budget.get("ms", 1000), 25, 5000))

    @classmethod
    def decode(cls, raw: bytes) -> Request:
        if len(raw) > INPUT_BYTES:
            raise ValueError("Cognition request exceeds its byte limit")
        return cls.parse(load_json_with_unique_members(raw.decode("utf-8"), label="Cognition request"))


@dataclass(frozen=True)
class Deadline:
    ends: float

    @classmethod
    def start(cls, ms: int) -> Deadline:
        return cls(monotonic() + ms / 1000)

    def expired(self) -> bool:
        return monotonic() >= self.ends


def current(evidence: dict, ref: str) -> bool:
    return evidence.get(ref, {}).get("status") == "CURRENT"


def result(request: Request, body: dict, evidence: dict) -> dict:
    value = {"schema": RESULT_SCHEMA, "id": request.id, "operation": request.operation,
             "effects": "none", "result": body, "sources": list(evidence.values())}
    if len(canonical_json(value).encode("utf-8")) > request.max_bytes:
        # A partial decision without its supporting proof would be ambiguous.
        return {key: value[key] for key in ("schema", "id", "operation", "effects")} | {
            "result": {"status": "ABSTAINED", "reason": "output_budget"}, "sources": []}
    return value
