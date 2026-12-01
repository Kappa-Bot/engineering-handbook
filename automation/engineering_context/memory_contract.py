"""Versioned records for the local memory projection."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import re
import unicodedata

from .canonical import stable_hash

MEMORY_KINDS = frozenset({
    "semantic", "procedural", "episodic", "relational", "temporal", "decisional",
    "prospective", "strategic", "experimental", "inhibitory", "operational",
    "working", "metamemory",
})
RELATIONS = frozenset({
    "depends_on", "implements", "governed_by", "verified_by", "derived_from",
    "affects", "contradicts", "supersedes", "requires", "blocks", "supports",
    "rejected_because", "learned_from", "related", "contains", "amends",
    "activates", "selects", "projects", "has_value", "calls", "inherits",
})
VERIFICATIONS = frozenset({"observed", "owner_asserted", "inferred", "hypothesis", "unverified"})
AUTHORITIES = frozenset({"canonical", "owner", "evidence", "derived", "proposal"})
EXCLUDED_TERMS = frozenset({
    "a", "al", "an", "and", "con", "cual", "cuales", "de", "del", "el", "en", "for",
    "how", "is", "la", "las", "los", "of", "on", "or", "para", "por", "que", "se",
    "the", "to", "un", "una", "what", "which", "who", "y",
})
IDENTIFIER = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._:/@+-]{0,255}\Z")


def when(value: str) -> str:
    """Compare UTC dates/instants with a canonical sortable representation."""
    if len(value) == 10:
        value += "T00:00:00Z"
    result = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if result.tzinfo is None:
        raise ValueError("memory timestamps require a timezone")
    return result.astimezone(timezone.utc).isoformat(timespec="microseconds")


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def index_terms(text: str) -> tuple[str, ...]:
    normalized = unicodedata.normalize("NFKD", text.casefold())
    folded = "".join(c for c in normalized if not unicodedata.combining(c))
    return tuple(dict.fromkeys(
        token for token in re.findall(r"[^\W_]+", folded)
        if 2 <= len(token) <= 64 and token not in EXCLUDED_TERMS
    ))


def _identifier(value: str) -> None:
    if not IDENTIFIER.fullmatch(value):
        raise ValueError("invalid memory identifier")


def _text(value: str, limit: int, *, required: bool = False) -> None:
    if (required and not value.strip()) or len(value.encode("utf-8")) > limit or "\x00" in value:
        raise ValueError("invalid memory text")


def _interval(start: str | None, end: str | None) -> None:
    if start and end and when(start) >= when(end):
        raise ValueError("memory validity must be a nonempty half-open interval")
    if start:
        when(start)
    if end:
        when(end)


@dataclass(frozen=True)
class Access:
    """Grants supplied by the owning process. Remote identity is checked by its provider."""

    scopes: frozenset[str] = frozenset()


@dataclass(frozen=True)
class Node:
    id: str
    kind: str
    title: str
    summary: str = ""
    locator: str = ""
    aliases: tuple[str, ...] = ()
    verification: str = "owner_asserted"
    valid_from: str | None = None
    valid_until: str | None = None

    lifecycle: str = "active"

    def validate(self) -> None:
        _identifier(self.id)
        if self.kind not in MEMORY_KINDS or self.verification not in VERIFICATIONS or self.lifecycle not in {"active", "historical", "proposed"}:
            raise ValueError("unsupported memory record")
        _text(self.title, 256, required=True)
        _text(self.summary, 1200)
        _text(self.locator, 512)
        if len(self.aliases) > 160:
            raise ValueError("memory record has too many aliases")
        for alias in self.aliases:
            _text(alias, 160, required=True)
        _interval(self.valid_from, self.valid_until)

    def terms(self) -> tuple[str, ...]:
        return index_terms(" ".join((self.id, self.title, self.summary, *self.aliases)))[:256]


@dataclass(frozen=True)
class Fact:
    id: str
    subject: str
    relation: str
    object_id: str | None = None
    value: str | None = None
    evidence: str = ""
    verification: str = "owner_asserted"
    valid_from: str | None = None
    valid_until: str | None = None

    def validate(self) -> None:
        _identifier(self.id)
        _identifier(self.subject)
        if self.relation not in RELATIONS or self.verification not in VERIFICATIONS:
            raise ValueError("unsupported memory assertion")
        if (self.object_id is None) == (self.value is None):
            raise ValueError("memory assertion requires exactly one target or value")
        if self.object_id is not None:
            _identifier(self.object_id)
        if self.value is not None:
            _text(self.value, 512, required=True)
        if (self.relation == "has_value") != (self.value is not None):
            raise ValueError("only has_value assertions have literal values")
        _text(self.evidence, 512, required=True)
        _interval(self.valid_from, self.valid_until)


def relation(subject: str, predicate: str, object_id: str, evidence: str, *,
             verification: str = "owner_asserted") -> Fact:
    identity = stable_hash([subject, predicate, object_id, evidence]).removeprefix("sha256:")
    return Fact("rel:" + identity, subject, predicate, object_id, evidence=evidence, verification=verification)


@dataclass(frozen=True)
class Projection:
    """One authoritative source version. Importing it changes only that source."""

    source: str
    collection: str
    revision: str
    owner: str
    scope: str
    classification: str
    authority: str
    observed_at: str
    effective_at: str
    nodes: tuple[Node, ...]
    facts: tuple[Fact, ...] = ()
    retain_until: str | None = None

    def validate(self) -> None:
        for value in (self.source, self.collection, self.revision, self.owner, self.scope):
            _identifier(value)
        if self.classification not in {"public", "scoped"} or self.authority not in AUTHORITIES:
            raise ValueError("unsupported memory source policy")
        if self.classification == "scoped" and self.scope == "public":
            raise ValueError("scoped memory requires its own access scope")
        when(self.observed_at)
        when(self.effective_at)
        if self.retain_until:
            when(self.retain_until)
        if len(self.nodes) > 4096 or len(self.facts) > 16384:
            raise ValueError("source projection exceeds the record limit")
        for objects in (self.nodes, self.facts):
            if len({item.id for item in objects}) != len(objects):
                raise ValueError("source projection repeats a stable identifier")
            for item in objects:
                item.validate()

    def fingerprint(self) -> str:
        # The time we looked again is not a content change. A supplied earlier
        # effective date is still recorded when the projection actually changes.
        def records(items):
            result = []
            for item in sorted(items, key=lambda row: row.id):
                data = asdict(item)
                for key in ("valid_from", "valid_until"):
                    if data[key]:
                        data[key] = when(data[key])
                result.append(data)
            return result

        return stable_hash({"revision": self.revision, "nodes": records(self.nodes), "facts": records(self.facts)})

    def policy(self) -> tuple[str, ...]:
        return (self.collection, self.owner, self.scope, self.classification, self.authority,
                when(self.retain_until) if self.retain_until else "")
