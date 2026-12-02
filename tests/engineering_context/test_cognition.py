from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from automation.engineering_context.canonical import canonical_json
from automation.engineering_context.cognition_cli import evaluate
from automation.engineering_context.cognition_contracts import REQUEST_SCHEMA, Request
from automation.engineering_context.cognition_runtime import (
    CORE_ACTION_TOOL, CORE_OPERATION, CORE_PLAN_OPERATION, Admission, StagedDraft, execute_staged_draft,
)
from automation.engineering_context.memory_contract import Access, Fact, Node, Projection, relation
from automation.engineering_context.memory_federation import CORE_READ_TOOL, read_references
from automation.engineering_context.memory_store import MemoryStore

EARLY = "2026-02-01"
TODAY = "2026-03-01"
LATE = "2026-04-01"
ALPHA = Access(frozenset({"lab.alpha"}))
BETA = Access(frozenset({"lab.beta"}))


def request(operation, payload, *refs, budget=None):
    return Request.parse({
        "schema": REQUEST_SCHEMA, "id": "test-cognition", "operation": operation, "payload": payload,
        "sources": [ref if isinstance(ref, dict) else {"id": ref} for ref in refs], "budget": budget or {},
    })


class FixtureStore(unittest.TestCase):
    def setUp(self):
        area = TemporaryDirectory(prefix="cognition-tests-")
        self.addCleanup(area.cleanup)
        self.time = TODAY
        self.db = MemoryStore(Path(area.name) / "memory.sqlite", writable=True, clock=lambda: self.time)
        self.addCleanup(self.db.__exit__)

    def register(self, key, *, kind="operational", title=None, note="", scope="public",
                 owner="fixture-owner", value=None, facts=(), effective=EARLY, revision="v1", retain_until=None):
        locator = f"synthetic/{key}.txt#L1"
        node = Node(key, kind, title or key, note, locator, verification="observed")
        values = (Fact(f"value:{revision}:{key}", key, "has_value", value=value, evidence=locator,
                       verification="observed"),) if value is not None else ()
        entry = Projection(f"source:{key}", "fixture", revision, owner, scope,
                           "public" if scope == "public" else "scoped", "owner", EARLY, effective,
                           (node,), values + tuple(facts), retain_until)
        self.db.sync([entry])

    def run_case(self, op, case, *refs, access=Access(), receipts=None, budget=None):
        return evaluate(request(op, case, *refs, budget=budget), self.db, access=access, receipt_reader=receipts)


