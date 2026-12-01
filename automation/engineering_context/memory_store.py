"""Transactional, rebuildable local memory graph."""
from __future__ import annotations

from collections import deque
from contextlib import contextmanager
import json
from pathlib import Path
import sqlite3

from .canonical import canonical_json
from .memory_contract import Access, MEMORY_KINDS, Node, Projection, RELATIONS, index_terms, now, when

APPLICATION_ID = 0x4D4C4D45
SCHEMA_VERSION = 1
RESULT_SCHEMA = "melodiq-memory/query/v1"
MAX_DEPTH = 4
MAX_VISITS = 96
MAX_NEIGHBORS = 32

SCHEMA = (
    """CREATE TABLE memory_source (
        id TEXT PRIMARY KEY, collection TEXT NOT NULL, owner TEXT NOT NULL,
        scope TEXT NOT NULL, classification TEXT NOT NULL CHECK(classification IN ('scoped','public')),
        authority TEXT NOT NULL, retain_until TEXT NOT NULL,
        revoked INTEGER NOT NULL DEFAULT 0 CHECK(revoked IN (0,1))
    )""",
    "CREATE INDEX memory_source_collection ON memory_source(collection, id)",
    """CREATE TABLE memory_snapshot (
        seq INTEGER PRIMARY KEY, source TEXT NOT NULL REFERENCES memory_source(id) ON DELETE CASCADE,
        revision TEXT NOT NULL, fingerprint TEXT NOT NULL, observed TEXT NOT NULL,
        effective TEXT NOT NULL, recorded TEXT NOT NULL, live INTEGER NOT NULL CHECK(live IN (0,1))
    )""",
    "CREATE INDEX memory_snapshot_time ON memory_snapshot(source, effective DESC, recorded DESC, seq DESC)",
    "CREATE INDEX memory_snapshot_revision ON memory_snapshot(source, revision)",
    """CREATE TABLE memory_identity (
        id TEXT PRIMARY KEY, source TEXT NOT NULL REFERENCES memory_source(id) ON DELETE CASCADE
    )""",
    """CREATE TABLE memory_node (
        row_id INTEGER PRIMARY KEY, snapshot INTEGER NOT NULL REFERENCES memory_snapshot(seq) ON DELETE CASCADE,
        id TEXT NOT NULL REFERENCES memory_identity(id) ON DELETE CASCADE,
        kind TEXT NOT NULL, title TEXT NOT NULL, summary TEXT NOT NULL, locator TEXT NOT NULL,
        aliases TEXT NOT NULL, verification TEXT NOT NULL, lifecycle TEXT NOT NULL, valid_from TEXT, valid_until TEXT,
        UNIQUE(snapshot, id)
    )""",
    "CREATE INDEX memory_node_identity ON memory_node(id)",
    """CREATE TABLE memory_fact (
        snapshot INTEGER NOT NULL REFERENCES memory_snapshot(seq) ON DELETE CASCADE,
        id TEXT NOT NULL, subject TEXT NOT NULL REFERENCES memory_identity(id) ON DELETE CASCADE,
        relation TEXT NOT NULL, object_id TEXT REFERENCES memory_identity(id) ON DELETE CASCADE,
        value TEXT, evidence TEXT NOT NULL, verification TEXT NOT NULL, valid_from TEXT, valid_until TEXT,
        PRIMARY KEY(snapshot, id), CHECK((object_id IS NULL) != (value IS NULL))
    )""",
    "CREATE INDEX memory_fact_out ON memory_fact(subject, relation, object_id)",
    "CREATE INDEX memory_fact_in ON memory_fact(object_id, relation, subject)",
    """CREATE TABLE memory_term (
        term TEXT NOT NULL, node INTEGER NOT NULL REFERENCES memory_node(row_id) ON DELETE CASCADE,
        PRIMARY KEY(term, node)
    ) WITHOUT ROWID""",
    "CREATE INDEX memory_term_node ON memory_term(node)",
)


def _normal(value: str | None) -> str | None:
    return when(value) if value else None


