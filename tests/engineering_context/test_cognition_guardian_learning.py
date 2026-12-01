"""Synthetic, in-process receiver tests for scoped assessment and proposal review."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from automation.engineering_context.cognition_contracts import EvidenceRef
from automation.engineering_context.cognition_evidence import resolve
from automation.engineering_context.cognition_guardian import assess
from automation.engineering_context.cognition_learning import learn
from automation.engineering_context.memory_contract import Access, Node, Projection
from automation.engineering_context.memory_store import MemoryStore


DAY = "2026-12-01"
SCOPE = "lab.panel"
REV = "build:4"


def source(name, *, authority="evidence", kind="experimental", owner="measures", receipt=None):
    row = {"id": name, "status": "CURRENT", "authority": authority, "verification": "observed",
           "scope": SCOPE, "owner": owner, "source": "source:" + name, "revision": "rev:" + name,
           "locator": "fixture:" + name, "kind": kind, "resolved_at": DAY}
    if receipt is not None:
        row["receipt"] = receipt
    return row


def observation(channel, subject="search"):
    return {"channel": channel, "subject": subject, "revision": REV, "environment": "windows-lab",
            "method": "clock-a", "coverage": "bounded-panel"}


def assessment(*checks):
    return {"scope": SCOPE, "revision": REV, "as_of": DAY, "checks": list(checks)}


class GuardianTests(unittest.TestCase):
    def setUp(self):
        bound = observation("performance")
        self.obs = bound | {"type": "measurement", "metric": "lookup", "unit": "ms", "value": 21, "samples": 5}
        self.rule = bound | {"type": "threshold", "metric": "lookup", "unit": "ms", "operator": "max",
                             "limit": 20, "min_samples": 5}
        self.evidence = {"reading": source("reading", receipt=self.obs),
                         "budget": source("budget", authority="owner", owner="quality", receipt=self.rule)}
        self.check = {"channel": "performance", "subject": "search", "observation_ref": "reading", "rule_ref": "budget"}

    def test_numeric_limit_from_verified_owner_and_exact_observed_coverage(self):
        original = deepcopy(self.evidence)
        alias = self.evidence | {"second-name": self.evidence["reading"]}
        hit = assess(assessment(self.check, self.check | {"observation_ref": "second-name"}), alias)
        self.assertEqual(self.evidence, original)
        self.assertEqual((hit["status"], hit["duplicates"], len(hit["checks"])), ("FINDINGS", 1, 1))
        self.assertEqual(hit["checks"][0]["standard"], "pat-performance-budgeting")
        self.assertEqual(hit["checks"][0]["coverage"], "bounded-panel")
        for value, operator, expected in ((20, "max", "SCOPED_CLEAR"), (19, "min", "FINDINGS")):
            with self.subTest(value=value):
                self.obs["value"], self.rule["operator"] = value, operator
                self.assertEqual(assess(assessment(self.check), self.evidence)["status"], expected)

    def test_unverified_or_cross_scope_inputs_cannot_establish_a_measured_breach(self):
        for field, value in (("unit", "s"), ("method", "observer-b"), ("environment", "field"),
                             ("coverage", "other-panel"), ("subject", "other"), ("revision", "build:9"),
                             ("min_samples", 6), ("limit", True), ("limit", float("nan"))):
            with self.subTest(field=field):
                evidence = deepcopy(self.evidence)
                evidence["budget"]["receipt"][field] = value
                self.assertEqual(assess(assessment(self.check), evidence)["status"], "INSUFFICIENT_EVIDENCE")
        for key, field, value in (("budget", "authority", "derived"), ("reading", "scope", "other.private"),
                                  ("reading", "status", "CONTRADICTORY"), ("reading", "verification", "inferred"),
                                  ("budget", "status", "HISTORICAL")):
            with self.subTest(field=field):
                evidence = deepcopy(self.evidence)
                evidence[key][field] = value
                out = assess(assessment(self.check), evidence)
                self.assertEqual(out["status"], "INSUFFICIENT_EVIDENCE")
                self.assertNotIn("other.private", str(out))
        with self.assertRaises(ValueError):
            assess(assessment(self.check | {"receipt": self.obs}), {})
        self.assertEqual(assess(assessment(), self.evidence)["status"], "INSUFFICIENT_EVIDENCE")

    def test_control_failure_requires_matching_owner_exception_and_valid_window(self):
        bound = observation("security", "viewer-role")
        evidence = {"check": source("check", receipt=bound | {"type": "control", "outcome": "FAIL"}),
                    "waiver": source("waiver", authority="owner", receipt=bound | {
                        "type": "exception", "observation_ref": "check", "valid_from": DAY, "valid_until": "2026-12-02"})}
        check = {"channel": "security", "subject": "viewer-role", "observation_ref": "check", "exception_ref": "waiver"}
        request = assessment(check)
        first = assess(request, evidence)
        self.assertEqual(first["status"], "FINDINGS")
        proof = first["checks"][0]["fingerprint"]
        evidence["waiver"]["receipt"]["fingerprint"] = proof
        self.assertEqual(assess(request, evidence)["status"], "SCOPED_EXCEPTIONS")
        self.assertEqual(assess(request | {"as_of": "2026-12-02"}, evidence)["status"], "FINDINGS")
        for resolved in ("2026-12-02", None):
            stale = evidence | {"waiver": evidence["waiver"] | {"resolved_at": resolved}}
            self.assertEqual(assess(request, stale)["status"], "FINDINGS")
        for key, val in (("subject", "editor-role"), ("valid_from", "2026-12-02"), ("coverage", "one-other-case")):
            other = deepcopy(evidence)
            other["waiver"]["receipt"][key] = val
            self.assertEqual(assess(request, other)["status"], "FINDINGS")
        evidence["waiver"]["status"] = "UNAVAILABLE"
        self.assertEqual(assess(request, evidence)["checks"][0]["status"], "FINDING")
        evidence["check"]["receipt"]["outcome"] = "PASS"
        some = assess(assessment(check, check | {"observation_ref": "missing"}), evidence)
        self.assertEqual((some["status"], some["unverified"]), ("INSUFFICIENT_EVIDENCE", 1))

    def test_exception_follows_proof_across_aliases_and_rejects_rebinding(self):
        bound = observation("performance")
        original = assess(assessment(self.check), self.evidence)["checks"][0]
        waiver = bound | {"type": "exception", "fingerprint": original["fingerprint"],
                          "valid_from": DAY, "valid_until": "2026-12-02"}
        evidence = self.evidence | {"exception": source("exception", authority="owner", receipt=waiver),
                                    "meter-alias": self.evidence["reading"], "budget-alias": self.evidence["budget"]}
        check = self.check | {"exception_ref": "exception"}
        renamed = check | {"observation_ref": "meter-alias", "rule_ref": "budget-alias"}
        accepted = assess(assessment(check, renamed), evidence)
        self.assertEqual((accepted["status"], accepted["duplicates"]), ("SCOPED_EXCEPTIONS", 1))
        self.assertEqual(accepted["checks"][0]["fingerprint"], original["fingerprint"])
        for field in ("reading", "budget"):
            with self.subTest(field=field):
                other = evidence | {field: evidence[field] | {"id": "different-record"}}
                finding, = assess(assessment(check), other)["checks"]
                self.assertEqual(finding["status"], "FINDING")
                self.assertNotEqual(finding["fingerprint"], original["fingerprint"])
        self.obs["value"] = 48
        self.assertEqual(assess(assessment(check), evidence)["checks"][0]["status"], "FINDING")

    def test_prior_receipt_annotates_only_the_same_observed_finding(self):
        first = assess(assessment(self.check), self.evidence)["checks"][0]
        prior = observation("performance") | {"type": "prior_finding", "fingerprint": first["fingerprint"]}
        known = self.evidence | {"previous": source("previous", receipt=prior)}
        linked = self.check | {"prior_ref": "previous"}
        result = assess(assessment(self.check, linked), known)
        self.assertEqual((result["duplicates"], result["status"]), (1, "FINDINGS"))
        self.assertEqual(result["checks"], [first | {"prior_ref": "previous"}])
        for field, value in (("coverage", "other"), ("revision", "build:1"), ("fingerprint", "other")):
            with self.subTest(field=field):
                other = known | {"previous": source("previous", receipt=prior | {field: value})}
                self.assertEqual(assess(assessment(linked), other)["checks"], [first])
        for field, value in (("scope", "other"), ("status", "HISTORICAL"), ("authority", "proposal")):
            with self.subTest(field=field):
                other = known | {"previous": known["previous"] | {field: value}}
                self.assertEqual(assess(assessment(linked), other)["checks"], [first])
        self.obs["value"] = 22
        changed = assess(assessment(linked), known)["checks"][0]
        self.assertNotEqual(changed["fingerprint"], first["fingerprint"])
        self.assertNotIn("prior_ref", changed)

    def test_ux_pwa_and_legal_are_scoped_control_observations(self):
        for channel, standard in (("ux", "std-ui-ux-quality-baseline"), ("pwa", "std-web-pwa-baseline"),
                                  ("legal", "std-public-website-legal-trust-baseline")):
            with self.subTest(channel=channel):
                check = {"channel": channel, "subject": "notice", "observation_ref": "seen"}
                proof = observation(channel, "notice") | {"type": "control", "outcome": "FAIL"}
                result = assess(assessment(check), {"seen": source("seen", receipt=proof)})
                self.assertEqual(result["coverage"], "requested_checks_only")
                row, = result["checks"]
                self.assertEqual((row["status"], row["coverage"], row["standard"]),
                                 ("FINDING", "bounded-panel", standard))
                self.assertEqual(assess(assessment(check), {})["status"], "INSUFFICIENT_EVIDENCE")

    def test_memory_resolver_requires_a_separate_receipt_reader_and_checks_access_first(self):
        with TemporaryDirectory() as tmp, MemoryStore(Path(tmp) / "memory.db", writable=True, clock=lambda: DAY) as store:
            record = Node("fixture-control", "experimental", "Owned read permission",
                          locator="fixture:role/read", verification="observed")
            projection = Projection("test-source", "lab", "rev:42", "owner-a", SCOPE, "scoped", "evidence",
                                    DAY, DAY, (record,))
            store.sync([projection], collection="lab", effective_at=DAY)
            ref = EvidenceRef.parse({"id": "fixture-control"})
            calls = []

            def trusted_reader(resolved):
                calls.append(resolved["id"])
                return observation("security", "role") | {"type": "control", "outcome": "FAIL"}

            request = assessment({"channel": "security", "subject": "role", "observation_ref": "c"})
            scoped = Access(frozenset({SCOPE}))
            self.assertEqual(resolve(store, ref, Access(), receipt_reader=trusted_reader)["status"], "UNAVAILABLE")
            self.assertEqual(calls, [])
            ordinary = resolve(store, ref, scoped)
            self.assertEqual(assess(request, {"c": ordinary})["status"], "INSUFFICIENT_EVIDENCE")
            backed = resolve(store, ref, scoped, receipt_reader=trusted_reader)
            self.assertEqual(assess(request, {"c": backed})["status"], "FINDINGS")
            self.assertEqual(calls, ["fixture-control"])


class LearningTests(unittest.TestCase):
    def setUp(self):
        self.evidence = {"run-a": source("run-a", owner="worker-a")}
        self.definition = {"id": "candidate-a", "kind": "lesson", "subject": "search", "context": "lab",
                           "statement": "Compare the selected revision before reuse.", "sources": ["run-a"],
                           "transfer_when": ["same-format"], "exclude_when": ["legacy"], "expires_at": "2026-12-10"}

    def propose(self, **changes):
        return learn({"operation": "propose", "scope": SCOPE, "as_of": DAY,
                      "candidate": self.definition | changes}, self.evidence)

    def review(self, draft, **changes):
        return learn({"operation": "review", "scope": SCOPE, "as_of": DAY, "candidate": draft,
                      "conditions": ["same-format"], "context": "other-lab", "review_refs": ["second"]} | changes,
                     self.evidence)

    def corroborate(self, draft):
        self.evidence["second"] = source("second", owner="worker-b", receipt={"type": "corroboration",
                                         "digest": draft["digest"], "context": "other-lab", "outcome": "confirmed"})

    def test_versioned_candidate_requires_independent_current_bound_review_and_transfer(self):
        draft = self.propose()["candidate"]
        self.assertEqual(draft, self.propose()["candidate"])
        self.assertNotEqual(draft["digest"], self.propose(statement="A different observation.")["candidate"]["digest"])
        self.assertEqual(self.review(draft)["status"], "WITHHELD")
        self.corroborate(draft)
        approved = self.review(draft)
        self.assertEqual((approved["status"], approved["policy_effect"], approved["governance"]),
                         ("OWNER_REVIEW_REQUIRED", "none", "gov-knowledge-promotion"))
        for conditions in ([], ["same-format", "legacy"]):
            self.assertEqual(self.review(draft, conditions=conditions)["reason"], "transfer_conditions_unsatisfied")
        self.assertEqual(self.review(draft, context="other-environment")["status"], "WITHHELD")
        self.assertEqual(self.review(draft, as_of="2026-12-10")["status"], "INACTIVE")
        for field in ("owner", "source", "locator"):
            self.corroborate(draft)
            self.evidence["second"][field] = self.evidence["run-a"][field]
            self.assertEqual(self.review(draft)["status"], "WITHHELD")

    def test_revocation_revision_content_tamper_and_contradiction_retain_candidate(self):
        draft = self.propose()["candidate"]
        self.corroborate(draft)
        self.evidence["second"]["receipt"]["outcome"] = "contradicted"
        self.assertEqual(self.review(draft)["reason"], "contradictory_review")
        for field, val in (("status", "UNAVAILABLE"), ("status", "HISTORICAL"), ("scope", "private.other"),
                           ("revision", "rev:replaced")):
            self.evidence["run-a"] = source("run-a", owner="worker-a") | {field: val}
            result = self.review(draft)
            self.assertEqual(result["status"], "WITHHELD")
            self.assertNotIn("private.other", str(result))
        with self.assertRaises(ValueError):
            self.review(draft | {"definition": draft["definition"] | {"statement": "A replacement lesson."}})

    def test_negative_memory_preserves_scoped_observed_cause(self):
        self.evidence["run-a"] = source("run-a", kind="inhibitory", receipt={"type": "discard", "subject": "search",
                              "context": "lab", "reason": "The gated workflow had two unconfirmed results."})
        draft = self.propose(kind="negative")["candidate"]
        self.assertEqual(draft["observations"], [{"source_ref": "run-a", "disposition": "DISCARDED_IN_CONTEXT",
                          "reason": "The gated workflow had two unconfirmed results."}])
        self.evidence["run-a"]["receipt"]["context"] = "outside"
        self.assertEqual(self.review(draft)["status"], "WITHHELD")

    def test_owner_withdrawal_and_current_read_time_override_backdated_review(self):
        draft = self.propose()["candidate"]
        self.corroborate(draft)
        self.evidence["second"]["resolved_at"] = "2026-12-10"
        self.assertEqual(self.review(draft)["status"], "INACTIVE")
        self.corroborate(draft)
        self.evidence["closed"] = source("closed", authority="owner", owner="worker-a",
            receipt={"type": "withdrawal", "digest": draft["digest"]})
        self.assertEqual(self.review(draft, review_refs=["second", "closed"])["reason"], "owner_withdrew_candidate")
        self.evidence["closed"]["status"] = "CONTRADICTORY"
        self.assertEqual(self.review(draft, review_refs=["closed", "second"])["status"], "WITHHELD")
        self.evidence["run-a"].pop("resolved_at")
        self.assertEqual(self.review(draft)["reason"], "current_resolution_time_required")

    def test_routing_trial_compares_observed_method_without_altering_routing(self):
        trial = {"type": "routing_trial", "subject": "search", "context": "lab", "metric": "valid_answers",
                 "unit": "cases", "samples": 12, "better": "higher", "baseline": 5, "candidate": 5,
                 "method": "held-out panel"}
        self.evidence["run-a"]["receipt"] = trial
        draft = self.propose(kind="routing")["candidate"]
        self.assertEqual(draft["observations"][0]["disposition"], "NO_GAIN")
        self.corroborate(draft)
        self.assertEqual(self.review(draft)["reason"], "routing_gain_unverified")
        trial["candidate"] = 6
        better = self.propose(kind="routing")["candidate"]
        self.assertNotEqual(better["digest"], draft["digest"])
        self.assertEqual(better["observations"][0]["disposition"], "SCOPED_GAIN")
        self.corroborate(better)
        self.assertEqual(self.review(better)["policy_effect"], "none")