class CognitionTests(FixtureStore):
    def test_decision_recall_retains_reason_and_provenance(self):
        self.register("adr-orchid", kind="decisional", title="Choose one owner",
                      note="Choose the existing router to preserve authority and keep migrations reversible.")
        outcome = self.run_case("recall", {}, "adr-orchid")
        self.assertIn("preserve authority", outcome["result"]["excerpts"][0]["excerpt"])
        self.assertEqual(outcome["sources"][0]["locator"], "synthetic/adr-orchid.txt#L1")
        self.assertEqual(outcome["sources"][0]["revision"], "v1")

    def test_recall_limits_available_excerpts_instead_of_selected_references(self):
        self.register("private-record", note="Private excerpt", scope="lab.alpha")
        unavailable = ("private-record", "missing-1", "missing-2", "missing-3", "missing-4")
        available = tuple(f"available-{index}" for index in range(6))
        for key in available:
            self.register(key, note=f"Public excerpt for {key}")

        for count, status, truncated in ((0, "UNAVAILABLE", False), (1, "FOUND", False), (6, "FOUND", True)):
            with self.subTest(available=count):
                outcome = self.run_case("recall", {}, *unavailable, *available[:count])
                result = outcome["result"]
                self.assertEqual(result["status"], status)
                self.assertEqual([row["id"] for row in result["excerpts"]], list(available[:min(count, 5)]))
                self.assertEqual(result["truncated"], truncated)
                self.assertEqual(outcome["sources"][:5], [
                    {"id": key, "key": key, "status": "UNAVAILABLE"} for key in unavailable
                ])

    def test_impact_traces_two_edges_and_hides_unauthorized_endpoints(self):
        self.register("shared")
        self.register("interface", facts=(relation("interface", "depends_on", "shared", "interface.py#L2"),))
        self.register("internal-bridge", scope="lab.alpha",
                      facts=(relation("internal-bridge", "depends_on", "interface", "bridge.py#L3"),))
        case = {"subject": "shared", "target": "internal-bridge", "depth": 2}
        denied = self.run_case("impact", case, access=BETA)["result"]
        allowed = self.run_case("impact", case, access=ALPHA)["result"]
        self.assertEqual((denied["status"], denied["route"]), ("UNAVAILABLE", []))
        self.assertEqual([edge["evidence"] for edge in allowed["route"]], ["interface.py#L2", "bridge.py#L3"])
        public = self.run_case("impact", {"subject": "shared"})["result"]
        self.assertNotIn("internal-bridge", canonical_json(public))
        self.assertEqual(self.run_case("recall", {}, "internal-bridge", access=BETA)["sources"],
                         [{"id": "internal-bridge", "key": "internal-bridge", "status": "UNAVAILABLE"}])

    def test_temporal_fact_intervals_and_competing_claims(self):
        facts = (
            Fact("prior", "release-gate", "has_value", value="amber", evidence="old.md", valid_until=TODAY),
            Fact("later", "release-gate", "has_value", value="green", evidence="new.md", valid_from=TODAY),
        )
        self.register("release-gate", facts=facts)
        aliases = ({"id": "release-gate", "alias": "before", "as_of": EARLY},
                   {"id": "release-gate", "alias": "after", "as_of": TODAY})
        case = {"problem": "A gate changed", "objective": "Keep the evidence", "alternatives": [],
                "inferences": [{"method": "temporal", "claim": "Recorded decision stages", "premises": ["before", "after"]}]}
        observed = self.run_case("reason", case, *aliases)
        self.assertEqual(observed["result"]["inferences"][0]["classification"], "temporal_observation")
        also = Fact("competing", "release-gate", "has_value", value="red", evidence="audit.md", valid_from=TODAY)
        self.register("release-gate", facts=(*facts, also), revision="v2")
        now = self.run_case("reason", case | {"inferences": []}, "release-gate")
        self.assertEqual(now["result"]["contradictions"], ["release-gate"])
        self.assertEqual(now["result"]["status"], "ABSTAINED")

    def test_discarded_trial_retains_negative_evidence_without_widening_scope(self):
        self.register("genesis:sample", kind="inhibitory", note="Discarded because the fixture missed multi-hop requests.",
                      scope="lab.alpha")
        output = self.run_case("recall", {}, "genesis:sample", access=ALPHA)
        self.assertEqual(output["result"]["excerpts"][0]["kind"], "inhibitory")
        self.assertIn("Discarded", output["result"]["excerpts"][0]["excerpt"])

    def test_constraints_dominate_value_and_missing_proof_cannot_pick_an_option(self):
        rule = canonical_json({"type": "required_condition", "equals": "yes", "facts": ["reuse-safe", "new-safe"]})
        for key, value in (("rule-scope", rule), ("reuse-safe", "yes"), ("new-safe", "no"),
                           ("reuse-value", "12"), ("new-value", "99"), ("ownership", None)):
            self.register(key, value=value)
        case = {"problem": "Choose a shared architecture", "objective": "Reuse under scope and readiness",
                "required_rules": ["rule-scope"], "criteria": [{"id": "value", "direction": "max"}],
                "alternatives": [
                    {"id": name, "label": name, "evidence": ["ownership"],
                     "checks": [{"rule": "rule-scope", "fact": f"{name}-safe", "equals": "yes"}],
                     "metrics": {"value": f"{name}-value"}}
                    for name in ("reuse", "new")]}
        refs = ("rule-scope", "reuse-safe", "new-safe", "reuse-value", "new-value", "ownership")
        result = self.run_case("reason", case, *refs)["result"]
        self.assertEqual(result["recommendation"], "reuse")
        self.assertEqual(result["alternatives"][1]["status"], "DISCARDED")
        missing = deepcopy(case)
        missing["alternatives"][1]["checks"].clear()
        result = self.run_case("reason", missing, *refs)["result"]
        self.assertEqual(result["status"], "ABSTAINED")
        self.assertEqual(result["alternatives"][1]["missing_checks"], ["rule-scope"])
        changed_rule = deepcopy(case)
        changed_rule["alternatives"][1]["checks"][0]["equals"] = "no"
        result = self.run_case("reason", changed_rule, *refs)["result"]
        self.assertEqual(result["alternatives"][1]["constraints"][0]["status"], "UNBOUND")
        self.assertEqual(result["status"], "ABSTAINED")

    def test_simulation_labels_causal_hypothesis_and_cannot_dispatch(self):
        self.register("work-note")
        info = {"problem": "Long waiting time", "objective": "Compare changes",
                "alternatives": [{"id": "status-quo", "label": "Keep current", "evidence": ["work-note"],
                                  "assumptions": ["No provider change"]},
                                 {"id": "reshape", "label": "Change one edge", "evidence": ["work-note"],
                                  "side_effects": "Requires testing an extra permission scope"}],
                "inferences": [{"method": "causal", "from": "worker", "to": "delay", "claim": "Worker increases delay",
                                "premises": ["work-note"]}]}
        output = self.run_case("simulate", info, "work-note")
        self.assertEqual((output["effects"], output["result"]["status"]), ("none", "SIMULATED"))
        self.assertEqual(output["result"]["inferences"][0]["classification"], "hypothesis")
        self.assertEqual(output["result"]["inferences"][0]["gap"], "controlled_causal_evidence")

    def test_executive_honors_capacity_dependencies_and_unknown_external_status(self):
        refs = {"lead": None, "capacity": "0.3", "effort-a": "0.1", "effort-b": "0.2",
                "state": "PROPOSED", "outcome": None}
        for key, value in refs.items():
            self.register(key, value=value)
        goals = [{"id": "goal", "outcome": "Deliver supported protocol", "measure": "Verified request",
                  "owner": "lead", "milestones": ["Prepare and verify"]}]
        items = [{"id": key, "goal": "goal", "status_ref": "state", "dependencies": deps,
                  "evidence": ["outcome"], "resources": {"days": f"effort-{key}"}}
                 for key, deps in (("b", ["a"]), ("a", []))]
        case = {"goals": goals, "initiatives": items, "capacity": {"days": "capacity"}}
        planned = self.run_case("prioritize", case, *refs)["result"]
        self.assertEqual((planned["waves"], planned["approval"], planned["unused_capacity"]),
                         ([["a"], ["b"]], "OWNER_REQUIRED", {"days": "0.0"}))
        items[1]["dependencies"] = ["private-core-assignment"]
        outcome = self.run_case("prioritize", case, *refs)["result"]
        self.assertEqual(outcome["waves"], [])
        self.assertIn("DEPENDENCY_UNAVAILABLE", {item["disposition"] for item in outcome["initiatives"]})
        items[1]["dependencies"] = ["b"]
        outcome = self.run_case("prioritize", case, *refs)["result"]
        self.assertEqual({item["disposition"] for item in outcome["initiatives"]}, {"DEPENDENCY_CYCLE"})

    def test_source_withdrawal_and_output_budget_fail_closed(self):
        self.register("conclusive", note="A demonstrated reason. " * 34)
        self.assertEqual(self.run_case("recall", {}, "conclusive")["result"]["status"], "FOUND")
        clipped = self.run_case("recall", {}, "conclusive", budget={"bytes": 1024})
        self.assertEqual(clipped["result"]["reason"], "output_budget")
        self.assertTrue(self.db.withdraw("source:conclusive", effective_at=TODAY))
        self.assertEqual(self.run_case("recall", {}, "conclusive")["result"]["status"], "UNAVAILABLE")
        pending = self.run_case("prepare", {"objective": "Prepare internal work", "operation": "save_internal_draft",
                                            "required": ["conclusive"]}, "conclusive")
        self.assertEqual((pending["result"]["status"], pending["result"]["missing"]), ("HELD", ["conclusive"]))

    def test_current_core_federation_receipt_stays_request_bound(self):
        scope = {"kind": "prospect", "leadId": LEAD}
        result = envelope({"kind": "context_explanation", "scope": scope, "sourceRefs": [
            {"kind": "lead", "id": LEAD, "version": 1, "observedAt": TODAY}], "ruleRefs": [], "conflicts": []})
        output = read_references(scope, advertised={CORE_READ_TOOL}, invoke=lambda *_: result,
                                 authorized=lambda _: True, clock=lambda: TODAY)
        self.assertEqual(output["correlation_id"], CORRELATION)
        self.assertEqual(output["persistence"], "request_only")

    def test_receipt_lookup_does_not_run_on_recall_and_expiry_abstains_in_assessment(self):
        self.register("limited", title="Scoped evidence", note="Keep this under its expiry", scope="lab.alpha",
                      retain_until=LATE)
        calls = []

        def delayed_receipt(proof):
            calls.append(proof["id"])
            self.time = LATE
            return {"type": "control", "channel": "security", "subject": "lab", "revision": "v1",
                    "environment": "test", "method": "negative", "coverage": "one scoped lookup", "outcome": "FAIL"}

        recalled = self.run_case("recall", {}, "limited", access=ALPHA, receipts=delayed_receipt)
        self.assertEqual((recalled["result"]["status"], calls), ("FOUND", []))
        observed = self.run_case("assess", {
            "scope": "lab.alpha", "revision": "v1", "as_of": TODAY,
            "checks": [{"channel": "security", "subject": "lab", "observation_ref": "limited"}],
        }, "limited", access=ALPHA, receipts=delayed_receipt)
        self.assertEqual(calls, ["limited"])
        self.assertEqual((observed["result"]["reason"], observed["sources"]), ("source_changed_during_operation", []))