class MemoryStore:
    """A projection for a local process. Authorization of the DB file remains with the OS."""

    def __init__(self, path: Path, *, writable: bool = False, clock=now):
        self.clock = clock
        self.writable = writable
        uri = path.resolve().as_uri() + ("?mode=rwc" if writable else "?mode=ro")
        self.db = sqlite3.connect(uri, uri=True, isolation_level=None, timeout=5)
        self.db.row_factory = sqlite3.Row
        try:
            self.db.execute("PRAGMA foreign_keys = ON")
            self.db.execute("PRAGMA trusted_schema = OFF")
            if writable:
                self.db.execute("PRAGMA secure_delete = ON")
                with self._transaction(write=True):
                    self._schema(create=True)
            else:
                self._schema(create=False)
        except BaseException:
            self.db.close()
            raise

    def __enter__(self) -> MemoryStore:
        return self

    def __exit__(self, *_):
        self.db.close()

    @contextmanager
    def _transaction(self, *, write: bool = False):
        self.db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        try:
            yield
            self.db.commit()
        except BaseException:
            self.db.rollback()
            raise

    def _schema(self, *, create: bool) -> None:
        app_id = self.db.execute("PRAGMA application_id").fetchone()[0]
        version = self.db.execute("PRAGMA user_version").fetchone()[0]
        if (app_id, version) == (APPLICATION_ID, SCHEMA_VERSION):
            return
        if not create or app_id or version or self.db.execute("SELECT 1 FROM sqlite_master LIMIT 1").fetchone():
            raise ValueError("unsupported or uninitialized memory database")
        for statement in SCHEMA:
            self.db.execute(statement)
        self.db.execute(f"PRAGMA application_id = {APPLICATION_ID}")
        self.db.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")

    def sync(self, projections: list[Projection], *, collection: str | None = None,
             effective_at: str | None = None) -> dict:
        """Apply changes together. An explicit complete collection also retires absent sources."""
        if len(projections) > 16000 or len({item.source for item in projections}) != len(projections):
            raise ValueError("invalid or duplicate memory source inventory")
        if collection is not None and (not effective_at or any(item.collection != collection for item in projections)):
            raise ValueError("collection replacement requires an effective time and matching sources")
        if sum(len(item.nodes) + len(item.facts) for item in projections) > 160000:
            raise ValueError("memory source inventory exceeds the total record budget")
        for item in projections:
            item.validate()
        added = changed = unchanged = retired = 0
        with self._transaction(write=True):
            recorded = self._recorded()
            staged = []
            for item in sorted(projections, key=lambda source: source.source):
                if when(item.observed_at) > recorded:
                    raise ValueError("a source cannot be recorded before it was observed")
                sequence, is_new = self._stage(item, recorded)
                if sequence is None:
                    unchanged += 1
                else:
                    staged.append((sequence, item))
                    if is_new:
                        added += 1
                    else:
                        changed += 1
            for sequence, item in staged:
                self._insert_nodes(sequence, item)
            for sequence, item in staged:
                self._insert_facts(sequence, item)
            if collection is not None:
                present = {item.source for item in projections}
                retired = self._retire_missing(collection, present, when(effective_at), recorded)
        return {"added": added, "changed": changed, "unchanged": unchanged, "retired": retired}

    def _recorded(self) -> str:
        recorded = when(self.clock())
        latest = self.db.execute("SELECT recorded FROM memory_snapshot ORDER BY seq DESC LIMIT 1").fetchone()
        if latest and recorded < latest["recorded"]:
            raise ValueError("local clock precedes the last recorded memory change")
        return recorded

    def _stage(self, item: Projection, recorded: str) -> tuple[int | None, bool]:
        rule = self.db.execute("""SELECT collection, owner, scope, classification, authority, retain_until, revoked
                                  FROM memory_source WHERE id=?""", (item.source,)).fetchone()
        new = rule is None
        if new:
            self.db.execute("""INSERT INTO memory_source
                (id, collection, owner, scope, classification, authority, retain_until) VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (item.source, *item.policy()))
        elif rule["revoked"] or tuple(rule)[:-1] != item.policy():
            raise ValueError("memory source is unavailable for import or its policy differs")
        effective = when(item.effective_at)
        fingerprint = item.fingerprint()
        immutable = self.db.execute(
            "SELECT fingerprint FROM memory_snapshot WHERE source=? AND revision=? AND live=1 AND fingerprint!=? LIMIT 1",
            (item.source, item.revision, fingerprint),
        ).fetchone()
        if immutable:
            raise ValueError("memory source revision is already bound to different content")
        previous = self._latest(item.source, effective)
        if previous is not None and previous["live"] and previous["fingerprint"] == fingerprint:
            return None, False
        sequence = self.db.execute("""INSERT INTO memory_snapshot
            (source, revision, fingerprint, observed, effective, recorded, live) VALUES (?, ?, ?, ?, ?, ?, 1)""",
            (item.source, item.revision, fingerprint, when(item.observed_at), effective, recorded)).lastrowid
        return sequence, new

    def _latest(self, source: str, effective: str) -> sqlite3.Row | None:
        return self.db.execute("""SELECT v.live, v.fingerprint, v.seq FROM memory_snapshot v
            WHERE v.source=? AND v.effective<=? AND NOT EXISTS (
                SELECT 1 FROM memory_snapshot tombstone WHERE tombstone.source=v.source
                    AND tombstone.live=0 AND tombstone.seq>v.seq AND tombstone.effective<=?)
            ORDER BY v.effective DESC, v.recorded DESC, v.seq DESC LIMIT 1""", (source, effective, effective)).fetchone()

    def _insert_nodes(self, sequence: int, item: Projection) -> None:
        for record in item.nodes:
            self.db.execute("INSERT OR IGNORE INTO memory_identity(id, source) VALUES (?, ?)", (record.id, item.source))
            identity = self.db.execute("SELECT source FROM memory_identity WHERE id=?", (record.id,)).fetchone()
            if identity["source"] != item.source:
                raise ValueError("memory record identity is already owned by another source")
            row_id = self.db.execute("""INSERT INTO memory_node
                (snapshot, id, kind, title, summary, locator, aliases, verification, lifecycle, valid_from, valid_until)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (sequence, record.id, record.kind, record.title, record.summary, record.locator,
                 canonical_json(record.aliases), record.verification, record.lifecycle, _normal(record.valid_from),
                 _normal(record.valid_until))).lastrowid
            self.db.executemany("INSERT INTO memory_term(term, node) VALUES (?, ?)",
                                ((term, row_id) for term in record.terms()))

    def _insert_facts(self, sequence: int, item: Projection) -> None:
        for fact in item.facts:
            for endpoint in (fact.subject, fact.object_id):
                if endpoint is None:
                    continue
                owner = self.db.execute("""SELECT s.classification, s.scope, s.revoked FROM memory_identity i
                    JOIN memory_source s ON i.source=s.id WHERE i.id=?""", (endpoint,)).fetchone()
                if not owner or owner["revoked"] or (owner["classification"] != "public" and
                        (item.classification == "public" or owner["scope"] != item.scope)):
                    raise ValueError("memory assertion target is unavailable in the source scope")
            self.db.execute("""INSERT INTO memory_fact VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                            (sequence, fact.id, fact.subject, fact.relation, fact.object_id, fact.value,
                             fact.evidence, fact.verification, _normal(fact.valid_from), _normal(fact.valid_until)))

    def _retire_missing(self, collection: str, present: set[str], effective: str, recorded: str) -> int:
        rows = self.db.execute("SELECT id FROM memory_source WHERE collection=? AND revoked=0", (collection,))
        absent = [row["id"] for row in rows if row["id"] not in present]
        return sum(self._withdraw(source, effective, recorded) for source in absent)

    def _withdraw(self, source: str, effective: str, recorded: str) -> bool:
        previous = self._latest(source, effective)
        if previous is None or not previous["live"]:
            scheduled = self.db.execute("""SELECT 1 FROM memory_snapshot v WHERE source=? AND live=1 AND effective>?
                AND NOT EXISTS (SELECT 1 FROM memory_snapshot tombstone WHERE tombstone.source=v.source
                    AND tombstone.live=0 AND tombstone.seq>v.seq AND tombstone.effective<=v.effective) LIMIT 1""",
                (source, effective)).fetchone()
            if not scheduled:
                return False
        self.db.execute("""INSERT INTO memory_snapshot
            (source, revision, fingerprint, observed, effective, recorded, live)
            VALUES (?, 'withdrawn', 'withdrawn', ?, ?, ?, 0)""", (source, recorded, effective, recorded))
        return True

    def withdraw(self, source: str, *, effective_at: str) -> bool:
        """Retire a source prospectively. Earlier authorized versions remain available."""
        with self._transaction(write=True):
            return self._withdraw(source, when(effective_at), self._recorded())

    def purge(self, source: str) -> bool:
        """Invalidate all historical reads and remove the source's local projected data."""
        with self._transaction(write=True):
            count = self.db.execute("UPDATE memory_source SET revoked=1 WHERE id=? AND revoked=0", (source,)).rowcount
            self.db.execute("DELETE FROM memory_snapshot WHERE source=?", (source,))
            self.db.execute("DELETE FROM memory_identity WHERE source=?", (source,))
        return bool(count)

    def reindex(self) -> int:
        with self._transaction(write=True):
            self.db.execute("DELETE FROM memory_term")
            total = 0
            for row in self.db.execute("SELECT row_id, id, kind, title, summary, aliases FROM memory_node"):
                terms = _indexed_terms(row)
                self.db.executemany("INSERT INTO memory_term(term, node) VALUES (?, ?)",
                                    ((term, row["row_id"]) for term in terms))
                total += len(terms)
            return total

    def integrity(self) -> dict:
        with self._transaction():
            problems = [r[0] for r in self.db.execute("PRAGMA quick_check") if r[0] != "ok"]
            if self.db.execute("PRAGMA foreign_key_check").fetchone():
                problems.append("memory foreign key check failed")
            for row in self.db.execute("SELECT row_id, id, kind, title, summary, aliases FROM memory_node"):
                terms = {item[0] for item in self.db.execute("SELECT term FROM memory_term WHERE node=?", (row["row_id"],))}
                if terms != set(_indexed_terms(row)):
                    problems.append("memory lexical projection differs. Run reindex.")
                    break
        return {"ok": not problems, "problems": problems}

    def history(self, source: str, *, access: Access = Access(), limit: int = 8, byte_budget: int = 8192) -> dict:
        if not 1 <= limit <= 20 or len(access.scopes) > 32 or not 512 <= byte_budget <= 65536:
            raise ValueError("invalid memory history controls")
        result = {"schema": "melodiq-memory/history/v1", "status": "UNAVAILABLE", "versions": [],
                  "bytes_budget": byte_budget, "bounds": []}
        checked = when(self.clock())
        with self._transaction():
            owner = self.db.execute("""SELECT * FROM memory_source
                WHERE id=? AND revoked=0 AND (retain_until='' OR retain_until>?)""", (source, checked)).fetchone()
            if not owner or (owner["classification"] != "public" and owner["scope"] not in access.scopes):
                return result
            versions = self.db.execute("""SELECT v.*, s.owner, s.authority, s.scope, s.classification, s.retain_until
                FROM memory_snapshot v JOIN memory_source s ON v.source=s.id
                WHERE v.source=? AND v.recorded<=? ORDER BY v.seq DESC LIMIT ?""", (source, checked, limit + 1)).fetchall()
            if len(versions) > limit:
                result["bounds"].append("result_limit")
            for row in versions[:limit]:
                if not _append_bounded(result, "versions", _receipt(row) | {"withdrawn": not bool(row["live"])}):
                    break
        if result["versions"] or result["bounds"]:
            result["status"] = "PARTIAL" if result["bounds"] else "COMPLETE"
        return result

    def query(self, text: str, *, access: Access = Access(), as_of: str | None = None,
              known_at: str | None = None, limit: int = 5, depth: int = 0,
              direction: str = "out", relations: tuple[str, ...] = (), kind: str | None = None,
              seeds: tuple[str, ...] = (), byte_budget: int = 8192, target: str | None = None,
              historical: bool = False, required_revision: tuple[str, str] | None = None,
              collections: tuple[str, ...] = (), exact_only: bool = False) -> dict:
        if len(text.encode("utf-8")) > 2048 or len(seeds) > 20 or not 1 <= limit <= 20 or not 0 <= depth <= MAX_DEPTH:
            raise ValueError("memory query exceeds its input or traversal limits")
        if len(access.scopes) > 32 or len(collections) > 8 or not 512 <= byte_budget <= 65536 or direction not in {"out", "in"}:
            raise ValueError("invalid memory query controls")
        if kind is not None and kind not in MEMORY_KINDS:
            raise ValueError("invalid memory kind")
        if len(relations) > len(RELATIONS) or set(relations) - RELATIONS:
            raise ValueError("invalid memory relation filter")
        checked = when(self.clock())
        valid_time = when(as_of) if as_of else checked
        system_time = when(known_at) if known_at else checked
        if system_time > checked:
            raise ValueError("known_at cannot be in the future")
        result = {"schema": RESULT_SCHEMA, "status": "UNAVAILABLE", "as_of": valid_time, "known_at": system_time,
                  "nodes": [], "facts": [], "route": [], "conflicts": [], "bounds": [],
                  "bytes_budget": byte_budget}
        with self._transaction():
            view = _Visible(self.db, access, checked, valid_time, system_time, historical, collections)
            if required_revision and not view.has_revision(*required_revision):
                return result | {"reason": "canonical_index_differs"}
            exact = view.node(text, kind) if text else None
            if exact:
                initial = [(exact, "exact_id")]
            elif exact_only or target:
                return result
            else:
                initial = view.deliver(text, seeds, limit + 1, kind)
            if target:
                if not view.node(target, None):
                    return result
                return view.path(exact, target, depth, direction, relations, result)
            return view.collect(initial, limit, depth, direction, relations, result)


def _indexed_terms(row: sqlite3.Row) -> tuple[str, ...]:
    return Node(row["id"], row["kind"], row["title"], row["summary"],
                aliases=tuple(json.loads(row["aliases"]))).terms()


def _receipt(row: sqlite3.Row) -> dict:
    return {key: row[key] for key in ("source", "revision", "fingerprint", "owner", "authority", "scope",
                                     "classification", "observed", "effective", "recorded", "retain_until")}


def _node(row: sqlite3.Row, reason: str) -> dict:
    return {key: row[key] for key in ("id", "kind", "title", "summary", "locator", "verification",
                                    "lifecycle", "valid_from", "valid_until")} | {"reason": reason, "provenance": _receipt(row)}


def _fact(row: sqlite3.Row) -> dict:
    return {key: row[key] for key in ("id", "subject", "relation", "object_id", "value", "evidence",
                                    "verification", "valid_from", "valid_until")} | {"provenance": _receipt(row)}


def _append_bounded(result: dict, key: str, item: dict | str) -> bool:
    # Reserve room for final status and bounds. Do not truncate references or assertions.
    result[key].append(item)
    if len(canonical_json(result).encode("utf-8")) + 128 <= result["bytes_budget"]:
        return True
    result[key].pop()
    if "context_bytes" not in result["bounds"]:
        result["bounds"].append("context_bytes")
    return False


class _Visible:
    """One read transaction and one authorization/time boundary for every graph lookup."""

    def __init__(self, db, access: Access, clock: str, as_of: str, known_at: str, historical: bool,
                 collections: tuple[str, ...]):
        self.db = db
        scopes = sorted(access.scopes)
        mask = " OR s.scope IN (" + ",".join("?" for _ in scopes) + ")" if scopes else ""
        groups = " AND s.collection IN (" + ",".join("?" for _ in collections) + ")" if collections else ""
        self.prefix = f"""WITH chosen AS (
            SELECT v.*, s.owner, s.authority, s.scope, s.classification, s.retain_until
              FROM memory_source s JOIN memory_snapshot v ON v.seq=(
                SELECT t.seq FROM memory_snapshot t WHERE t.source=s.id AND t.effective<=? AND t.recorded<=?
                  AND NOT EXISTS (SELECT 1 FROM memory_snapshot tombstone WHERE tombstone.source=t.source
                     AND tombstone.live=0 AND tombstone.seq>t.seq AND tombstone.effective<=? AND tombstone.recorded<=?)
                ORDER BY t.effective DESC, t.recorded DESC, t.seq DESC LIMIT 1)
             WHERE s.revoked=0 AND (s.classification='public'{mask})
               AND (s.retain_until='' OR s.retain_until>?){groups}
        ), nodes AS (
            SELECT n.*, v.source, v.revision, v.fingerprint, v.observed, v.effective, v.recorded,
                   v.owner, v.authority, v.scope, v.classification, v.retain_until
              FROM memory_node n JOIN chosen v ON n.snapshot=v.seq
             WHERE v.live=1 AND (n.lifecycle='active' OR ?) AND (n.valid_from IS NULL OR n.valid_from<=?)
                            AND (n.valid_until IS NULL OR n.valid_until>?)
        ), facts AS (
            SELECT f.*, v.source, v.revision, v.fingerprint, v.observed, v.effective, v.recorded,
                   v.owner, v.authority, v.scope, v.classification, v.retain_until
              FROM memory_fact f JOIN chosen v ON f.snapshot=v.seq
              JOIN nodes origin ON origin.id=f.subject LEFT JOIN nodes target ON target.id=f.object_id
             WHERE v.live=1 AND (f.object_id IS NULL OR target.id IS NOT NULL)
               AND (f.valid_from IS NULL OR f.valid_from<=?) AND (f.valid_until IS NULL OR f.valid_until>?)
        ) """
        self.params = (as_of, known_at, as_of, known_at, *scopes, clock, *collections, int(historical),
                       as_of, as_of, as_of, as_of)

    def _read(self, sql: str, params: tuple = ()):
        return self.db.execute(self.prefix + sql, (*self.params, *params))

    def has_revision(self, source: str, revision: str) -> bool:
        return bool(self._read("SELECT 1 FROM chosen WHERE source=? AND revision=? AND live=1",
                               (source, revision)).fetchone())

    def node(self, identity: str, kind: str | None) -> sqlite3.Row | None:
        return self._read("SELECT * FROM nodes WHERE id=? AND (? IS NULL OR kind=?)",
                          (identity, kind, kind)).fetchone()

    def deliver(self, query: str, seeds: tuple[str, ...], limit: int, kind: str | None) -> list:
        results = []
        known = set()
        for identity in seeds:
            row = self.node(identity, kind)
            if row and row["id"] not in known:
                known.add(row["id"])
                results.append((row, "mindset_route"))
        terms = index_terms(query)[:24]
        if terms and len(results) < limit:
            items = ",".join("?" for _ in terms)
            rows = self._read(f"""SELECT n.*, count(*) AS overlap FROM nodes n JOIN memory_term t ON n.row_id=t.node
                WHERE t.term IN ({items}) AND (? IS NULL OR n.kind=?) GROUP BY n.row_id
                ORDER BY overlap DESC, CASE n.authority WHEN 'canonical' THEN 0 WHEN 'owner' THEN 1 ELSE 2 END,
                         n.id LIMIT ?""", (*terms, kind, kind, limit + len(known)))
            results.extend((row, "lexical") for row in rows if row["id"] not in known)
        return results[:limit]

    def _adjacent(self, identity: str, direction: str, relations: tuple[str, ...]) -> list[sqlite3.Row]:
        field = "subject" if direction == "out" else "object_id"
        filter_sql = " AND relation IN (" + ",".join("?" for _ in relations) + ")" if relations else ""
        return list(self._read(f"SELECT * FROM facts WHERE {field}=?{filter_sql} ORDER BY relation,id,source LIMIT ?",
                               (identity, *relations, MAX_NEIGHBORS + 1)))

    def _bounds(self, result: dict, value: str) -> None:
        if value not in result["bounds"]:
            result["bounds"].append(value)

    def collect(self, initial: list, limit: int, depth: int, direction: str,
                relations: tuple[str, ...], result: dict) -> dict:
        if len(initial) > limit:
            self._bounds(result, "result_limit")
        seen: set[str] = set()
        frontier = deque()
        for row, reason in initial[:limit]:
            if _append_bounded(result, "nodes", _node(row, reason)):
                seen.add(row["id"])
                frontier.append((row["id"], 0))
        fact_ids = set()
        while frontier:
            identity, hops = frontier.popleft()
            if hops >= depth:
                continue
            rows = self._adjacent(identity, direction, relations)
            if len(rows) > MAX_NEIGHBORS:
                self._bounds(result, "degree_limit")
            for fact in rows[:MAX_NEIGHBORS]:
                next_id = fact["object_id"] if direction == "out" else fact["subject"]
                if next_id and next_id not in seen:
                    if len(seen) >= min(limit, MAX_VISITS):
                        self._bounds(result, "result_limit")
                        continue
                    target = self.node(next_id, None)
                    if not _append_bounded(result, "nodes", _node(target, fact["relation"])):
                        continue
                    seen.add(next_id)
                    frontier.append((next_id, hops + 1))
                key = (fact["source"], fact["id"])
                if key not in fact_ids and _append_bounded(result, "facts", _fact(fact)):
                    fact_ids.add(key)
        literal_subjects = sorted(seen) if not relations or "has_value" in relations else ()
        for identity in literal_subjects:
            conflicting = list(self._read("""SELECT * FROM facts
                WHERE subject=? AND relation='has_value' ORDER BY value,source,id LIMIT ?""", (identity, MAX_NEIGHBORS + 1)))
            for literal in conflicting[:MAX_NEIGHBORS]:
                key = (literal["source"], literal["id"])
                if key not in fact_ids and _append_bounded(result, "facts", _fact(literal)):
                    fact_ids.add(key)
            if len(conflicting) > MAX_NEIGHBORS:
                self._bounds(result, "degree_limit")
            if len({item["value"] for item in conflicting}) > 1:
                result["status"] = "CONTRADICTORY"
                _append_bounded(result, "conflicts", {"subject": identity, "assertions": [_fact(row) for row in conflicting[:MAX_NEIGHBORS]]})
        if any(fact["relation"] == "contradicts" for fact in result["facts"]):
            result["status"] = "CONTRADICTORY"
        if result["nodes"] and result["status"] != "CONTRADICTORY":
            exact = len(initial) == 1 and initial[0][1] == "exact_id"
            result["status"] = "COMPLETE" if exact and not depth and not result["bounds"] else "PARTIAL"
        elif not result["nodes"] and result["bounds"]:
            result["status"] = "PARTIAL"
        return result

    def path(self, start: sqlite3.Row, target: str, depth: int, direction: str, relations: tuple[str, ...],
             result: dict) -> dict:
        frontier = deque([(start["id"], ())])
        seen = {start["id"]}
        steps = None
        while frontier:
            identity, route = frontier.popleft()
            if identity == target:
                steps = route
                break
            if len(route) >= depth:
                if self._adjacent(identity, direction, relations):
                    self._bounds(result, "hop_limit")
                continue
            rows = self._adjacent(identity, direction, relations)
            if len(rows) > MAX_NEIGHBORS:
                self._bounds(result, "degree_limit")
            for edge in rows[:MAX_NEIGHBORS]:
                next_id = edge["object_id"] if direction == "out" else edge["subject"]
                if next_id is None or next_id in seen:
                    continue
                if len(seen) >= MAX_VISITS:
                    self._bounds(result, "visited_limit")
                    break
                seen.add(next_id)
                frontier.append((next_id, (*route, edge)))
        if steps is not None:
            _append_bounded(result, "nodes", _node(start, "exact_id"))
            for edge in steps:
                if not _append_bounded(result, "route", _fact(edge)):
                    break
            result["status"] = "COMPLETE" if len(result["route"]) == len(steps) and not result["bounds"] else "PARTIAL"
        elif result["bounds"]:
            result["status"] = "PARTIAL"
        return result