ACTOR = "11111111-1111-4111-8111-111111111111"
TENANT = "22222222-2222-4222-8222-222222222222"
LEAD = "33333333-3333-4333-8333-333333333333"
PLAN = "44444444-4444-4444-8444-444444444444"
DOCUMENT = "55555555-5555-4555-8555-555555555555"
CORRELATION = "66666666-6666-4666-8666-666666666666"
RECEIPT = "77777777-7777-4777-8777-777777777777"
INTENT = StagedDraft(ACTOR, TENANT, "prospect", LEAD, "test", PLAN, 2, "c" * 64, "native.apply.7")


def envelope(data):
    return {"state": "available", "source_kind": "CANONICAL_PLATFORM", "observedAt": TODAY,
            "correlationId": CORRELATION, "data": data}


class ScopedCoreFixture:
    """A synthetic native-contract port with the same compare-and-set state boundary."""

    def __init__(self):
        self.tools_available = frozenset({CORE_READ_TOOL, CORE_ACTION_TOOL})
        self.admissions = 0
        self.effects = 0
        self.calls = []
        self.receipt = None
        self.deny_after = 100
        self.timeout = None
        self.scope_id = LEAD
        self.expiry = LATE
        self.plan_operation = CORE_PLAN_OPERATION

    def tools(self):
        return self.tools_available

    def admit(self, intent):
        self.admissions += 1
        if intent != INTENT or intent.scope_id != self.scope_id or self.admissions > self.deny_after:
            return None
        return Admission(intent.fingerprint(), "A3", EARLY, self.expiry, True, True, False, False, 1, 0)

    def invoke(self, tool, args):
        self.calls.append(tool)
        if tool == CORE_READ_TOOL:
            assert args == {"query": {"name": "get_action", "plan": {"id": PLAN}}}
            applied = self.effects == 1
            return envelope({"kind": "prepared_action", "operation": self.plan_operation,
                             "plan": {"id": PLAN, "version": 3 if applied else 2},
                             "state": "COMMITTED" if applied else "STAGED", "risk": "internal",
                             "target": {"kind": "document", "id": DOCUMENT if applied else PLAN},
                             "expiresAt": self.expiry, "previewDigest": "c" * 64,
                             "expectedVersion": 1 if applied else None,
                             "requiredConfirmation": "explicit_internal_action"})
        assert tool == CORE_ACTION_TOOL and self.effects == 0
        assert args == {"action": {"kind": CORE_OPERATION, "mode": "from_stage", "planId": PLAN,
                                   "expectedPlanVersion": 2}, "idempotencyKey": "native.apply.7"}
        if self.timeout == "before":
            raise TimeoutError
        self.effects += 1
        self.receipt = envelope({"kind": "receipt", "receipt": {
            "receiptId": RECEIPT, "operation": CORE_OPERATION, "state": "SAVED", "committedAt": TODAY,
            "resource": {"id": DOCUMENT, "version": 1}}})
        if self.timeout == "after":
            raise TimeoutError
        return self.receipt


class RuntimeTests(FixtureStore):
    def test_cognitive_cycle_keeps_analysis_and_authority_separate(self):
        self.register("contract", kind="procedural")
        self.register("outcome", value="accepted")
        observed = self.run_case("recall", {}, "contract", "outcome")
        self.assertEqual(observed["result"]["status"], "FOUND")
        choice = self.run_case("reason", {"problem": "Prepare an internal draft", "objective": "Record an observed result",
                                          "alternatives": [{"id": "reuse", "label": "Use staged draft",
                                                            "evidence": ["contract", "outcome"]}]},
                               "contract", "outcome")
        prep = self.run_case("prepare", {"objective": "Use the staged draft", "operation": CORE_OPERATION,
                                         "required": ["contract", "outcome"]}, "contract", "outcome")
        self.assertEqual(choice["result"]["recommendation"], "reuse")
        self.assertEqual(prep["result"]["status"], "OWNER_AUTHORIZATION_REQUIRED")
        check = {"type": "control", "channel": "security", "subject": "draft", "revision": "v1",
                 "environment": "test", "method": "scoped fixture", "coverage": "one staged draft", "outcome": "PASS"}
        guard = self.run_case("assess", {"scope": "public", "revision": "v1", "as_of": TODAY,
                                       "checks": [{"channel": "security", "subject": "draft",
                                                   "observation_ref": "outcome"}]},
                              "outcome", receipts=lambda _: check)
        self.assertEqual(guard["result"]["status"], "SCOPED_CLEAR")
        provider = ScopedCoreFixture()
        received = execute_staged_draft(INTENT, provider, clock=lambda: TODAY)
        self.assertEqual(received["state"], "VERIFIED")
        self.assertEqual(received["receipt"]["id"], RECEIPT)
        self.assertEqual(provider.effects, 1)
        reused = execute_staged_draft(INTENT, provider, find_receipt=lambda key: provider.receipt, clock=lambda: TODAY)
        self.assertEqual(reused["receipt_status"], "RECONCILED")
        self.assertEqual(provider.calls.count(CORE_ACTION_TOOL), 1)
        self.assertEqual(reused["receipt"], received["receipt"])
        mismatched = deepcopy(provider.receipt)
        mismatched["data"]["receipt"]["resource"]["id"] = TENANT
        replay = execute_staged_draft(INTENT, provider, resume=True, find_receipt=lambda key: mismatched, clock=lambda: TODAY)
        self.assertEqual((replay["state"], replay["receipt_status"], replay["receipt"]), ("VERIFIED", "MISMATCH", None))
        self.register("test-run", kind="experimental", scope="lab.alpha", note="Owner fixture applied exactly one draft.")
        candidate = {"id": "lesson", "kind": "lesson", "subject": "core", "statement": "Verify the committed plan.",
                     "context": "lab-local", "transfer_when": ["same-Core-contract"], "sources": ["test-run"],
                     "expires_at": LATE}
        evidence = self.run_case("learn", {"operation": "propose", "scope": "lab.alpha", "as_of": TODAY,
                                            "candidate": candidate}, "test-run", access=ALPHA)
        self.assertEqual(evidence["effects"], "none")
        self.assertIn("candidate", evidence["result"])

    def test_timeout_preserves_core_commit_without_inventing_receipt(self):
        provider = ScopedCoreFixture()
        provider.timeout = "after"
        recovered = execute_staged_draft(INTENT, provider, clock=lambda: TODAY)
        self.assertEqual((recovered["state"], recovered["receipt_status"]), ("VERIFIED", "UNAVAILABLE"))
        self.assertEqual(recovered["resource"]["id"], DOCUMENT)
        follow = execute_staged_draft(INTENT, provider, resume=True, clock=lambda: TODAY)
        self.assertEqual((follow["state"], follow["dispatch"]), ("VERIFIED", "none"))
        self.assertEqual(provider.calls.count(CORE_ACTION_TOOL), 1)

    def test_uncertain_dispatch_only_reconciles_on_explicit_resume(self):
        provider = ScopedCoreFixture()
        provider.timeout = "before"
        first = execute_staged_draft(INTENT, provider, clock=lambda: TODAY)
        self.assertEqual(first["state"], "RECONCILE_REQUIRED")
        later = execute_staged_draft(INTENT, provider, resume=True, clock=lambda: TODAY)
        self.assertEqual(later["state"], "RECONCILE_REQUIRED")
        self.assertEqual(provider.calls.count(CORE_ACTION_TOOL), 1)
        self.assertEqual(provider.effects, 0)

    def test_unauthorized_actor_revoked_or_mismatched_plan_never_dispatches(self):
        provider = ScopedCoreFixture()
        provider.deny_after = 1
        result = execute_staged_draft(INTENT, provider, clock=lambda: TODAY)
        self.assertEqual((result["state"], provider.calls), ("UNAVAILABLE", [CORE_READ_TOOL]))
        for replacement in (replace(INTENT, actor=TENANT), replace(INTENT, scope_id=TENANT),
                            replace(INTENT, apply_key="modified"), replace(INTENT, plan_version=3)):
            provider = ScopedCoreFixture()
            self.assertEqual(execute_staged_draft(replacement, provider, clock=lambda: TODAY)["state"], "UNAVAILABLE")
            self.assertEqual(provider.calls, [])
        provider = ScopedCoreFixture()
        provider.plan_operation = CORE_OPERATION
        self.assertEqual(execute_staged_draft(INTENT, provider, clock=lambda: TODAY)["state"], "UNAVAILABLE")
        self.assertEqual(provider.calls, [CORE_READ_TOOL])


if __name__ == "__main__":
    unittest.main()
