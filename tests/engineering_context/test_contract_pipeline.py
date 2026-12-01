import hashlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from collections import UserDict
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from automation.engineering_context.canonical import canonical_json, stable_hash
from automation.engineering_context.cli import _load_compiled, cmd_context, main
from automation.engineering_context.conformance import project_conformance
from automation.engineering_context.context_solver import ContextBudget, solve_context, build_repo_route
from automation.engineering_context.discovery import search
from automation.engineering_context.handbook_compile import compile_handbook, check_compiled_fresh
from automation.engineering_context.handbook_source import AgentContextError, extract_agent_context
from automation.engineering_context.planning_ir import PlanningIR, VerificationRequirement, new_planning_ir, validate_planning_ir, capsule_delta, planning_ir_from_dict
from automation.engineering_context.repo_profile import profile_repo
from automation.engineering_context.task_descriptor import TaskDescriptor, describe_task, merge_agent_resolution

ROOT = Path(__file__).resolve().parents[2]
COMPILED = ROOT / "machine-readable" / "compiled"


def load_compiled(phase="planning"):
    view = json.loads((COMPILED / f"{phase}.json").read_text(encoding="utf-8"))
    routing = json.loads((COMPILED / "routing.json").read_text(encoding="utf-8"))
    return {"units": view["units"], "routing": routing}


def source_doc(source_id, units, prose="Canonical prose"):
    return f'''---\nid: {source_id}\n---\n\n# X\n\n{prose}\n\n```json agent-context\n{json.dumps({"units": units}, indent=2)}\n```\n'''


def unit(uid, covers=(), activate_when=(), *, activate_all=(), phase=("planning",), force=None, priority=50, kind="decision-question"):
    data = {"id": uid, "type": kind, "text": f"{uid} text", "source": "std-test", "covers": list(covers), "activate_when": list(activate_when), "phase": list(phase), "priority": priority}
    if activate_all:
        data["activate_all"] = list(activate_all)
    if force:
        data["force"] = force
    return data


def compiled_unit(raw, tokens=20):
    return {**raw, "sources": [raw.get("source", "std-test")], "estimated_tokens": tokens}


class PipelineContractTests(unittest.TestCase):
    def test_agent_tooling_context_routes_trust_boundary_in_each_phase(self):
        profile = {"detected": {"capabilities": {}}}
        tasks = (
            ("Evaluate ECC for our coding workflow", ()),
            ("Revisa los hooks de Codex y el servidor MCP", ()),
            ("Review execution settings", (".codex/config.toml",)),
            ("Review execution settings", (".claude/hooks/check.js",)),
            ("Review execution settings", (".mcp.json",)),
            ("Review execution settings", (".agents/skills/review/SKILL.md",)),
            ("Review execution settings", (".claude/settings.json",)),
            ("Review execution settings", (".codex-plugin/plugin.json",)),
            ("Review execution settings", ("apps/web/.mcp.json",)),
            ("Review execution settings", (".\\.codex\\config.toml",)),
            ("Install a Claude Code plugin", ()),
            ("Install a plugin in Codex", ()),
            ("Instala un plugin en Codex", ()),
            ("Update hook configuration", ("hooks/codex-hooks.json",)),
            ("Repair session bootstrap", ("scripts/hooks/session-start-bootstrap.js",)),
            ("Repair plugin bootstrap", ("scripts/hooks/plugin-hook-bootstrap.js",)),
        )
        for task, changed in tasks:
            with self.subTest(task=task, changed=changed):
                descriptor = describe_task(task, profile, changed)
                self.assertIn("agent-tooling-change", descriptor.archetypes)
                self.assertIn("agent-execution", descriptor.risks)
                for phase in ("planning", "implementation", "verification"):
                    capsule = solve_context(load_compiled(phase), descriptor, phase)
                    self.assertIn("agent-tools-review-execution-boundary", {u["id"] for u in capsule.units})
                    self.assertIn("agent-execution", capsule.covered)
                    self.assertLess(capsule.estimated_tokens, 600)

    def test_learning_routes_reviewed_promotion_not_global_observation(self):
        for task, changed in (
            ("Configurar aprendizaje continuo y memoria del agente", ()),
            ("Update Codex memory", ()),
            ("Actualiza la memoria de Codex", ()),
            ("Persist learned rules for the coding agent", ()),
            ("Review the learner", (".claude/skills/continuous-learning-v2/SKILL.md",)),
            ("Review observed rules", (".claude/homunculus/instincts/personal/review.yaml",)),
            ("Review observed rules", (".local/share/ecc-homunculus/instincts/personal/review.yaml",)),
            ("Review observed rules", ("custom/data/ecc-homunculus/instincts/personal/review.yaml",)),
            ("Review the observer", ("skills/continuous-learning-v2/agents/observer-loop.sh",)),
        ):
            with self.subTest(task=task, changed=changed):
                descriptor = describe_task(task, {"detected": {"capabilities": {}}}, changed)
                self.assertIn("agent-learning-change", descriptor.archetypes)
                for phase in ("planning", "implementation", "verification"):
                    capsule = solve_context(load_compiled(phase), descriptor, phase)
                    ids = {u["id"] for u in capsule.units}
                    self.assertIn("agent-learning-reviewed-promotion", ids)
                    self.assertIn("learned-authority", capsule.covered)
                    self.assertLess(capsule.estimated_tokens, 600)

    def test_agent_guidance_does_not_pollute_unrelated_context(self):
        for task, changed in (
            ("Fix React hooks in the settings page", ("src/hooks/useForm.ts",)),
            ("Repair the payment webhook", ("src/webhooks/payment.ts",)),
            ("Diagnose a server memory leak", ("src/cache.ts",)),
            ("Correct a typo in the handbook", ("README.md",)),
            ("Add ECC support to the cryptography backend", ("src/crypto/ecc.py",)),
            ("Tune the continuous learning rate of an online recommender", ("src/learner.py",)),
            ("Fix React hooks in Codex dashboard", ("src/hooks/useForm.ts",)),
            ("Diagnose a memory leak in Codex dashboard", ("src/cache.ts",)),
        ):
            with self.subTest(task=task):
                descriptor = describe_task(task, {"detected": {"capabilities": {}}}, changed)
                self.assertNotIn("agent-tooling-change", descriptor.archetypes)
                self.assertNotIn("agent-learning-change", descriptor.archetypes)
                for phase in ("planning", "implementation", "verification"):
                    ids = {u["id"] for u in solve_context(load_compiled(phase), descriptor, phase).units}
                    self.assertNotIn("agent-tools-review-execution-boundary", ids)
                    self.assertNotIn("agent-learning-reviewed-promotion", ids)

    def test_cli_json_remains_readable_through_legacy_pipes(self):
        query = "Política — 日本語"
        command = [sys.executable, "-B", "-m", "automation.engineering_context",
                   "search", "--root", str(ROOT), "--query", query]
        for options in ([], ["--pretty"]):
            with self.subTest(options=options):
                emit = [*command, *options]
                utf8 = subprocess.run(emit, cwd=ROOT, capture_output=True,
                                      env={**os.environ, "PYTHONIOENCODING": "utf-8"})
                legacy = subprocess.run(emit, cwd=ROOT, capture_output=True,
                                        env={**os.environ, "PYTHONIOENCODING": "cp1252"})
                self.assertEqual(utf8.returncode, 0, utf8.stderr)
                self.assertEqual(legacy.returncode, 0, legacy.stderr)
                self.assertEqual(json.loads(legacy.stdout), json.loads(utf8.stdout))
                self.assertEqual(json.loads(legacy.stdout)["query"], query)
                self.assertTrue(legacy.stdout.isascii())
                self.assertIn(query.encode("utf-8"), utf8.stdout)

    def test_canonical_json_and_hash_are_order_stable(self):
        self.assertEqual(canonical_json({"b": 2, "a": 1}), '{"a":1,"b":2}\n')
        self.assertEqual(stable_hash({"a":1,"b":2}), stable_hash({"b":2,"a":1}))

    def test_source_parser_ignores_free_prose(self):
        self.assertEqual(extract_agent_context("# prose only", "x.md"), [])

    def test_agent_context_preserves_unicode_separators_inside_json_strings(self):
        for separator in ("\u0085", "\u2028", "\u2029"):
            record = unit("fixture")
            record["text"] = f"First{separator}second"
            escaped = source_doc("std-test", [record])
            literal = escaped.replace(f"\\u{ord(separator):04x}", separator)
            self.assertNotEqual(escaped, literal)
            for ending in ("\n", "\r\n", "\r"):
                with self.subTest(separator=ord(separator), ending=repr(ending)):
                    expected = extract_agent_context(escaped.replace("\n", ending), "fixture.md")
                    actual = extract_agent_context(literal.replace("\n", ending), "fixture.md")
                    self.assertEqual(actual, expected)
                    self.assertEqual(actual[0].text, record["text"])

    def test_source_parser_rejects_source_mismatch(self):
        bad = unit("u")
        bad["source"] = "wrong"
        with self.assertRaises(AgentContextError):
            extract_agent_context(source_doc("std-test", [bad]), "x.md")

    def test_source_parser_rejects_non_string_type_and_force(self):
        bad_type = unit("bad-type"); bad_type["type"] = ["constraint"]
        with self.assertRaises(AgentContextError):
            extract_agent_context(source_doc("std-test", [bad_type]), "bad-type.md")
        bad_force = unit("bad-force"); bad_force["force"] = ["must"]
        with self.assertRaises(AgentContextError):
            extract_agent_context(source_doc("std-test", [bad_force]), "bad-force.md")

    def test_agent_context_rejects_duplicate_object_members(self):
        doc = source_doc("std-test", [unit("sample", covers=("risk", "risk"), force="must")])
        for original, replacement, member in (
            ('"units": [', '"units": [], "units": [', "units"),
            ('"force": "must"', '"force": "may", "force": "must"', "force"),
            ('"priority": 50', r'"priority": 50, "prior\u0069ty": 50', "priority"),
            ('"units": [', '"extra": {"note": 1, "note": 2}, "units": [', "note"),
        ):
            with self.subTest(member=member):
                with self.assertRaisesRegex(AgentContextError, rf"source\.md: duplicate agent-context JSON member '{member}'"):
                    extract_agent_context(doc.replace(original, replacement), "source.md")

        valid = doc.replace('"units": [', '"extra": {"note": 1, "Note": 2}, "units": [')
        parsed = extract_agent_context(valid, "source.md")
        self.assertEqual(parsed[0].covers, ("risk", "risk"))

    def test_agent_context_rejects_non_json_number_literals(self):
        doc = source_doc("std-test", [unit("sample")])
        for literal in ("NaN", "Infinity", "-Infinity"):
            with self.subTest(literal=literal):
                bad = doc.replace('"units": [', f'"fixture": {{"elapsed": {literal}}}, "units": [')
                with self.assertRaisesRegex(
                    AgentContextError, rf"source\.md: invalid agent-context JSON number {literal!r}",
                ):
                    extract_agent_context(bad, "source.md")

        valid = doc.replace('"units": [', '"fixture": [1.25, "NaN", "Infinity", "-Infinity", null], "units": [')
        self.assertEqual(extract_agent_context(valid, "source.md"), extract_agent_context(doc, "source.md"))

    def test_source_parser_rejects_whitespace_only_unit_ids(self):
        for uid in ("  ", "\t\u00a0\u202f"):
            record = {**unit("fixture"), "id": uid, "type": "verification"}
            with self.subTest(uid=repr(uid)):
                with self.assertRaisesRegex(AgentContextError, "unit id must contain a non-whitespace character"):
                    extract_agent_context(source_doc("std-test", [record]), "fixture.md")

        for uid in ("review-é", "  review-é  "):
            record = {**unit("fixture"), "id": uid, "type": "verification"}
            parsed = extract_agent_context(source_doc("std-test", [record]), "fixture.md")
            self.assertEqual(parsed[0].id, uid)

    def test_source_parser_rejects_boolean_priority(self):
        for value in (False, True):
            with self.subTest(value=value):
                with self.assertRaisesRegex(AgentContextError, "priority must be integer from 0 to 100"):
                    extract_agent_context(source_doc("std-test", [unit("sample", priority=value)]), "priority.md")
        for value in (0, 50, 100):
            with self.subTest(value=value):
                parsed = extract_agent_context(source_doc("std-test", [unit("sample", priority=value)]), "priority.md")
                self.assertEqual(parsed[0].priority, value)

    def test_compiler_is_byte_stable_and_prose_only_change_does_not_invalidate_contract(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td); (root/"standards").mkdir(); out=root/"compiled"
            u=unit("u", ("compatibility",), ("risk:compatibility",))
            path=root/"standards/x.md"; path.write_text(source_doc("std-test", [u], "first prose"))
            compile_handbook(root,out); before={p.name:p.read_bytes() for p in out.iterdir()}
            second=compile_handbook(root,out)
            self.assertEqual(second.changed_files, ())
            path.write_text(source_doc("std-test", [u], "editorial prose changed"))
            third=compile_handbook(root,out); after={p.name:p.read_bytes() for p in out.iterdir()}
            self.assertEqual(third.changed_files, ())
            self.assertEqual(before, after)
            self.assertEqual(check_compiled_fresh(root,out), [])

    def test_compiler_excludes_only_selected_root_compiled_output_subtree(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "machine-readable/compiled-backup/source"
            source = root / "machine-readable/compiled-backup/Source.MD"
            source.parent.mkdir(parents=True)
            source.write_text(source_doc("std-test", [unit("actual-source")]), encoding="utf-8")
            output = root / "machine-readable/compiled"

            compile_handbook(root, output)
            marker = output / "Excluded.md"
            marker.write_text(source_doc("std-test", [unit("generated-marker")]), encoding="utf-8")

            self.assertEqual(compile_handbook(root, output).changed_files, ())
            self.assertEqual(check_compiled_fresh(root, output), [])
            view = json.loads((output / "planning.json").read_bytes())
            self.assertEqual([row["id"] for row in view["units"]], ["actual-source"])

    def test_compiler_reads_markdown_inside_markdown_suffixed_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / "patterns/chapters.md/Source.MD"
            source.parent.mkdir(parents=True)
            source.write_text(source_doc("std-test", [unit("from-child")]), encoding="utf-8")
            (root / "patterns/empty.MD").mkdir()
            output = root / "machine-readable/compiled"

            compile_handbook(root, output)

            self.assertEqual(check_compiled_fresh(root, output), [])
            manifest = json.loads((output / "manifest.json").read_bytes())
            self.assertEqual(manifest["sources"]["std-test"]["path"], "patterns/chapters.md/Source.MD")
            view = json.loads((output / "planning.json").read_bytes())
            self.assertEqual([record["id"] for record in view["units"]], ["from-child"])

    def test_compiler_repairs_an_older_planning_phase_without_reusing_it(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = root / "standards/test.md"
            source.parent.mkdir()
            output = root / "machine-readable/compiled"
            planning = output / "planning.json"
            record = unit("sample")
            source.write_text(source_doc("std-test", [record]), encoding="utf-8")
            compile_handbook(root, output)
            older_phase = planning.read_bytes()
            record["text"] = "Current source wording"
            source.write_text(source_doc("std-test", [record]), encoding="utf-8")
            compile_handbook(root, output)
            expected = {path.name: path.read_bytes() for path in output.iterdir()}
            self.assertEqual(compile_handbook(root, output).skipped_sources, ("std-test",))

            planning.write_bytes(older_phase)
            self.assertTrue(check_compiled_fresh(root, output))
            repaired = compile_handbook(root, output)
            self.assertEqual(repaired.changed_files, ("planning.json",))
            self.assertEqual(repaired.skipped_sources, ())
            self.assertEqual({path.name: path.read_bytes() for path in output.iterdir()}, expected)
            self.assertEqual(check_compiled_fresh(root, output), [])

            malformed = json.loads(planning.read_bytes())
            malformed["units"][0]["text"] = "Incomplete Unicode scalar " + chr(0xD800)
            planning.write_text(json.dumps(malformed), encoding="utf-8")
            repaired = compile_handbook(root, output)
            self.assertEqual(repaired.changed_files, ("planning.json",))
            self.assertEqual({path.name: path.read_bytes() for path in output.iterdir()}, expected)

            manifest = output / "manifest.json"
            legacy = json.loads(manifest.read_bytes())
            legacy.pop("artifact_hashes")
            manifest.write_text(canonical_json(legacy), encoding="utf-8")
            planning.write_bytes(older_phase)
            regenerated = compile_handbook(root, output)
            self.assertEqual(regenerated.skipped_sources, ())
            self.assertEqual({path.name: path.read_bytes() for path in output.iterdir()}, expected)
            self.assertEqual(compile_handbook(root, output).skipped_sources, ("std-test",))

    def test_compiler_uses_canonical_units_even_with_a_self_consistent_cached_phase(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "standards" / "cache.md"
            source.parent.mkdir()
            output = root / "machine-readable" / "compiled"
            current = unit("required-review")
            current["force"] = "must"
            current["text"] = "Current source requires the synthetic receipt."
            source.write_text(source_doc("std-test", [current, unit("second-unit")]), encoding="utf-8")
            compile_handbook(root, output)
            expected = {path.name: path.read_bytes() for path in output.iterdir()}
            manifest_path = output / "manifest.json"
            planning_path = output / "planning.json"

            for drift in ("cached-record", "partial-unit-ids", "null-source-entry"):
                with self.subTest(drift=drift):
                    manifest = json.loads(manifest_path.read_bytes())
                    if drift == "cached-record":
                        planning = json.loads(planning_path.read_bytes())
                        planning["units"][0]["force"] = "may"
                        planning_path.write_text(canonical_json(planning), encoding="utf-8", newline="\n")
                        manifest["artifact_hashes"]["planning.json"] = stable_hash(planning)
                    elif drift == "partial-unit-ids":
                        manifest["sources"]["std-test"]["unit_ids"] = ["second-unit"]
                    else:
                        manifest["sources"]["std-test"] = None
                    manifest_path.write_text(canonical_json(manifest), encoding="utf-8", newline="\n")
                    self.assertEqual(compile_handbook(root, output).skipped_sources, ())
                    self.assertEqual({path.name: path.read_bytes() for path in output.iterdir()}, expected)
                    self.assertEqual(check_compiled_fresh(root, output), [])
            self.assertEqual(compile_handbook(root, output).skipped_sources, ("std-test",))

    def test_compiler_rebuilds_advisory_cache_after_decoder_error(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "standards" / "cache.md"
            source.parent.mkdir()
            source.write_text(source_doc("std-test", [unit("cache-unit")]), encoding="utf-8")
            output = root / "machine-readable" / "compiled"
            compile_handbook(root, output)
            expected = {path.name: path.read_bytes() for path in output.iterdir()}

            def decode(text):
                if '"synthetic_decoder_failure"' in text:
                    raise decoder_error("synthetic cached value rejection")
                return json.loads(text)

            decoder = SimpleNamespace(loads=decode, JSONDecodeError=json.JSONDecodeError)
            for decoder_error in (ValueError, RecursionError):
                for filename in ("manifest.json", "planning.json"):
                    with self.subTest(filename=filename, decoder_error=decoder_error.__name__):
                        target = output / filename
                        cache = json.loads(target.read_bytes())
                        cache["synthetic_decoder_failure"] = True
                        target.write_text(json.dumps(cache), encoding="utf-8")
                        with mock.patch("automation.engineering_context.handbook_compile.json", decoder):
                            repaired = compile_handbook(root, output)
                        self.assertEqual(repaired.changed_files, (filename,))
                        self.assertEqual({path.name: path.read_bytes() for path in output.iterdir()}, expected)
                        self.assertEqual(check_compiled_fresh(root, output), [])

    def test_compiler_checks_phase_prerequisites_before_replacing_outputs(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            path = root / "standards/example.md"
            path.parent.mkdir()
            output = root / "machine-readable/compiled"
            dependent = unit("phase-dependent", phase=("planning", "verification"))
            dependent["requires"] = ["phase-prerequisite"]
            prerequisite = unit("phase-prerequisite", phase=())
            path.write_text(source_doc("std-test", [dependent, prerequisite]), encoding="utf-8")
            compile_handbook(root, output)
            previous = {item.name: item.read_bytes() for item in output.iterdir()}

            for dependent_phases, prerequisite_phases, missing in (
                (["planning", "verification"], ["verification"], "planning"),
                (None, ["planning"], "implementation, verification"),
            ):
                with self.subTest(dependent_phases=dependent_phases, prerequisite_phases=prerequisite_phases):
                    narrowed = {**dependent, "phase": dependent_phases}
                    if dependent_phases is None:
                        narrowed.pop("phase")
                    target = {**prerequisite, "phase": prerequisite_phases}
                    path.write_text(source_doc("std-test", [narrowed, target]), encoding="utf-8")
                    with self.assertRaisesRegex(
                        AgentContextError,
                        f"unit phase-dependent requires phase-prerequisite, unavailable in phases: {missing}",
                    ):
                        compile_handbook(root, output)
                    self.assertEqual({item.name: item.read_bytes() for item in output.iterdir()}, previous)

    def test_compiler_rejects_duplicate_source_ids(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td); (root/"standards").mkdir()
            (root/"standards/a.md").write_text(source_doc("std-test", [unit("a")]))
            (root/"standards/b.md").write_text(source_doc("std-test", [unit("b")]))
            with self.assertRaises(AgentContextError):
                compile_handbook(root, root/"compiled")

    def test_catalog_disables_inactive_context_even_with_warm_outputs(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = root / "standards/x.md"
            source.parent.mkdir()
            catalog = root / "machine-readable/catalog.yaml"
            catalog.parent.mkdir()
            output = catalog.parent / "compiled"
            markdown = source_doc("std-test", [unit("u", activate_when=("risk:compatibility",))]).replace(
                "id: std-test\n", "id: std-test\nkind: standard\nstatus: active\n", 1
            )
            catalog_source = (
                "documents:\n  - id: std-test\n    kind: standard\n"
                "    path: standards/x.md\n    status: active\n    applies_to: [handbook]\n"
            )
            source.write_text(markdown, encoding="utf-8")
            catalog.write_text(catalog_source, encoding="utf-8")
            compile_handbook(root, output)
            active = json.loads((output / "planning.json").read_bytes())
            self.assertEqual([item["id"] for item in active["units"]], ["u"])
            self.assertEqual(json.loads((output / "routing.json").read_bytes()), {"risk:compatibility": ["u"]})

            source.write_text(markdown.replace("status: active", "status: superseded"), encoding="utf-8")
            with self.assertRaisesRegex(AgentContextError, "context source/catalog status mismatch"):
                compile_handbook(root, output)
            catalog.write_text(catalog_source.replace("status: active", "status: superseded"), encoding="utf-8")
            compile_handbook(root, output)
            self.assertEqual(json.loads((output / "planning.json").read_bytes())["units"], [])
            self.assertEqual(json.loads((output / "manifest.json").read_bytes())["sources"], {})
            self.assertEqual(json.loads((output / "routing.json").read_bytes()), {})
            index = json.loads((output / "discovery.json").read_bytes())
            self.assertEqual(search(index, "std-test"), [])
            self.assertEqual([item["id"] for item in search(index, "std-test", historical=True)], ["std-test"])
            self.assertFalse(any(edge["type"] == "projects" for edge in index["edges"]))

    def test_catalog_rejects_uncataloged_context_source(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = root / "standards/x.md"
            source.parent.mkdir()
            source.write_text(source_doc("std-test", [unit("u")]), encoding="utf-8")
            catalog = root / "machine-readable/catalog.yaml"
            catalog.parent.mkdir()
            catalog.write_text("documents:\n", encoding="utf-8")
            with self.assertRaisesRegex(AgentContextError, "not a governed catalog entry"):
                compile_handbook(root, catalog.parent / "compiled")

            catalog.unlink()
            (catalog.parent / "discovery").mkdir()
            with self.assertRaisesRegex(AgentContextError, "missing catalog for Handbook discovery"):
                compile_handbook(root, catalog.parent / "compiled")

    def test_profile_test_evidence_uses_directory_ancestry(self):
        cases = (
            ("tests", False),
            ("guide/examples/tests", False),
            ("e2e/checkout.spec.js", True),
            ("src/tests/receipt_check.py", True),
            ("guide/test/example.md", False),
        )
        for marker, expected in cases:
            with self.subTest(marker=marker), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                item = root / marker
                item.parent.mkdir(parents=True, exist_ok=True)
                item.write_text("fixture", encoding="utf-8")
                self.assertEqual(profile_repo(root)["detected"]["verification"]["tests"], expected)

    def test_profile_migration_hints_require_directories(self):
        for hint in ("supabase/migrations", "migrations", "prisma/migrations"):
            with self.subTest(hint=hint), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                marker = root / hint
                marker.parent.mkdir(parents=True, exist_ok=True)
                marker.write_bytes(b"Local design note")
                profile = profile_repo(root)
                self.assertFalse(profile["detected"]["capabilities"]["persistence"])
                self.assertFalse(describe_task("update record", profile).state["durable_change"])

                marker.unlink()
                marker.mkdir()
                profile = profile_repo(root)
                self.assertTrue(profile["detected"]["capabilities"]["persistence"])
                self.assertTrue(describe_task("update record", profile).state["durable_change"])

    def test_profile_detects_direct_github_workflow_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            workflow_dir = root / ".github" / "workflows"
            nested_dir = workflow_dir / "examples"
            nested_dir.mkdir(parents=True)
            (workflow_dir / "README.md").write_text("# Local notes", encoding="utf-8")
            (nested_dir / "sample.yaml").write_text("name: example\n", encoding="utf-8")
            self.assertFalse(profile_repo(root)["detected"]["delivery"]["ci"])

            (workflow_dir / "build.yml").write_text("name: local file hint\n", encoding="utf-8")
            self.assertTrue(profile_repo(root)["detected"]["delivery"]["ci"])

    def test_profile_fingerprints_root_pyproject_without_inferring_a_manager(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            pyproject = root / "pyproject.toml"
            pyproject.write_bytes(b'[build-system]\nrequires = ["wheel"]\n')
            before = profile_repo(root)
            pyproject.write_bytes(b'[build-system]\nrequires = ["setuptools"]\n')
            after = profile_repo(root, before)
            self.assertEqual(before["detected"], after["detected"])
            self.assertIsNone(after["detected"]["package_manager"])
            self.assertNotEqual(before["profile_hash"], after["profile_hash"])
            self.assertEqual(set(after["meta"]["segment_hashes"]) - set(after["meta"]["reused_segments"]), {"runtime"})
            self.assertIn("runtime", profile_repo(root, after)["meta"]["reused_segments"])

            with mock.patch("automation.engineering_context.repo_profile._file_sha256", side_effect=PermissionError):
                unreadable = profile_repo(root, after)
                still_unreadable = profile_repo(root, unreadable)
            self.assertNotIn("runtime", unreadable["meta"]["reused_segments"])
            self.assertNotIn("runtime", still_unreadable["meta"]["reused_segments"])
            self.assertIn("pyproject.toml", unreadable["detected"]["landmarks"]["dependency-manifest"])

    def test_profile_lists_root_lockfiles_only_for_distinct_package_managers(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ("package-lock.json", "npm-shrinkwrap.json"):
                (root / name).touch()
            previous = profile_repo(root)
            self.assertNotIn("package_manager_lockfiles", previous["meta"])

            (root / "bun.lock").touch()
            mixed = profile_repo(root, previous)
            self.assertEqual(mixed["detected"]["package_manager"], "npm")
            self.assertEqual(
                mixed["meta"]["package_manager_lockfiles"],
                ["npm-shrinkwrap.json", "package-lock.json", "bun.lock"],
            )
            (root / "bun.lock").unlink()
            self.assertNotIn("package_manager_lockfiles", profile_repo(root, mixed)["meta"])

    def test_profile_recognizes_root_npm_shrinkwrap_and_hashes_its_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            shrinkwrap = root / "npm-shrinkwrap.json"
            shrinkwrap.write_bytes(b'{"lockfileVersion":3}\n')
            first = profile_repo(root)
            self.assertEqual(first["detected"]["package_manager"], "npm")

            shrinkwrap.write_bytes(b'{"lockfileVersion":3}\r\n')
            second = profile_repo(root, first)
            self.assertNotEqual(first["meta"]["segment_hashes"]["runtime"], second["meta"]["segment_hashes"]["runtime"])
            self.assertNotIn("runtime", second["meta"]["reused_segments"])

            (root / "yarn.lock").touch()
            self.assertEqual(profile_repo(root)["detected"]["package_manager"], "npm")
            (root / "pnpm-lock.yaml").touch()
            self.assertEqual(profile_repo(root)["detected"]["package_manager"], "pnpm")

    def test_profile_recognizes_bun_lockfiles_and_hashes_their_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            modern = root / "bun.lock"
            modern.mkdir()
            note = modern / "note.txt"
            note.write_bytes(b"one")
            first = profile_repo(root)
            note.write_bytes(b"two")
            self.assertIsNone(first["detected"]["package_manager"])
            self.assertEqual(profile_repo(root)["profile_hash"], first["profile_hash"])
            note.unlink()
            modern.rmdir()

            modern.write_bytes(b'{"lockfileVersion":1}\n')
            first = profile_repo(root)
            self.assertEqual(first["detected"]["package_manager"], "bun")
            modern.write_bytes(b'{"lockfileVersion":1}\n\n')
            second = profile_repo(root, first)
            self.assertNotIn("runtime", second["meta"]["reused_segments"])
            self.assertNotEqual(first["profile_hash"], second["profile_hash"])

            legacy = root / "bun.lockb"
            legacy.write_bytes(b"legacy fixture")
            self.assertEqual(profile_repo(root)["detected"]["package_manager"], "bun")
            modern.unlink()
            self.assertEqual(profile_repo(root)["detected"]["package_manager"], "bun")
            (root / "yarn.lock").touch()
            self.assertEqual(profile_repo(root)["detected"]["package_manager"], "yarn")

    def test_profile_reads_utf8_package_signature_and_hashes_original_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            package = root / "package.json"
            manifest = b'{"scripts":{"test":"node --version"},"dependencies":{"next-auth":"1.0.0"}}'
            package.write_bytes(manifest)
            plain = profile_repo(root)
            package.write_bytes(b"\xef\xbb\xbf" + manifest)
            signed = profile_repo(root)
            self.assertEqual(signed["detected"], plain["detected"])
            self.assertEqual(signed["detected"]["commands"], {"test": "node --version"})
            self.assertTrue(signed["detected"]["capabilities"]["auth"])
            for segment in ("runtime", "verification"):
                self.assertNotEqual(signed["meta"]["segment_hashes"][segment], plain["meta"]["segment_hashes"][segment])
            package.write_bytes(b"\xef\xbb")
            with self.assertRaises(UnicodeDecodeError):
                profile_repo(root)

    def test_package_metadata_and_both_segment_hashes_share_one_read(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            package = root / "package.json"
            data = b'\xef\xbb\xbf{"scripts":{"test":"first"},"dependencies":{"@auth/core":"1"}}\r\n'
            package.write_bytes(data)
            real_open = Path.open
            package_opens = []

            def observed_open(path, mode="r", *args, **kwargs):
                if path == package:
                    package_opens.append(mode)
                return real_open(path, mode, *args, **kwargs)

            with mock.patch.object(Path, "open", observed_open):
                profile = profile_repo(root)
            self.assertEqual(len(package_opens), 1)
            self.assertEqual(profile["detected"]["commands"], {"test": "first"})
            self.assertTrue(profile["detected"]["capabilities"]["auth"])
            expected = stable_hash([("package.json", hashlib.sha256(data).hexdigest())])
            for segment in ("runtime", "verification"):
                self.assertEqual(profile["meta"]["segment_hashes"][segment], expected)

    def test_package_dependency_values_report_advisory_input_problems(self):
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory)
            metadata = repo / "package.json"
            payload = {
                "scripts": {"test": "local-fixture"},
                "dependencies": {"@auth/core": False},
                "devDependencies": {"@auth/core": "", "fixture": "file:../fixture"},
            }
            metadata.write_text(json.dumps(payload), encoding="utf-8")
            before = profile_repo(repo)
            self.assertEqual(before["meta"]["input_problems"], ["package.json dependencies values must be strings"])
            self.assertTrue(before["detected"]["capabilities"]["auth"])
            self.assertEqual(before["detected"]["commands"], {"test": "local-fixture"})

            payload["dependencies"]["@auth/core"] = ""
            metadata.write_text(json.dumps(payload), encoding="utf-8")
            corrected = profile_repo(repo)
            self.assertNotIn("input_problems", corrected["meta"])
            self.assertEqual(corrected["detected"], before["detected"])

    def test_package_script_values_report_advisory_input_problem(self):
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory)
            package = repo / "package.json"
            payload = {"scripts": {"test": "listed command", "empty": "", "broken": None}}
            package.write_text(json.dumps(payload), encoding="utf-8")
            mixed = profile_repo(repo)
            self.assertEqual(mixed["meta"]["input_problems"], ["package.json scripts values must be strings"])
            self.assertEqual(mixed["detected"]["commands"], {"test": "listed command", "empty": ""})

            del payload["scripts"]["broken"]
            package.write_text(json.dumps(payload), encoding="utf-8")
            corrected = profile_repo(repo)
            self.assertNotIn("input_problems", corrected["meta"])
            self.assertEqual(corrected["detected"], mixed["detected"])
            self.assertNotEqual(corrected["profile_hash"], mixed["profile_hash"])

    def test_package_duplicate_script_members_report_ambiguous_hints(self):
        warning = "package.json repeats script declarations. Command hints may be ambiguous."
        cases = (
            (br'{"scripts":{"check":"first","ch\u0065ck":"second","build":"kept"}}',
             {"check": "second", "build": "kept"}, [warning]),
            (br'{"scripts":{"check":"first"},"scr\u0069pts":{"build":"second"}}',
             {"build": "second"}, [warning]),
            (b'{"scripts":{"check":"same","check":"same"}}',
             {"check": "same"}, [warning]),
            (b'{"scripts":{"check":"first","check":[]},"dependencies":{"fixture":null}}',
             {}, ["package.json dependencies values must be strings"]),
            (b'{"scripts":{"check":"first","check":[]}}',
             {}, ["package.json scripts values must be strings"]),
            (b'{"label":"a","label":"b","tool":{"scripts":1,"scripts":2},"scripts":{"check":"kept"}}',
             {"check": "kept"}, []),
        )
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory)
            package = repo / "package.json"
            for raw, commands, problems in cases:
                with self.subTest(raw=raw):
                    package.write_bytes(raw)
                    profile = profile_repo(repo)
                    self.assertEqual(profile["detected"]["commands"], commands)
                    self.assertEqual(profile["meta"].get("input_problems", []), problems)
                    observed = stable_hash([("package.json", hashlib.sha256(raw).hexdigest())])
                    for segment in ("runtime", "verification"):
                        self.assertEqual(profile["meta"]["segment_hashes"][segment], observed)
                    self.assertEqual(package.read_bytes(), raw)

    def test_profile_rejects_unpaired_unicode_in_package_script_names_and_values(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            metadata = root / "package.json"
            valid = br'{"scripts":{"test":"static \ud83d\udcda"},"unused":"\ud800"}'
            metadata.write_bytes(valid)
            profile = profile_repo(root)
            self.assertEqual(profile["detected"]["commands"], {"test": "static " + chr(0x1f4da)})
            expected = stable_hash([("package.json", hashlib.sha256(valid).hexdigest())])
            for segment in ("runtime", "verification"):
                self.assertEqual(profile["meta"]["segment_hashes"][segment], expected)

            for invalid in (
                br'{"scripts":{"test":"static \udfff"}}',
                br'{"scripts":{"test\ud800":"static"}}',
            ):
                with self.subTest(invalid=invalid):
                    metadata.write_bytes(invalid)
                    with self.assertRaisesRegex(ValueError, "package.json scripts contain an unpaired Unicode surrogate"):
                        profile_repo(root)

    def test_package_metadata_read_error_reports_advisory_problem(self):
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory).resolve()
            package = repo / "package.json"
            package.write_text('{"scripts":{"test":"fixture-only"}}', encoding="utf-8")
            (repo / "pnpm-lock.yaml").write_text("fixture lock", encoding="utf-8")
            prior = profile_repo(repo)
            real_read = Path.read_bytes

            def read_bytes(path):
                if path == package:
                    raise PermissionError("fixture package read failure")
                return real_read(path)

            with mock.patch.object(Path, "read_bytes", read_bytes):
                unavailable = profile_repo(repo, previous=prior)
                still_unavailable = profile_repo(repo, previous=unavailable)
            self.assertEqual(unavailable["meta"]["input_problems"], ["package.json could not be read"])
            self.assertEqual(unavailable["detected"]["commands"], {})
            self.assertEqual(unavailable["detected"]["package_manager"], "pnpm")
            self.assertNotIn("runtime", unavailable["meta"]["reused_segments"])
            self.assertNotIn("verification", unavailable["meta"]["reused_segments"])
            self.assertEqual(still_unavailable["profile_hash"], unavailable["profile_hash"])
            self.assertTrue({"runtime", "verification"}.isdisjoint(still_unavailable["meta"]["reused_segments"]))
            self.assertEqual(profile_repo(repo), prior)

    def test_profile_reports_directory_in_package_metadata_slot(self):
        with tempfile.TemporaryDirectory() as directory:
            repo = Path(directory)
            (repo / "bun.lock").write_text("test lockfile", encoding="utf-8")
            missing = profile_repo(repo)
            (repo / "package.json").mkdir()
            occupied = profile_repo(repo)
            self.assertEqual(occupied["meta"]["input_problems"], ["package.json must be a regular file"])
            self.assertEqual(occupied["detected"], missing["detected"])
            self.assertEqual(occupied["profile_hash"], missing["profile_hash"])

    def test_profile_reports_malformed_package_metadata_shape(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            package = root / "package.json"
            for value, message in (
                ([], "package.json must be a JSON object"),
                ({"scripts": None}, "package.json scripts must be a JSON object"),
                ({"dependencies": []}, "package.json dependencies must be a JSON object"),
                ({"devDependencies": "fixture"}, "package.json devDependencies must be a JSON object"),
            ):
                with self.subTest(value=value):
                    package.write_text(json.dumps(value), encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, message):
                        profile_repo(root)
            package.write_text('{"scripts":{"test":"python -m unittest"}}', encoding="utf-8")
            self.assertEqual(profile_repo(root)["detected"]["commands"], {"test": "python -m unittest"})

    def test_load_compiled_requires_all_artifacts(self):
        with tempfile.TemporaryDirectory() as td:
            with self.assertRaises((FileNotFoundError, ValueError)):
                _load_compiled(Path(td), "planning")

    def test_context_rejects_incomplete_compiled_input_before_traversing_sources(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            wrong = root / "wrong"
            wrong.mkdir()
            (wrong / "manifest.json").write_text('{"files": []}', encoding="utf-8")
            regular = root / "file.json"
            regular.write_text("{}", encoding="utf-8")
            for directory in (root / "absent", regular, wrong):
                with self.subTest(directory=directory):
                    stdout, stderr = io.StringIO(), io.StringIO()
                    with (
                        mock.patch("automation.engineering_context.cli.verified_compiled_payloads") as freshness,
                        redirect_stdout(stdout),
                        redirect_stderr(stderr),
                    ):
                        self.assertEqual(main([
                            "context", "--repo", str(root), "--handbook", str(directory),
                            "--mode", "plan", "--task", "Review pagination behavior",
                        ]), 2)
                    freshness.assert_not_called()
                    self.assertEqual(stdout.getvalue(), "")
                    self.assertIn("--handbook must point to a complete compiled context directory", stderr.getvalue())
                    self.assertIn("graph.json", stderr.getvalue())

    def test_context_reports_explicit_base_decode_errors_without_emitting_a_capsule(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            base = root / "receipt.json"
            command = ["context", "--repo", str(root), "--handbook", str(COMPILED),
                       "--mode", "verify", "--task", "Review keyboard focus",
                       "--base-context", str(base)]
            for content, detail in (
                (b'{"id":"a","unit_ids":[}', "Expecting value"),
                (b'{"id":"\xff","unit_ids":[]}', "invalid start byte"),
                (b'\xef\xbb\xbf{"id":"a","unit_ids":[]}', "Unexpected UTF-8 BOM"),
            ):
                with self.subTest(detail=detail):
                    base.write_bytes(content)
                    stdout, stderr = io.StringIO(), io.StringIO()
                    with redirect_stdout(stdout), redirect_stderr(stderr):
                        self.assertEqual(main(command), 2)
                    self.assertEqual(stdout.getvalue(), "")
                    self.assertEqual(len(stderr.getvalue().splitlines()), 1)
                    self.assertTrue(stderr.getvalue().startswith("--base-context must contain valid UTF-8 JSON"))
                    self.assertIn(detail, stderr.getvalue())

    def test_context_rejects_unreadable_explicit_base_without_emitting_a_capsule(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            for base in (root / "missing-context.json", root):
                with self.subTest(base=base):
                    stdout, stderr = io.StringIO(), io.StringIO()
                    with redirect_stdout(stdout), redirect_stderr(stderr):
                        status = main([
                            "context", "--repo", str(root), "--handbook", str(COMPILED),
                            "--mode", "verify", "--task", "Review keyboard focus",
                            "--base-context", str(base), "--metrics",
                        ])
                    self.assertEqual(status, 2)
                    self.assertEqual(stdout.getvalue(), "")
                    self.assertEqual(
                        stderr.getvalue().strip(),
                        f"--base-context must point to a readable context file ({base}).",
                    )

    def test_context_reports_metric_scope_and_rejects_stale_compiled_corpus(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td); (root/"standards").mkdir(); compiled=root/"machine-readable/compiled"
            source=root/"standards/x.md"; u=unit("freshness", ("performance",), ("risk:performance",))
            source.write_text(source_doc("std-test", [u])); compile_handbook(root, compiled)
            repo=root/"consumer"; repo.mkdir()
            args=SimpleNamespace(mode="plan", repo=repo, task="reduce API latency", changed=[], handbook=compiled, base_context=None, metrics=True, pretty=False)
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(cmd_context(args), 0)
            payload = json.loads(output.getvalue())
            metrics = payload["metrics"]
            self.assertEqual(metrics["estimated_tokens_scope"], "selected-unit-text")
            capsule = payload["capsule"]
            self.assertEqual(metrics["estimated_tokens"], sum(unit["estimated_tokens"] for unit in capsule["units"]))
            self.assertEqual(metrics["canonical_capsule_utf8_bytes"], len(canonical_json(capsule).encode("utf-8")))
            self.assertEqual(metrics["full_source_reads"], 0)
            self.assertEqual(metrics["full_source_reads_scope"], "capsule")
            self.assertEqual(metrics["freshness_verification"], "local_recompile")

            u["text"]="changed contract text"; source.write_text(source_doc("std-test", [u]))
            with redirect_stdout(io.StringIO()):
                with self.assertRaises(RuntimeError):
                    cmd_context(args)

    def test_activate_all_requires_every_predicate(self):
        u=unit("pwa-mutation", ("data-loss",), (), activate_all=("capability:pwa","operation:mutation"))
        compiled={"units":[compiled_unit(u,10)],"routing":{"capability:pwa":["pwa-mutation"],"operation:mutation":["pwa-mutation"]}}
        only_mutation=describe_task("update record", {"detected":{"capabilities":{"persistence":True}}})
        self.assertEqual(solve_context(compiled, only_mutation, "planning").units, ())

    def test_marketing_hero_tasks_route_to_the_specific_pattern_without_misrouting_webhooks(self):
        descriptor=describe_task("Refine the Tommy animated hero on a public website", {"detected":{"capabilities":{}}})
        self.assertIn("frontend", descriptor.surfaces)
        self.assertIn("marketing-hero-change", descriptor.archetypes)
        self.assertIn("hero-fidelity", descriptor.risks)
        capsule=solve_context(load_compiled("planning"), descriptor, "planning")
        self.assertIn("marketing-hero-brief-and-source", {u["id"] for u in capsule.units})
        webhook=describe_task("repair webhook failure", {"detected":{"capabilities":{}}})
        self.assertNotIn("marketing-hero-change", webhook.archetypes)

    def test_new_public_client_websites_route_to_the_complete_delivery_playbook(self):
        profile={"detected":{"capabilities":{}}}
        for task in (
            "Haz una web para Pinturas García con un hero, galería y reseñas de demo",
            "Create a website for an independent painting business",
            "Rediseña la web corporativa de un estudio",
            "Build a public website for a local service provider",
        ):
            with self.subTest(task=task):
                descriptor=describe_task(task, profile)
                self.assertIn("public-client-website", descriptor.archetypes)
                self.assertIn("frontend", descriptor.surfaces)
                for phase, expected in (
                    ("planning", "public-client-website-brief"),
                    ("implementation", "public-client-website-implementation"),
                    ("verification", "public-client-website-live-handoff"),
                ):
                    capsule=solve_context(load_compiled(phase), descriptor, phase)
                    self.assertIn(expected, {u["id"] for u in capsule.units})

    def test_gallery_and_reviews_patterns_route_alone_and_without_console_leakage(self):
        profile={"detected":{"capabilities":{}}}
        gallery=describe_task("Mejora la galería interactiva de fotografías", profile)
        self.assertIn("public-site-gallery", gallery.archetypes)
        self.assertNotIn("public-client-website", gallery.archetypes)
        reviews=describe_task("Añade reseñas ficticias claramente etiquetadas", profile)
        self.assertIn("public-site-reviews", reviews.archetypes)
        self.assertNotIn("public-client-website", reviews.archetypes)
        for descriptor, expected in (
            (gallery, "public-gallery-responsive-selector"),
            (reviews, "public-reviews-demo-safe-marquee"),
        ):
            capsule=solve_context(load_compiled("implementation"), descriptor, "implementation")
            self.assertIn(expected, {u["id"] for u in capsule.units})
        for task in (
            "Create a website for the DentalOS admin console",
            "Add a gallery to the ChurchOS operator dashboard",
            "Fix code reviews in the backend",
            "Repair an external review webhook",
        ):
            with self.subTest(task=task):
                descriptor=describe_task(task, profile)
                self.assertNotIn("public-client-website", descriptor.archetypes)
                self.assertNotIn("public-site-gallery", descriptor.archetypes)
                self.assertNotIn("public-site-reviews", descriptor.archetypes)

    def test_comparison_handle_and_evidence_require_an_affirmative_comparator_task(self):
        profile = {"detected": {"capabilities": {}}}
        views = {phase: load_compiled(phase) for phase in ("implementation", "verification")}
        implementation_id = "public-comparison-drag-handle-contract"
        verification_id = "public-comparison-drag-verification"
        for query, expected in (
            ("Implement a before/after photo comparison slider on the services page", True),
            ("Implementa un comparador de fotos antes y después en la página de tratamientos", True),
            ("Test the before/after slider without changing the site's typography", True),
            ("No crear una galería; añade un comparador de imágenes antes/después", True),
            ("Do not add a photo gallery, but implement a before/after photo slider", True),
            ("Replace the static screenshot with a before/after photo slider", True),
            ("Implementa un slider para comparar las fotos de antes y después en la página de servicios", True),
            ("Build a public website for a local painting business", False),
            ("Crea una web para una empresa de pintura; no crear una galería ni un comparador de fotos antes y después", False),
            ("Improve the interactive photo gallery on the services page", False),
            ("Use a static photo grid with before and after photos", False),
            ("Use a static gallery instead of an image comparison slider", False),
            ("Crea una web sin galería ni comparador de fotos antes y después", False),
            ("Use a static screenshot of the before/after photo slider", False),
            ("Replace the before/after photo slider with a static image grid", False),
            ("Sustituye el comparador de fotos antes y después por una galería estática", False),
            ("Add a range slider to compare SQL latency before and after the index change", False),
            ("Design an internal admin console with a before/after photo comparison slider", False),
            ("Add an image gallery and do not add a before/after slider", False),
            ("Implementa un slider para comparar la latencia SQL antes y después de optimizar", False),
            ("Usa una galería estática sin un slider para comparar las fotos de antes y después", False),
        ):
            with self.subTest(query=query):
                descriptor = describe_task(query, profile)
                self.assertEqual("public-image-comparator" in descriptor.archetypes, expected)
                implementation = solve_context(views["implementation"], descriptor, "implementation")
                verification = solve_context(views["verification"], descriptor, "verification")
                self.assertEqual(implementation_id in {u["id"] for u in implementation.units}, expected)
                self.assertEqual(verification_id in {u["id"] for u in verification.units}, expected)
                self.assertEqual(verification_id in verification.required_evidence, expected)
                seed = new_planning_ir(descriptor, verification)
                self.assertEqual(verification_id in {item.id for item in seed.verification}, expected)

    def test_operator_console_shell_tasks_route_without_confusing_public_surfaces(self):
        profile={"detected":{"capabilities":{}}}
        examples=(
            "Implementa la sidebar en ChurchOS",
            "Pon dark mode en DentalOS",
            "Diseña una nueva consola administrativa",
            "Mejora las transiciones de pantalla en MelodIQ Core",
            "Fix the navigation rail",
        )
        for task in examples:
            with self.subTest(task=task):
                descriptor=describe_task(task, profile)
                self.assertIn("operator-console-shell-change", descriptor.archetypes)
                self.assertIn("frontend", descriptor.surfaces)
                self.assertIn("console-shell-fidelity", descriptor.risks)
        for task in ("Añadir sidebar a un blog corporativo", "Poner dark mode en una web corporativa",
                     "Refine the public website hero", "Corrige permisos en DentalOS"):
            with self.subTest(task=task):
                self.assertNotIn("operator-console-shell-change", describe_task(task, profile).archetypes)

    def test_operator_console_shell_context_is_compiled_and_selected_in_every_phase(self):
        pattern=(ROOT/"patterns/operator-console-shell-interactions.md").read_text(encoding="utf-8")
        units=extract_agent_context(pattern, "patterns/operator-console-shell-interactions.md")
        by_phase={phase: next(u for u in units if phase in u.phase)
                  for phase in ("planning", "implementation", "verification")}
        self.assertEqual(len(units), 3)
        manifest=json.loads((COMPILED/"manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["sources"]["pat-operator-console-shell-interactions"]["path"],
                         "patterns/operator-console-shell-interactions.md")
        descriptor=describe_task("Implementa la sidebar de ChurchOS", {"detected":{"capabilities":{}}})
        for phase, expected in by_phase.items():
            with self.subTest(phase=phase):
                selected=solve_context(load_compiled(phase), descriptor, phase)
                self.assertIn(expected.id, {u["id"] for u in selected.units})

    def test_operator_glass_material_routes_only_when_requested_for_operator_work(self):
        profile={"detected":{"capabilities":{}}}
        for task in (
            "Aplica Glassmorphism a la consola de MelodIQ Core",
            "Diseña el CRM interno con efecto cristal",
            "Use frosted glass for the ChurchOS operator workspace",
            "Mejora el efecto vidrio en Agurto OS",
        ):
            with self.subTest(task=task):
                descriptor=describe_task(task, profile)
                self.assertIn("operator-glass-material-change", descriptor.archetypes)
                self.assertIn("glass-material-fidelity", descriptor.risks)
                self.assertIn("frontend", descriptor.surfaces)
                for phase, expected in (
                    ("planning", "operator-glass-material-adoption-decision"),
                    ("verification", "operator-glass-material-conditional-acceptance"),
                ):
                    selected=solve_context(load_compiled(phase), descriptor, phase)
                    self.assertIn(expected, {u["id"] for u in selected.units})
        for task in (
            "Glassmorphism para la web pública de Uribe Villa",
            "Diseña con glassmorphism la landing page corporativa",
            "Implementa la sidebar en ChurchOS",
        ):
            with self.subTest(task=task):
                descriptor=describe_task(task, profile)
                self.assertNotIn("operator-glass-material-change", descriptor.archetypes)

    def test_operator_glass_material_has_canonical_compiled_source(self):
        pattern=(ROOT/"patterns/operator-glass-surface-material.md").read_text(encoding="utf-8")
        units=extract_agent_context(pattern, "patterns/operator-glass-surface-material.md")
        self.assertEqual(len(units), 2)
        manifest=json.loads((COMPILED/"manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["sources"]["pat-operator-glass-surface-material"]["path"],
                         "patterns/operator-glass-surface-material.md")

    def test_codex_distribution_keeps_console_shell_router_discoverable(self):
        bundle=json.loads((ROOT/"agent-config/codex/skills/engineering-handbook/bundle.json").read_text(encoding="utf-8"))
        self.assertTrue({"patterns", "machine-readable/compiled", "automation/engineering_context"}.issubset(set(bundle["include"])))
        for path in (ROOT/"agent-config/codex/AGENTS.global.md",
                     ROOT/"agent-config/codex/skills/engineering-handbook/SKILL.md"):
            self.assertIn("pat-operator-console-shell-interactions", path.read_text(encoding="utf-8"))
        for script in ("sync-global-agents.ps1", "sync-handbook-skill.ps1"):
            content=(ROOT/"automation/codex"/script).read_text(encoding="utf-8")
            self.assertIn('"Check"', content)
            self.assertIn('"Install"', content)

    def test_repo_capability_is_not_automatically_task_capability(self):
        d=describe_task("fix visual spacing", {"detected":{"capabilities":{"pwa":True,"persistence":True,"auth":True}}})
        self.assertNotIn("pwa", d.capabilities)
        self.assertNotIn("persistence", d.capabilities)
        self.assertIn("accessibility", d.risks)

    def test_concurrent_postgres_index_evidence_stays_scoped_to_the_migration(self):
        unit_id = "testing-postgres-concurrent-index-evidence"
        profile = {"detected": {"capabilities": {}}}
        for task, expected in (
            ("Review the PostgreSQL migration that runs CREATE INDEX CONCURRENTLY.", True),
            ("Plan a PostgreSQL migration with a concurrent index build.", True),
            ("Audita el CREATE UNIQUE INDEX CONCURRENTLY de la migración de PostgreSQL.", True),
            ("Revisa la creación de un índice concurrente en la migración de PostgreSQL.", True),
            ("Review PostgreSQL documentation for CREATE INDEX CONCURRENTLY.", False),
            ("Review the CREATE INDEX CONCURRENTLY example in the migration guide.", False),
            ("Review the SQLite migration with CREATE INDEX CONCURRENTLY.", False),
            ("Verify a PostgreSQL migration that creates a regular index.", False),
            ("No revises la migración de PostgreSQL con un índice concurrente.", False),
            ("Do not run CREATE INDEX CONCURRENTLY on the PostgreSQL migration.", False),
            ("Do not use CREATE INDEX CONCURRENTLY. Keep the existing PostgreSQL index.", False),
            ("Explain what CREATE INDEX CONCURRENTLY means in PostgreSQL.", False),
            ("Review the existing PostgreSQL migration runbook that describes CREATE INDEX CONCURRENTLY.", False),
            ("Plan the PostgreSQL migration without using CREATE INDEX CONCURRENTLY.", False),
            ("Verify the runner does not wrap CREATE INDEX CONCURRENTLY in a transaction.", True),
        ):
            with self.subTest(task=task):
                descriptor = describe_task(task, profile)
                self.assertFalse(descriptor.delivery["production_effect"])
                for phase in ("planning", "verification"):
                    capsule = solve_context(load_compiled(phase), descriptor, phase)
                    self.assertEqual(unit_id in capsule.required_evidence, expected)

    def test_migration_descriptor_adds_direct_risks(self):
        d=describe_task("add archived_at column and migration", {"detected":{"capabilities":{"persistence":True}}})
        self.assertTrue(d.state["migration"])
        self.assertIn("persistence", d.capabilities)
        self.assertEqual(set(d.risks), {"compatibility","data-loss"})

    def test_expiring_invitation_is_deterministically_credential_sensitive(self):
        d=describe_task("add expiring tenant invitation links", {"detected":{"capabilities":{"persistence":True,"auth":True}}})
        self.assertEqual(set(d.risks), {"authorization","credential","tenant-isolation"})
        self.assertEqual(d.uncertain, ())

    def test_generic_invitation_keeps_constrained_uncertainty(self):
        d=describe_task("add tenant invitation", {"detected":{"capabilities":{"persistence":True,"auth":True}}})
        self.assertEqual(d.uncertain[0]["allowed"], ["credential","not-credential","unknown"])

    def test_unknown_risk_resolution_keeps_uncertainty(self):
        d=describe_task("add tenant invitation", {"detected":{"capabilities":{"persistence":True,"auth":True}}})
        resolved=merge_agent_resolution(d, {"risks":["unknown"]})
        self.assertEqual(resolved.risks, d.risks)
        self.assertEqual(resolved.uncertain, d.uncertain)
        with self.assertRaises(ValueError):
            merge_agent_resolution(d, {"risks":["unknown","credential"]})

    def test_solver_prefers_dense_direct_coverage_and_does_not_fill_budget(self):
        units=[]
        for raw in [
            unit("dense", ("authorization","tenant-isolation"), ("risk:authorization",), force="must", priority=90),
            unit("partial-a", ("authorization",), ("risk:authorization",), force="must", priority=100),
            unit("partial-b", ("tenant-isolation",), ("risk:tenant-isolation",), force="must", priority=100),
            unit("optional", (), ("risk:authorization",), priority=100),
        ]:
            units.append(compiled_unit(raw))
        compiled={"units":units,"routing":{"risk:authorization":["dense","partial-a","optional"],"risk:tenant-isolation":["partial-b"]}}
        d=describe_task("tenant permission", {"detected":{"capabilities":{}}})
        capsule=solve_context(compiled,d,"planning")
        ids=[x["id"] for x in capsule.units]
        self.assertIn("dense", ids)
        self.assertNotIn("optional", ids)
        self.assertEqual(capsule.uncovered, ())

    def test_indexed_solver_keeps_units_without_positive_predicates(self):
        required = dict(unit("always", force="must"), requires=["prerequisite"])
        excluded = dict(unit("excluded", force="must"), excludes=["intent:review"])
        all_only = unit("all-only", activate_all=("intent:review", "operation:migration"), force="must")
        records = [required, excluded, all_only, unit("prerequisite", force="should")]
        view = {"units": [compiled_unit(record, 5) for record in records]}
        routing = {"intent:review": ["all-only"], "operation:migration": ["all-only"]}
        for text, phase, expected in (
            ("Review the release note", "planning", ["always", "prerequisite"]),
            ("Review the PostgreSQL migration", "planning", ["all-only", "always", "prerequisite"]),
            ("Review the release note", "verification", []),
        ):
            with self.subTest(text=text, phase=phase):
                descriptor = describe_task(text, {"detected": {"capabilities": {}}})
                indexed = solve_context(dict(view, routing=routing), descriptor, phase)
                self.assertEqual([item["id"] for item in indexed.units], expected)
                self.assertEqual(indexed.to_dict(), solve_context(view, descriptor, phase).to_dict())

    def test_solver_includes_requires_closure(self):
        dependency=compiled_unit(unit("dependency", (), (), force="should"), 7)
        parent=compiled_unit(unit("parent", ("performance",), ("risk:performance",), force="must"), 11); parent["requires"]=["dependency"]
        compiled={"units":[dependency,parent],"routing":{"risk:performance":["parent"]}}
        d=describe_task("reduce API latency", {"detected":{"capabilities":{}}})
        capsule=solve_context(compiled,d,"planning")
        self.assertEqual({x["id"] for x in capsule.units}, {"dependency","parent"})

    def test_deep_requires_chain_compiles_and_resolves(self):
        ids = [f"chain-{number:04d}" for number in range(1120)]
        units = []
        for index, uid in enumerate(ids):
            row = unit(uid, force="must" if index == 0 else None)
            row["text"] = "x"
            row["requires"] = ids[index + 1:index + 2]
            units.append(row)

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            source = root / "standards" / "chain.md"
            source.parent.mkdir()
            source.write_text(source_doc("std-test", units), encoding="utf-8")
            output = root / "machine-readable" / "compiled"
            compile_handbook(root, output)
            compiled = _load_compiled(output, "planning")
            descriptor = describe_task("Inspect the example item.", {})

            capsule = solve_context(compiled, descriptor, "planning")

        self.assertEqual([row["id"] for row in capsule.units], ids)
        self.assertEqual(capsule.estimated_tokens, len(ids))
        self.assertLess(capsule.estimated_tokens, capsule.budget.hard_max)
        self.assertEqual(capsule.escalations, ())

    def test_requires_diamond_preserves_budget_and_dependency_order(self):
        descriptor = describe_task("reduce API latency", {})
        head = compiled_unit(unit("head", descriptor.risks, ("risk:performance",), force="should"), 1)
        head["requires"] = ["right", "left"]
        left = compiled_unit(unit("left"), 1)
        left["requires"] = ["shared"]
        right = compiled_unit(unit("right"), 1)
        right["requires"] = ["shared"]
        compiled = {"units": [head, left, right, compiled_unit(unit("shared"), 1)]}

        optional = solve_context(
            compiled, descriptor, "planning", ContextBudget(1, 2, 3, 0)
        )
        self.assertEqual(optional.units, ())
        self.assertIn("performance", optional.uncovered)
        exact = solve_context(
            compiled, descriptor, "planning", ContextBudget(1, 2, 4, 0)
        )
        self.assertEqual([row["id"] for row in exact.units], ["head", "left", "right", "shared"])
        self.assertEqual(exact.estimated_tokens, 4)
        self.assertEqual(exact.escalations, ())

        head["force"] = "must"
        mandatory = solve_context(
            compiled, descriptor, "planning", ContextBudget(1, 1, 1, 0)
        )
        self.assertEqual(
            mandatory.escalations,
            (
                {"type": "hard-budget-crossed", "unit": "left", "estimated_tokens": 2},
                {"type": "hard-budget-crossed", "unit": "right", "estimated_tokens": 3},
                {"type": "hard-budget-crossed", "unit": "head", "estimated_tokens": 4},
            ),
        )

    def test_solver_keeps_mandatory_authority_over_hard_budget(self):
        mandatory=compiled_unit(unit("mandatory", (), ("intent:modify",), force="must"), 200)
        compiled={"units":[mandatory],"routing":{"intent:modify":["mandatory"]}}
        d=describe_task("update documentation", {"detected":{"capabilities":{}}})
        capsule=solve_context(compiled,d,"planning", ContextBudget(target=20,soft_max=40,hard_max=50,reserve=0))
        self.assertEqual([x["id"] for x in capsule.units], ["mandatory"])
        self.assertTrue(any(x["type"]=="normative-budget-crossed" for x in capsule.escalations))

    def test_intent_only_mandatory_is_selected_but_not_risk_coverage(self):
        generic=compiled_unit(unit("generic", ("performance",), ("intent:modify",), force="must"), 9)
        compiled={"units":[generic],"routing":{"intent:modify":["generic"]}}
        d=describe_task("reduce API latency", {"detected":{"capabilities":{}}})
        capsule=solve_context(compiled,d,"planning")
        self.assertEqual([x["id"] for x in capsule.units], ["generic"])
        self.assertIn("performance", capsule.uncovered)
        self.assertNotIn("performance", capsule.covered)

    def test_unmatched_nonintent_alternative_cannot_claim_direct_risk_coverage(self):
        generic = compiled_unit(unit("generic", ("availability",), ("intent:modify", "operation:deployment"), force="must"), 9)
        compiled = {"units": [generic], "routing": {"intent:modify": ["generic"], "operation:deployment": ["generic"]}}
        observation = TaskDescriptor.for_test(risks=("availability",))
        capsule = solve_context(compiled, observation, "planning")
        self.assertEqual({item["id"] for item in capsule.units}, {"generic"})
        self.assertIn("availability", capsule.uncovered)
        self.assertNotIn("availability", capsule.covered)
        deployment = TaskDescriptor.for_test(risks=("availability",), operations=("deployment",))
        self.assertIn("availability", solve_context(compiled, deployment, "planning").covered)

    def test_repo_route_is_narrow(self):
        profile={"detected":{"landmarks":{"migrations":["migrations"],"tests":["tests"]},"commands":{"test":"pytest"}},"declared":{"landmarks":{}}}
        d=describe_task("add archived_at column and migration", {"detected":{"capabilities":{"persistence":True}}})
        route=build_repo_route(profile,d)
        self.assertIn("migrations", route["inspect_first"])
        self.assertIn("pwa", route["avoid_by_default"])

    def test_explicit_webmanifest_bytes_control_runtime_reuse(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = root / "portal.webmanifest"
            manifest.write_bytes(b'{"scope":"/portal/"}')
            first = profile_repo(root)
            manifest.write_bytes(b'{"scope":"/"}')
            changed = profile_repo(root, first)
            self.assertEqual(changed["detected"], first["detected"])
            self.assertNotEqual(changed["profile_hash"], first["profile_hash"])
            self.assertNotIn("runtime", changed["meta"]["reused_segments"])
            self.assertIn("discovery-tree", changed["meta"]["reused_segments"])
            self.assertIn("runtime", profile_repo(root, changed)["meta"]["reused_segments"])

            with mock.patch("automation.engineering_context.repo_profile._file_sha256", side_effect=PermissionError):
                unreadable = profile_repo(root, changed)
                still_unreadable = profile_repo(root, unreadable)
            self.assertEqual(still_unreadable["detected"]["landmarks"]["pwa"], ["portal.webmanifest"])
            self.assertNotIn("runtime", unreadable["meta"]["reused_segments"])
            self.assertNotIn("runtime", still_unreadable["meta"]["reused_segments"])
            readable = profile_repo(root, still_unreadable)
            self.assertEqual(readable["profile_hash"], changed["profile_hash"])
            self.assertNotIn("runtime", readable["meta"]["reused_segments"])

    def test_pwa_profile_distinguishes_legacy_manifest_content_and_fingerprints_it(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            manifest = root / "manifest.json"
            manifest.write_text('{"name":"Build","files":[]}', encoding="utf-8")
            generic = profile_repo(root)
            self.assertFalse(generic["detected"]["capabilities"]["pwa"])
            self.assertEqual(generic["detected"]["landmarks"]["pwa"], [])

            manifest.write_text('{"name":"Portal","icons":[{"src":"icon.png"}]}', encoding="utf-8")
            web = profile_repo(root, generic)
            self.assertTrue(web["detected"]["capabilities"]["pwa"])
            self.assertEqual(web["detected"]["landmarks"]["pwa"], ["manifest.json"])
            manifest.write_bytes(manifest.read_bytes() + b" ")
            revised = profile_repo(root, web)
            self.assertNotIn("runtime", revised["meta"]["reused_segments"])
            self.assertIn("discovery-tree", revised["meta"]["reused_segments"])

            for data in (b"broken", b'{"start_url":false,"name":"Portal","display":[],"icons":{}}', b"[]"):
                with self.subTest(data=data):
                    manifest.write_bytes(data)
                    self.assertEqual(profile_repo(root)["profile_hash"], generic["profile_hash"])

    def test_legacy_web_manifest_requires_standard_json_number_syntax(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = root / "manifest.json"
            for token, expected in (("NaN", False), ("Infinity", False), ("-Infinity", False),
                                    ("1.25e2", True), ('"NaN"', True)):
                with self.subTest(token=token):
                    manifest.write_text('{"start_url":"/", "value":' + token + '}', encoding="utf-8")
                    profile = profile_repo(root)
                    self.assertEqual(profile["detected"]["capabilities"]["pwa"], expected)
                    self.assertEqual(profile["detected"]["landmarks"]["pwa"], ["manifest.json"] if expected else [])

    def test_pwa_evidence_stays_within_the_selected_repository(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td).resolve()
            for name in ("manifest.json", "site.webmanifest", "sw.js"):
                (root / name).touch()
            resolve = Path.resolve

            def resolve_candidate(path, *args, **kwargs):
                if path.parent == root:
                    return root.parent / path.name
                return resolve(path, *args, **kwargs)

            with mock.patch.object(Path, "resolve", resolve_candidate), mock.patch.object(
                Path, "read_bytes", side_effect=AssertionError("external manifest opened")
            ):
                profile = profile_repo(root)
            self.assertFalse(profile["detected"]["capabilities"]["pwa"])
            self.assertNotIn("site.webmanifest", profile["detected"]["landmarks"]["pwa"])

    def test_pwa_profile_uses_worker_basenames_and_webmanifest_extension(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            (root / "fixture-sw.js").touch()
            (root / "asset-manifest.json").write_text('{"start_url":"/"}', encoding="utf-8")
            self.assertFalse(profile_repo(root)["detected"]["capabilities"]["pwa"])
            for name in ("service-worker.js", "sw.js", "clinic.webmanifest"):
                with self.subTest(name=name):
                    indicator = root / name
                    indicator.touch()
                    profile = profile_repo(root)
                    self.assertTrue(profile["detected"]["capabilities"]["pwa"])
                    self.assertEqual(profile["detected"]["landmarks"]["pwa"], [name])
                    indicator.unlink()

    def test_profile_excludes_env_basenames_with_platform_case_rules(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            tests = root / "tests"
            tests.mkdir()
            (tests / ".env.fixture").touch()
            baseline = profile_repo(root)
            self.assertFalse(baseline["detected"]["verification"]["tests"])

            (tests / ".EnV.marker").touch()
            mixed = profile_repo(root)
            self.assertEqual(mixed["detected"]["verification"]["tests"], os.name != "nt")
            self.assertEqual(mixed["profile_hash"] == baseline["profile_hash"], os.name == "nt")

            (tests / ".outline").touch()
            self.assertTrue(profile_repo(root)["detected"]["verification"]["tests"])

    def test_repo_profile_directory_hash_changes_with_file_content(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td); workflows=root/".github/workflows"; workflows.mkdir(parents=True)
            workflow=workflows/"ci.yml"; workflow.write_text("name: one\n")
            first=profile_repo(root); workflow.write_text("name: two\n"); second=profile_repo(root, first)
            self.assertNotEqual(first["meta"]["segment_hashes"]["delivery"], second["meta"]["segment_hashes"]["delivery"])
            self.assertNotEqual(first["profile_hash"], second["profile_hash"])

    def test_profile_requires_an_existing_directory_before_creating_output(self):
        from automation.engineering_context.repo_profile import InvalidRepositoryRoot, write_repo_profile

        with tempfile.TemporaryDirectory() as temp:
            scratch = Path(temp)
            missing = scratch / "missing"
            as_file = scratch / "file.txt"
            as_file.write_text("inert fixture", encoding="utf-8")
            for invalid, output in ((missing, missing / "profile-output"),
                                    (as_file, scratch / "outside-output")):
                with self.subTest(invalid=invalid):
                    with self.assertRaisesRegex(InvalidRepositoryRoot, "must be an existing directory"):
                        profile_repo(invalid)
                    with self.assertRaisesRegex(InvalidRepositoryRoot, "must be an existing directory"):
                        write_repo_profile(invalid, output)
                    stderr, stdout = io.StringIO(), io.StringIO()
                    with redirect_stderr(stderr), redirect_stdout(stdout):
                        self.assertEqual(main(["profile-repo", "--repo", str(invalid), "--output", str(output)]), 2)
                    self.assertIn(str(invalid.resolve()), stderr.getvalue())
                    self.assertEqual(stdout.getvalue(), "")
                    self.assertFalse(output.exists())
            self.assertFalse(missing.exists())
            self.assertEqual(as_file.read_text(encoding="utf-8"), "inert fixture")
            empty = scratch / "empty"
            empty.mkdir()
            self.assertEqual(profile_repo(empty)["schema"], "repo-profile/v1")

    def test_profile_rejects_file_as_output_directory(self):
        from automation.engineering_context.repo_profile import InvalidRepositoryProfileOutput, write_repo_profile

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            occupied = root / "existing report.json"
            occupied.write_bytes(b"retained profile bytes")
            original_mtime = occupied.stat().st_mtime_ns
            with self.assertRaisesRegex(InvalidRepositoryProfileOutput, "output path must be a directory"):
                write_repo_profile(root, occupied)
            stdout, stderr = io.StringIO(), io.StringIO()
            with redirect_stdout(stdout), redirect_stderr(stderr):
                self.assertEqual(main(["profile-repo", "--repo", str(root), "--output", str(occupied)]), 2)
            self.assertEqual(stdout.getvalue(), "")
            self.assertIn("output path must be a directory", stderr.getvalue())
            self.assertEqual(occupied.read_bytes(), b"retained profile bytes")
            self.assertEqual(occupied.stat().st_mtime_ns, original_mtime)

    def test_profile_rejects_directory_in_output_slot(self):
        from automation.engineering_context.repo_profile import InvalidRepositoryProfileOutput, write_repo_profile

        with tempfile.TemporaryDirectory() as temp:
            scratch = Path(temp)
            root, output = scratch / "repo", scratch / "output"
            root.mkdir()
            slot = output / "repo.json"
            slot.mkdir(parents=True)
            retained = slot / "keep.txt"
            retained.write_bytes(b"existing output directory")
            with self.assertRaisesRegex(InvalidRepositoryProfileOutput, "must be a regular file"):
                write_repo_profile(root, output)
            stderr, stdout = io.StringIO(), io.StringIO()
            with redirect_stderr(stderr), redirect_stdout(stdout):
                self.assertEqual(main(["profile-repo", "--repo", str(root), "--output", str(output)]), 2)
            self.assertIn(str(slot.resolve()), stderr.getvalue())
            self.assertIn("must be a regular file", stderr.getvalue())
            self.assertEqual(stdout.getvalue(), "")
            self.assertEqual({entry.name for entry in slot.iterdir()}, {"keep.txt"})
            self.assertEqual(retained.read_bytes(), b"existing output directory")

    def test_profile_excludes_metadata_behind_outside_directory_aliases(self):
        with tempfile.TemporaryDirectory() as td:
            scratch = Path(td).resolve()
            root, outside = scratch / "root", scratch / "separate"
            root.mkdir()
            (outside / "workflows").mkdir(parents=True)
            (outside / "workflows/check.yml").write_text("name: inert fixture\\n", encoding="utf-8")
            (outside / "context.json").write_text('{"decisions":{"fixture":"external"}}', encoding="utf-8")
            empty = profile_repo(root)
            for location in (".github", ".engineering", "tests"):
                alias = root / location
                if os.name == "nt":
                    made = subprocess.run(["cmd.exe", "/d", "/c", "mklink", "/J", str(alias), str(outside)],
                                          capture_output=True, timeout=10)
                    if made.returncode:
                        self.skipTest("junction creation unavailable in the Windows test fixture")
                else:
                    alias.symlink_to(outside, target_is_directory=True)
            self.assertEqual(profile_repo(root), empty)
            (outside / "workflows/check.yml").write_text("name: changed fixture\\n", encoding="utf-8")
            self.assertEqual(profile_repo(root), empty)

    @unittest.skipUnless(os.name == "nt", "Windows exposes directory junctions to os.walk")
    def test_profile_prunes_an_ancestor_junction_without_deduplicating_siblings(self):
        from automation.engineering_context.repo_profile import _walk_files

        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            content = root / "content"
            content.mkdir()
            (content / "fixture.txt").write_text("Inert file", encoding="utf-8")
            native_walk = os.walk
            aliases = []

            def bounded_walk(path, *args, **kwargs):
                for count, rows in enumerate(native_walk(path, *args, **kwargs)):
                    if count == 8:
                        self.fail("profile traversal descended repeatedly through the ancestor junction")
                    yield rows

            try:
                for link, target in ((content / "back", root), (root / "sibling-a", content),
                                     (root / "sibling-b", content), (root / "tests", root)):
                    result = subprocess.run(["cmd.exe", "/d", "/c", "mklink", "/J", str(link), str(target)],
                                            capture_output=True, timeout=10)
                    if result.returncode:
                        self.skipTest("junction creation unavailable in the Windows test fixture")
                    aliases.append(link)
                with mock.patch("automation.engineering_context.repo_profile.os.walk", side_effect=bounded_walk):
                    files = _walk_files(root, root)
                    self.assertEqual(_walk_files(root, root / "tests"), [])
                    profile = profile_repo(root)
                self.assertEqual([path.relative_to(root).as_posix() for path in files],
                                 ["content/fixture.txt", "sibling-a/fixture.txt", "sibling-b/fixture.txt"])
                self.assertFalse(profile["detected"]["verification"]["tests"])

                valid = ["sibling-a", "sibling-b/fixture.txt", "content/fixture.txt", "content/fixture.txt"]
                invalid = ["content/back", "content/back/content/fixture.txt"]
                config = root / ".engineering/context.json"
                config.parent.mkdir()
                config.write_text(json.dumps({"landmarks": {"fixture": valid + invalid}}), encoding="utf-8")
                declared = profile_repo(root)["declared"]
                self.assertEqual(declared["landmarks"]["fixture"], valid)
                self.assertEqual(declared["invalid_landmarks"], [
                    {"label": "fixture", "path": path, "reason": "missing-or-unsafe-path"} for path in invalid
                ])
            finally:
                for alias in reversed(aliases):
                    alias.rmdir()

    def test_doctor_flags_invalid_package_json_while_profile_keeps_other_signals(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / "tests").mkdir()
            (root / "tests/sample.py").write_text("# Inert source fixture", encoding="utf-8")
            package = root / "package.json"
            invalid_manifests = (
                '{"scripts":{',
                " ",
                '{"scripts":{},}',
                '{"scripts":{"fixture":"node --test"},"sample":NaN}',
                '{"scripts":{"fixture":"node --test"},"sample":Infinity}',
                '{"scripts":{"fixture":"node --test"},"sample":-Infinity}',
            )
            for content in invalid_manifests:
                with self.subTest(content=content):
                    package.write_text(content, encoding="utf-8")
                    profile = profile_repo(root)
                    self.assertEqual(profile["detected"]["commands"], {})
                    self.assertTrue(profile["detected"]["verification"]["tests"])
                    self.assertEqual(profile["meta"]["input_problems"], ["invalid JSON in package.json"])
                    output = io.StringIO()
                    with redirect_stdout(output):
                        self.assertEqual(main(["doctor", "--root", str(ROOT), "--repo", str(root)]), 1)
                    diagnosis = json.loads(output.getvalue())
                    self.assertFalse(diagnosis["ok"])
                    self.assertEqual(diagnosis["problems"], ["invalid JSON in package.json"])
                    self.assertEqual(package.read_text(encoding="utf-8"), content)
            package.write_bytes(b'\xef\xbb\xbf{"scripts":{"fixture":"node --test"}}')
            valid = profile_repo(root)
            self.assertNotIn("input_problems", valid["meta"])
            self.assertEqual(valid["detected"]["commands"], {"fixture": "node --test"})

    def test_review_route_reports_known_optional_input_problem(self):
        with tempfile.TemporaryDirectory() as folder:
            repo = Path(folder)
            manifest = repo / "package.json"
            task = ["--repo", str(repo), "--task", "Review existing tests"]
            root = ["--root", str(ROOT)]
            commands = (
                (["context", "--handbook", str(ROOT / "machine-readable/compiled"), "--mode", "verify", *task], "repo_route"),
                (["explain", *root, "--mode", "verify", *task], "repo_route"),
                (["tree", *root, "--kind", "repository", *task], "task_route"),
            )
            for value, expected in ((b"{", ["invalid JSON in package.json"]), (b"{}", None)):
                manifest.write_bytes(value)
                for command, field in commands:
                    with self.subTest(entry_point=command[0], known_problem=expected is not None):
                        output = io.StringIO()
                        with redirect_stdout(output):
                            self.assertEqual(main(command), 0)
                        route = json.loads(output.getvalue())[field]
                        self.assertEqual(route.get("input_problems"), expected)
                        self.assertEqual(route["commands"], {})

    def test_profile_cli_excludes_only_its_own_output(self):
        with tempfile.TemporaryDirectory() as td:
            scratch = Path(td)
            root = scratch / "consumer"
            tests = root / "tests"
            vendor = tests / "vendor" / "repo.json"
            vendor.parent.mkdir(parents=True)
            vendor_bytes = b'{"fixture": 1}'
            vendor.write_bytes(vendor_bytes)

            def cli(output=None):
                command = [sys.executable, "-B", "-m", "automation.engineering_context",
                           "profile-repo", "--repo", str(root)]
                if output is not None:
                    command.extend(["--output", str(output)])
                result = subprocess.run(command, cwd=ROOT, capture_output=True, encoding="utf-8",
                                        check=False, timeout=30)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                return json.loads(result.stdout)

            read_only = cli()
            outside = cli(scratch / "external")
            self.assertEqual(read_only, outside)
            reports = [cli(tests) for _ in range(3)]
            self.assertEqual([report["profile_hash"] for report in reports],
                             [read_only["profile_hash"]] * 3)
            segments = read_only["meta"]["segment_hashes"]
            self.assertEqual([report["meta"]["segment_hashes"] for report in reports], [segments] * 3)
            self.assertEqual(reports[0]["meta"]["reused_segments"], [])
            self.assertEqual(reports[1]["meta"]["reused_segments"], sorted(segments))
            self.assertEqual(reports[2], reports[1])
            self.assertEqual(json.loads((tests / "repo.json").read_text(encoding="utf-8")), reports[2])
            self.assertEqual(vendor.read_bytes(), vendor_bytes)
            self.assertNotEqual(cli()["meta"]["segment_hashes"]["verification"], segments["verification"])

            vendor.write_bytes(b'{"fixture": 2}')
            revised = cli(tests)
            self.assertNotEqual(revised["profile_hash"], read_only["profile_hash"])
            self.assertNotEqual(revised["meta"]["segment_hashes"]["verification"], segments["verification"])
            self.assertEqual(revised["meta"]["segment_hashes"]["discovery-tree"], segments["discovery-tree"])

    def test_profile_retries_with_an_unreadable_advisory_cache(self):
        from automation.engineering_context.repo_profile import write_repo_profile

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / "reports"
            cold = write_repo_profile(root, output)
            warm = write_repo_profile(root, output)
            for raw in (b'{"text":"\xe2', b'["old"]', b'{"meta":"old"}', b'{"meta":{"segment_hashes":null}}'):
                with self.subTest(raw=raw):
                    (output / "repo.json").write_bytes(raw)
                    self.assertEqual(write_repo_profile(root, output), cold)
                    self.assertEqual(write_repo_profile(root, output), warm)

    def test_profile_rebuilds_if_previous_file_disappears_before_read(self):
        from automation.engineering_context.repo_profile import write_repo_profile

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "project"
            root.mkdir()
            (root / "README.md").write_text("# Project", encoding="utf-8")
            output = root.parent / "reports"
            target = output / "repo.json"
            held = root.parent / "held-profile.json"
            cold = write_repo_profile(root, output)
            cold_bytes = target.read_bytes()
            warm = write_repo_profile(root, output)
            warm_bytes = target.read_bytes()
            read_text = Path.read_text

            def move_before_read(path, *args, **kwargs):
                if path == target:
                    path.rename(held)
                return read_text(path, *args, **kwargs)

            with mock.patch.object(Path, "read_text", move_before_read):
                self.assertEqual(write_repo_profile(root, output), cold)
            self.assertEqual(held.read_bytes(), warm_bytes)
            self.assertEqual(target.read_bytes(), cold_bytes)
            self.assertEqual(write_repo_profile(root, output), warm)
            self.assertEqual(target.read_bytes(), warm_bytes)

    def test_profile_retries_when_previous_profile_decoder_reaches_depth_limit(self):
        from automation.engineering_context.repo_profile import write_repo_profile

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "README.md").write_text("# Existing repository", encoding="utf-8")
            output = root / ".profile"
            initial = write_repo_profile(root, output)
            output_file = output / "repo.json"
            initial_bytes = output_file.read_bytes()

            with mock.patch(
                "automation.engineering_context.repo_profile.load_json_with_unique_members",
                side_effect=RecursionError("previous profile decoder depth"),
            ) as decode:
                rebuilt = write_repo_profile(root, output)

            decode.assert_called_once()
            self.assertEqual(decode.call_args.kwargs["label"], "Previous repository profile")
            self.assertEqual(rebuilt, initial)
            self.assertEqual(output_file.read_bytes(), initial_bytes)

    def test_profile_does_not_compare_hashes_from_ambiguous_prior_json(self):
        from automation.engineering_context.repo_profile import write_repo_profile

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            output = root / "reports"
            path = output / "repo.json"
            cold = write_repo_profile(root, output)
            current = json.dumps(cold["meta"]["segment_hashes"]["runtime"])
            prior_exact = '{"runtime":' + current + '}'
            prior_wrong = '{"runtime":"sha256:older-value"}'
            vectors = (
                '{"meta":{"segment_hashes":' + prior_wrong
                + r'},"\u006deta":{"segment_hashes":' + prior_exact + '}}',
                '{"meta":{"segment_hashes":' + prior_wrong + ',"segment_hashes":' + prior_exact + '}}',
                '{"meta":{"segment_hashes":{"runtime":"sha256:older-value","runtime":' + current + '}}}',
            )
            for raw in vectors:
                with self.subTest(raw=raw):
                    path.write_text(raw, encoding="utf-8")
                    self.assertEqual(write_repo_profile(root, output), cold)
                    self.assertEqual(json.loads(path.read_text(encoding="utf-8")), cold)

            path.write_text('{"meta":{"segment_hashes":' + prior_exact + '},"legacy":1e400}', encoding="utf-8")
            warm = write_repo_profile(root, output)
            self.assertEqual(warm["meta"]["reused_segments"], ["runtime"])
            self.assertEqual(warm["profile_hash"], cold["profile_hash"])

    def test_profile_omits_only_its_own_declared_output_landmark(self):
        from automation.engineering_context.repo_profile import write_repo_profile

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            output = root / "reports"
            sibling = output / "vendor" / "repo.json"
            sibling.parent.mkdir(parents=True)
            sibling.write_bytes(b'{"vendor":true}')
            context = root / ".engineering" / "context.json"
            context.parent.mkdir()
            context.write_text(json.dumps({"landmarks": {"inventory": [
                "reports/repo.json", "reports/vendor/repo.json", "reports/missing.json",
            ]}}), encoding="utf-8")

            read_only_before = profile_repo(root)["declared"]
            self.assertIn("reports/repo.json", {item["path"] for item in read_only_before["invalid_landmarks"]})
            first = write_repo_profile(root, output)
            second = write_repo_profile(root, output)
            self.assertEqual(first["profile_hash"], second["profile_hash"])
            self.assertEqual(first["declared"], second["declared"])
            self.assertEqual(first["declared"]["landmarks"]["inventory"], ["reports/vendor/repo.json"])
            self.assertEqual([item["path"] for item in first["declared"]["invalid_landmarks"]], ["reports/missing.json"])
            read_only_after = profile_repo(root)["declared"]
            self.assertEqual(read_only_after["landmarks"]["inventory"],
                             ["reports/repo.json", "reports/vendor/repo.json"])
            self.assertEqual(sibling.read_bytes(), b'{"vendor":true}')

    def test_planning_ir_surfaces_uncovered_risk(self):
        d=describe_task("reduce API latency", {"detected":{"capabilities":{}}})
        capsule=solve_context({"units":[],"routing":{}},d,"planning")
        ir=new_planning_ir(d,capsule)
        self.assertTrue(any(x.get("id","").startswith("uncovered:") for x in ir.unresolved))

    def test_plan_validator_requires_authz_decision(self):
        ir=PlanningIR.for_test(risks=("tenant-isolation",), decisions=())
        self.assertIn("missing-authorization-decision", {i.code for i in validate_planning_ir(ir)})

    def test_plan_validator_requires_migration_evidence(self):
        ir=PlanningIR.for_test(migration=True, verification=())
        self.assertIn("missing-migration-verification", {i.code for i in validate_planning_ir(ir)})

    def test_planning_ir_preserves_and_rejects_unsupported_schema(self):
        ir=planning_ir_from_dict({"schema":"planning-ir/v999","context_id":"x","task":{},"affected":{}})
        self.assertEqual(ir.schema, "planning-ir/v999")
        self.assertIn("unsupported-planning-ir-schema", {i.code for i in validate_planning_ir(ir)})

    def test_planning_ir_v1_context_id_is_text(self):
        for value in (None, [], {}, False, 24, 0.5):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "field 'context_id' must be a string"):
                    planning_ir_from_dict({"context_id": value})

        self.assertEqual(planning_ir_from_dict({}).context_id, "")
        for value in ("", "  contexto-árbol-🌱  "):
            with self.subTest(text=value):
                ir = planning_ir_from_dict({"context_id": value})
                self.assertEqual(ir.to_dict()["context_id"], value)

        future = planning_ir_from_dict({"schema": "planning-ir/v999", "context_id": {"name": "draft"}})
        self.assertEqual(
            [issue.code for issue in validate_planning_ir(future)],
            ["unsupported-planning-ir-schema"],
        )

    def test_planning_ir_checks_only_the_consumed_state_and_delivery_flags(self):
        for field, flag in (("state", "migration"), ("delivery", "production_effect")):
            with self.subTest(field=field):
                self.assertEqual(getattr(planning_ir_from_dict({}), field), {})
                for value in ({}, {"other": [1]}, {flag: True, "other": None}, {flag: False}):
                    self.assertEqual(getattr(planning_ir_from_dict({field: value}), field), value)
                for invalid in (None, [], "false", 0, False):
                    with self.assertRaisesRegex(ValueError, f"'{field}' must be a JSON object"):
                        planning_ir_from_dict({field: invalid})
                for invalid in (None, 0, 1, "false", [], {}):
                    with self.assertRaisesRegex(ValueError, rf"'{field}\.{flag}' must be a boolean"):
                        planning_ir_from_dict({field: {flag: invalid}})

    def test_planning_ir_string_arrays_preserve_values_and_reject_wrong_shapes(self):
        for key in ("risks", "operations", "uncovered", "provenance"):
            with self.subTest(key=key):
                self.assertEqual(getattr(planning_ir_from_dict({}), key), ())
                self.assertEqual(getattr(planning_ir_from_dict({key: []}), key), ())
                values = ["second", "first", "second"]
                self.assertEqual(getattr(planning_ir_from_dict({key: values}), key), tuple(values))
                for invalid in ("one", 7, None, {"name": "one"}, ["one", 2]):
                    with self.subTest(invalid=invalid), self.assertRaisesRegex(ValueError, key):
                        planning_ir_from_dict({key: invalid})

    def test_validate_plan_reports_malformed_operations_and_preserves_valid_requirements(self):
        seed = PlanningIR.for_test(operations=("integration",)).to_dict()
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "plan.json"
            for operations, issue in (
                (["integration"], "missing-integration-failure-semantics"),
                ("integration", "invalid-planning-ir-shape"),
                (1, "invalid-planning-ir-shape"),
            ):
                with self.subTest(operations=operations):
                    path.write_text(json.dumps({**seed, "operations": operations}), encoding="utf-8")
                    out = io.StringIO()
                    with redirect_stdout(out):
                        self.assertEqual(main(["validate-plan", "--input", str(path)]), 1)
                    receipt = json.loads(out.getvalue())
                    self.assertFalse(receipt["valid"])
                    self.assertEqual([entry["code"] for entry in receipt["issues"]], [issue])
                    if issue == "invalid-planning-ir-shape":
                        self.assertIn("operations", receipt["issues"][0]["message"])

    def test_validate_plan_reports_json_decoder_recursion_as_a_shape_issue(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "plan.json"
            path.write_text("{}", encoding="utf-8")
            out, error = io.StringIO(), io.StringIO()
            with mock.patch("automation.engineering_context.cli.load_json_with_unique_members",
                            side_effect=RecursionError("fixture decoder detail")) as decode:
                with redirect_stdout(out), redirect_stderr(error):
                    self.assertEqual(main(["validate-plan", "--input", str(path)]), 1)
            decode.assert_called_once_with("{}", label="Planning IR")
            self.assertEqual(error.getvalue(), "")
            self.assertEqual(json.loads(out.getvalue()), {
                "valid": False,
                "issues": [{
                    "code": "invalid-planning-ir-shape",
                    "message": "Planning IR input exceeds the JSON decoder's nesting limit.",
                    "severity": "error",
                }],
            })

    def test_validate_plan_reports_unreadable_input_as_json(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for path in (root / "missing-plan.json", root):
                with self.subTest(path=path):
                    out, error = io.StringIO(), io.StringIO()
                    with redirect_stdout(out), redirect_stderr(error):
                        self.assertEqual(main(["validate-plan", "--input", str(path)]), 1)
                    self.assertEqual(error.getvalue(), "")
                    self.assertEqual(json.loads(out.getvalue()), {
                        "valid": False,
                        "issues": [{
                            "code": "unreadable-planning-ir-input",
                            "message": "Planning IR input must be a readable file.",
                            "severity": "error",
                        }],
                    })

    def test_validate_plan_reports_malformed_record_shapes(self):
        cases = (
            ({"decisions": {}}, "decisions"),
            ({"verification": ""}, "verification"),
            ({"unresolved": None}, "unresolved"),
            ({"decisions": [{}]}, "decisions[0].id"),
            ({"decisions": [{"id": "fixture"}, {"id": " \u2003 "}]}, "decisions[1].id"),
            ({"verification": [{"id": ["fixture"]}]}, "verification[0].id"),
            ({"unresolved": [False]}, "unresolved[0]"),
            ({"unresolved": [{"risk": ["fixture"]}]}, "unresolved[0].risk"),
            ({"verification": [{"id": "fixture", "unexpected": True}]}, "verification[0]"),
        )
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "plan.json"
            for payload, field in cases:
                with self.subTest(payload=payload):
                    path.write_text(json.dumps(payload), encoding="utf-8")
                    output, errors = io.StringIO(), io.StringIO()
                    with redirect_stdout(output), redirect_stderr(errors):
                        self.assertEqual(main(["validate-plan", "--input", str(path)]), 1)
                    receipt = json.loads(output.getvalue())
                    self.assertFalse(receipt["valid"])
                    self.assertEqual([issue["code"] for issue in receipt["issues"]], ["invalid-planning-ir-shape"])
                    self.assertIn(f"'{field}'", receipt["issues"][0]["message"])
                    self.assertEqual(errors.getvalue(), "")

    def test_validate_plan_checks_optional_decision_and_verification_text(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "plan.json"
            for key, fields in (("decisions", ("choice", "reason", "source")),
                                ("verification", ("evidence_class", "source"))):
                for field in fields:
                    location = f"{key}[1].{field}"
                    for value in (False, 0, [], {"label": "not text"}):
                        with self.subTest(location=location, value=value):
                            path.write_text(json.dumps({key: [{"id": "first"}, {"id": "second", field: value}]}),
                                            encoding="utf-8")
                            output = io.StringIO()
                            with redirect_stdout(output):
                                self.assertEqual(main(["validate-plan", "--input", str(path)]), 1)
                            self.assertEqual(json.loads(output.getvalue()), {"valid": False, "issues": [{
                                "code": "invalid-planning-ir-shape",
                                "message": f"Planning IR field '{location}' must be a string or null.",
                                "severity": "error",
                            }]})

                    for value in (None, "", "  nota \U0001f9ed  "):
                        with self.subTest(location=location, value=value):
                            original = {"id": "second", field: value}
                            records = getattr(planning_ir_from_dict({key: [original]}), key)
                            self.assertEqual(getattr(records[0], field), value)
                            self.assertEqual(records[0].to_dict(), {"id": "second"} if value is None else original)

    def test_validate_plan_checks_presentation_record_arrays(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "plan.json"
            for field in ("state_transitions", "implementation_units"):
                for malformed in (None, "step", {"id": "example"}, [{"id": "one"}, None]):
                    with self.subTest(field=field, malformed=malformed):
                        source.write_text(json.dumps({field: malformed}), encoding="utf-8")
                        output = io.StringIO()
                        with redirect_stdout(output):
                            self.assertEqual(main(["validate-plan", "--input", str(source)]), 1)
                        report = json.loads(output.getvalue())
                        self.assertFalse(report["valid"])
                        self.assertEqual(report["issues"][0]["code"], "invalid-planning-ir-shape")
                        self.assertIn(field, report["issues"][0]["message"])
                records = ({"id": "preserved", "detail": {"label": "ready"}}, {})
                value = planning_ir_from_dict({field: records})
                self.assertEqual(value.to_dict()[field], list(records))

    def test_validate_plan_rejects_duplicate_wire_members_before_semantics(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "plan.json"
            for source, member in (
                ('{"state":{"migration":true},"state":{"migration":false}}', "state"),
                (r'{"state":{"migr\u0061tion":true,"migration":false}}', "migration"),
                ('{"risks":["tenant-isolation"],"decisions":[{"id":"scope","id":"authz"}]}', "id"),
            ):
                with self.subTest(member=member):
                    path.write_text(source, encoding="utf-8")
                    output = io.StringIO()
                    with redirect_stdout(output):
                        self.assertEqual(main(["validate-plan", "--input", str(path)]), 1)
                    receipt = json.loads(output.getvalue())
                    self.assertEqual(receipt, {"valid": False, "issues": [{
                        "code": "invalid-planning-ir-shape",
                        "message": f"Planning IR has duplicate JSON member {member!r}.",
                        "severity": "error",
                    }]})

            path.write_text('{"decisions":[{"id":"scope"},{"id":"owner"}]}', encoding="utf-8")
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(main(["validate-plan", "--input", str(path)]), 0)
            self.assertEqual(json.loads(output.getvalue()), {"valid": True, "issues": []})

    def test_planning_ir_preserves_valid_record_options_and_sparse_unresolved(self):
        payload = {
            "decisions": [{"id": "AUTHZ / decision v2", "choice": "keep", "reason": None}],
            "verification": [{"id": "Local evidence / v2", "evidence_class": "sample", "source": "fixture"}],
            "risks": ["tenant-isolation"],
            "unresolved": [{"risk": "performance", "custom": {"data": [1]}}, {"risk": None}],
            "uncovered": ["performance"],
        }
        ir = planning_ir_from_dict(payload)
        self.assertEqual(validate_planning_ir(ir), ())
        self.assertEqual(ir.decisions[0].id, payload["decisions"][0]["id"])
        self.assertEqual(ir.decisions[0].choice, "keep")
        self.assertEqual(ir.to_dict()["verification"], payload["verification"])
        self.assertEqual(ir.to_dict()["unresolved"], payload["unresolved"])

    def test_planning_ir_invariant_records_keep_text_and_legacy_optional_values(self):
        cases = (
            ({}, "invariants"),
            ([False], "invariants[0]"),
            ([{"text": "Missing ID"}], "invariants[0].id"),
            ([{"id": " \u2003 "}], "invariants[0].id"),
            ([{"id": "Rule", "text": ["not text"]}], "invariants[0].text"),
            ([{"id": "Rule", "source": True}], "invariants[0].source"),
        )
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "plan.json"
            for raw, location in cases:
                with self.subTest(raw=raw):
                    path.write_text(json.dumps({"invariants": raw}), encoding="utf-8")
                    output = io.StringIO()
                    with redirect_stdout(output):
                        self.assertEqual(main(["validate-plan", "--input", str(path)]), 1)
                    issues = json.loads(output.getvalue())["issues"]
                    self.assertEqual([entry["code"] for entry in issues], ["invalid-planning-ir-shape"])
                    self.assertIn(f"'{location}'", issues[0]["message"])

        text = {"id": " Regla / revisión ", "text": " Original words ", "source": "Repo Owner"}
        legacy = {"id": "legacy", "text": None, "source": None}
        sparse = planning_ir_from_dict({"invariants": (text, legacy, {"id": "id-only"})})
        self.assertEqual(sparse.to_dict()["invariants"], [text, {"id": "legacy"}, {"id": "id-only"}])

    def test_validate_plan_affected_accepts_only_an_explicit_object(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "plan.json"
            for value in (None, [], "labels", False, 1):
                with self.subTest(value=value):
                    path.write_text(json.dumps({"affected": value}), encoding="utf-8")
                    output = io.StringIO()
                    with redirect_stdout(output):
                        self.assertEqual(main(["validate-plan", "--input", str(path)]), 1)
                    self.assertEqual(json.loads(output.getvalue())["issues"], [{
                        "code": "invalid-planning-ir-shape",
                        "message": "Planning IR field 'affected' must be a JSON object.",
                        "severity": "error",
                    }])

        self.assertEqual(planning_ir_from_dict({}).to_dict()["affected"], {})
        affected = {"boundaries": [], "extra": {"future": None}}
        self.assertEqual(planning_ir_from_dict({"affected": affected}).to_dict()["affected"], affected)

    def test_validate_plan_task_shape_matches_existing_views(self):
        from automation.engineering_context.planning_ir import render_plan_view, render_spec_view

        cases = (
            ({"task": []}, "task"),
            ({"task": "review copy"}, "task"),
            ({"task": None}, "task"),
            ({"task": {"objective": {"text": "review copy"}}}, "task.objective"),
            ({"task": {"objective": False}}, "task.objective"),
        )
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "plan.json"
            for payload, location in cases:
                with self.subTest(payload=payload):
                    path.write_text(json.dumps(payload), encoding="utf-8")
                    output = io.StringIO()
                    with redirect_stdout(output):
                        self.assertEqual(main(["validate-plan", "--input", str(path)]), 1)
                    receipt = json.loads(output.getvalue())
                    self.assertFalse(receipt["valid"])
                    self.assertEqual([item["code"] for item in receipt["issues"]], ["invalid-planning-ir-shape"])
                    self.assertIn(f"'{location}'", receipt["issues"][0]["message"])

        objective = " Révision\nExisting second line "
        task = {"objective": objective, "metadata": ["local"]}
        ir = planning_ir_from_dict({"task": task})
        self.assertEqual(ir.to_dict()["task"], task)
        for render in (render_plan_view, render_spec_view):
            self.assertIn("## Objective\n" + objective.rstrip(), render(ir))
            for sparse in ({}, {"task": {}}, {"task": {"objective": None}}, {"task": {"objective": ""}}):
                with self.subTest(render=render.__name__, sparse=sparse):
                    self.assertNotIn("## Objective", render(planning_ir_from_dict(sparse)))

    def test_context_delta_reuses_exact_units_and_preserves_removed_ids(self):
        from automation.engineering_context.context_solver import ContextCapsule
        current = ContextCapsule(
            "new", "planning",
            ({"id": "a", "text": "same"}, {"id": "b", "text": "new copy"}, {"id": "c"}, {"id": "d"}),
            (), (), 1, (), (),
        )
        previous_units = {"a": {"id": "a", "text": "same"}, "b": {"id": "b", "text": "old copy"}}
        delta = capsule_delta("old", {"a", "b", "c", "e"}, current, previous_units=previous_units)
        self.assertEqual([unit["id"] for unit in delta["added_units"]], ["b", "c", "d"])
        self.assertEqual(delta["removed_unit_ids"], ["e"])
        self.assertEqual(delta["unchanged_unit_count"], 1)

        no_base = capsule_delta(None, {"e"}, current, previous_units=previous_units)
        self.assertEqual([unit["id"] for unit in no_base["added_units"]], ["a", "b", "c", "d"])
        self.assertEqual(no_base["removed_unit_ids"], [])
        self.assertEqual(no_base["unchanged_unit_count"], 0)

    def test_context_delta_resends_current_record_when_prior_utf8_hash_is_unavailable(self):
        from automation.engineering_context.context_solver import ContextCapsule

        clean = {"id": "clean", "text": "Keep this note."}
        current_record = {"id": "changed", "text": "Use the current note."}
        current = ContextCapsule("same", "verification", (clean, current_record), (), (), 2, (), ())
        previous = {"clean": clean, "changed": {"id": "changed", "text": "Older \udabc"}}

        for base_id in ("same", "different"):
            with self.subTest(base_id=base_id):
                delta = capsule_delta(base_id, set(previous), current, previous_units=previous)
                self.assertEqual(delta["added_units"], [current_record])
                self.assertEqual(delta["unchanged_unit_count"], 1)

    def test_context_delta_cli_accepts_full_and_id_only_bases(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = root / "standards/receipt.md"
            source.parent.mkdir()
            compiled = root / "machine-readable/compiled"
            repo = root / "consumer"
            repo.mkdir()
            prior = unit("changed", ("privacy-exposure",), ("archetype:privacy-review",), force="must")
            constant = unit("constant", ("privacy-exposure",), ("archetype:privacy-review",), force="must")
            command = [
                "context", "--repo", str(repo), "--handbook", str(compiled), "--mode", "plan",
                "--task", "Review data retention and deletion in the internal CRM", "--metrics",
            ]

            def run(*extra):
                output = io.StringIO()
                with redirect_stdout(output):
                    self.assertEqual(main([*command, *extra]), 0)
                return json.loads(output.getvalue())

            source.write_text(source_doc("std-test", [prior, constant]), encoding="utf-8")
            compile_handbook(root, compiled)
            old = run()
            self.assertEqual({unit["id"] for unit in old["capsule"]["units"]}, {"changed", "constant"})

            latest = dict(prior, text="A newer mandatory placeholder.")
            source.write_text(source_doc("std-test", [latest, constant]), encoding="utf-8")
            compile_handbook(root, compiled)
            current = run()
            self.assertNotEqual(current["context_id"], old["context_id"])
            base = root / "base.json"
            cases = (
                (old, ["changed"], 1),
                ({"id": old["context_id"], "unit_ids": ["constant", "changed", "changed"], "capsule": None},
                 ["changed", "constant"], 0),
                ({"context_id": current["context_id"], "unit_ids": ["constant", "changed", "changed"]},
                 [], 2),
            )
            for receipt, updated_ids, unchanged in cases:
                with self.subTest(updated_ids=updated_ids):
                    base.write_text(json.dumps(receipt), encoding="utf-8")
                    result = run("--base-context", str(base))
                    delta = result["capsule"]["delta"]
                    self.assertEqual([unit["id"] for unit in delta["added_units"]], updated_ids)
                    self.assertEqual(delta["removed_unit_ids"], [])
                    self.assertEqual(delta["unchanged_unit_count"], unchanged)
                    self.assertEqual(result["metrics"]["context_delta"], unchanged)
                    if "changed" in updated_ids:
                        self.assertEqual(delta["added_units"][0]["text"], latest["text"])

    def test_context_delta_rejects_duplicate_base_wire_members(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "handbook"
            machine = root / "machine-readable"
            machine.mkdir(parents=True)
            (machine / "catalog.yaml").write_text("documents:\n", encoding="utf-8")
            compiled = machine / "compiled"
            compile_handbook(root, compiled)
            repo = Path(directory) / "consumer"
            repo.mkdir()
            base = Path(directory) / "receipt.json"
            command = ["context", "--handbook", str(compiled), "--repo", str(repo), "--mode", "plan",
                       "--task", "Review the example guide", "--base-context", str(base)]
            for payload, member in (
                (r'{"context_id":"a","context_\u0069d":"b","unit_ids":[]}', "context_id"),
                ('{"id":"a","capsule":{"id":"a","units":[],"units":[]}}', "units"),
                (r'{"id":"a","units":[{"id":"unit","text":"old","t\u0065xt":"current"}]}', "text"),
            ):
                with self.subTest(member=member):
                    base.write_text(payload, encoding="utf-8")
                    output = io.StringIO()
                    with redirect_stdout(output), self.assertRaises(ValueError) as invalid:
                        main(command)
                    self.assertEqual(str(invalid.exception), f"Base context has duplicate JSON member {member!r}.")
                    self.assertEqual(output.getvalue(), "")

    def test_context_delta_rejects_unpaired_surrogates_only_in_emitted_base_ids(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "handbook"
            root.mkdir()
            compiled = root / "machine-readable" / "compiled"
            compile_handbook(root, compiled)
            repo = Path(directory) / "consumer"
            repo.mkdir()
            base = Path(directory) / "receipt.json"
            command = ["context", "--handbook", str(compiled), "--repo", str(repo), "--mode", "plan",
                       "--task", "Read the sample folder", "--base-context", str(base)]
            for receipt in (
                {"id": "old-\ud800", "unit_ids": []},
                {"id": "old", "unit_ids": ["unit-\udfff"]},
                {"id": "old", "units": [{"id": "unit-\udfff"}]},
            ):
                with self.subTest(receipt=receipt):
                    base.write_text(json.dumps(receipt), encoding="utf-8")
                    output = io.StringIO()
                    with redirect_stdout(output), self.assertRaisesRegex(
                        ValueError, "base context delta IDs contain an unpaired Unicode surrogate",
                    ):
                        main(command)
                    self.assertEqual(output.getvalue(), "")

            previous_id = "  Révision \U0001f9ed  "
            previous_unit = "  unité \U0001f9ed  "
            receipt = {"id": previous_id, "units": [{"id": previous_unit, "opaque": "\ud800"}]}
            base.write_text(json.dumps(receipt), encoding="utf-8")
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(main(command), 0)
            delta = json.loads(output.getvalue())["capsule"]["delta"]
            self.assertEqual(delta["base_context_id"], previous_id)
            self.assertEqual(delta["removed_unit_ids"], [previous_unit])

    def test_context_delta_reconstructs_across_phases_and_rejects_invalid_receipts(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            source = root / "standards/receipt.md"
            source.parent.mkdir()
            compiled = root / "machine-readable/compiled"
            repo = root / "consumer"
            repo.mkdir()
            base = root / "base.json"
            units = [
                unit(uid, ("privacy-exposure",), ("archetype:privacy-review",), phase=phases, force="must")
                for uid, phases in (("constant", ("planning", "verification")), ("old-only", ("planning",)),
                                    ("new-only", ("verification",)))
            ]
            source.write_text(source_doc("std-test", units), encoding="utf-8")
            compile_handbook(root, compiled)

            def run(mode, *extra):
                output = io.StringIO()
                with redirect_stdout(output):
                    self.assertEqual(main([
                        "context", "--repo", str(repo), "--handbook", str(compiled), "--mode", mode,
                        "--task", "Review data retention and deletion in the internal CRM", *extra,
                    ]), 0)
                return json.loads(output.getvalue())

            planning = run("plan")
            verification = run("verify")
            old_units = {record["id"]: record for record in planning["capsule"]["units"]}
            new_units = {record["id"]: record for record in verification["capsule"]["units"]}
            self.assertEqual(set(old_units), {"constant", "old-only"})
            self.assertEqual(set(new_units), {"constant", "new-only"})
            accepted = {
                "envelope": planning,
                "unversioned-envelope": {key: value for key, value in planning.items() if key != "schema"},
                "bare-capsule": planning["capsule"],
                "legacy": {"id": planning["context_id"], "unit_ids": ["constant", "old-only", "constant"],
                           "schema": "local-compact-receipt/v1"},
                "matching-mixed": dict(planning, unit_ids=["old-only", "constant"]),
                "empty-optional-ids": dict(planning, unit_ids=[]),
            }
            for name, record in accepted.items():
                with self.subTest(receipt=name):
                    base.write_text(json.dumps(record), encoding="utf-8")
                    delta = run("verify", "--base-context", str(base))["capsule"]["delta"]
                    self.assertEqual(delta["removed_unit_ids"], ["old-only"])
                    reconstructed = dict(old_units)
                    for uid in delta["removed_unit_ids"]:
                        reconstructed.pop(uid)
                    reconstructed.update({unit["id"]: unit for unit in delta["added_units"]})
                    self.assertEqual(reconstructed, new_units)
                    self.assertEqual(delta["unchanged_unit_count"], 0 if name == "legacy" else 1)

            invalid = {
                "partial-mixed": (dict(planning, unit_ids=["constant"]), "do not match"),
                "extra-mixed": (dict(planning, unit_ids=["constant", "old-only", "additional"]), "do not match"),
                "scalar-ids": ({"id": planning["context_id"], "unit_ids": "old-only"}, "must be an array"),
                "null-ids": ({"id": planning["context_id"], "unit_ids": None}, "must be an array"),
                "missing-inventory": ({"id": planning["context_id"]}, "requires capsule units"),
                "missing-id": ({"unit_ids": ["constant", "old-only"]}, "requires a nonempty string ID"),
                "boolean-id": ({"context_id": False, "unit_ids": ["constant", "old-only"]}, "requires a nonempty string ID"),
                "empty-id-fallback": (dict(planning, context_id=""), "requires a nonempty string ID"),
                "invalid-context-id": (dict(planning, context_id="different"), "does not match its capsule"),
                "future-full-envelope": (dict(planning, schema="agent-context/v2"), "unsupported base context envelope schema"),
                "foreign-full-envelope": (dict(planning, schema="planning-ir/v1"), "unsupported base context envelope schema"),
                "null-full-envelope-schema": (dict(planning, schema=None), "unsupported base context envelope schema"),
            }
            for name, (record, message) in invalid.items():
                with self.subTest(receipt=name):
                    base.write_text(json.dumps(record), encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, message):
                        run("verify", "--base-context", str(base))

    def test_doctor_reports_nonobject_repository_context(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td) / "repository"
            root.mkdir()
            handbook = Path(td) / "handbook"
            machine = handbook / "machine-readable"
            machine.mkdir(parents=True)
            (machine / "catalog.yaml").write_text("version: 1\ndocuments:\n", encoding="utf-8")
            (machine / "agent-runtime-routing.v1.json").write_text(
                '{"model_routing":{"routes":[]}}', encoding="utf-8",
            )
            compile_handbook(handbook, machine / "compiled")
            options = ["doctor", "--root", str(handbook), "--repo", str(root)]
            output = io.StringIO()
            with redirect_stdout(output):
                self.assertEqual(main(options), 0)
            self.assertTrue(json.loads(output.getvalue())["ok"])

            declaration = root / ".engineering/context.json"
            declaration.parent.mkdir()
            cases = (({"landmarks": {}}, None), ([], "repo context must be a JSON object"),
                     (True, "repo context must be a JSON object"), (None, "repo context must be a JSON object"),
                     ({"schema": "repo-context/v999"}, "unsupported repo context schema"))
            for payload, problem in cases:
                with self.subTest(payload=payload):
                    declaration.write_text(json.dumps(payload), encoding="utf-8")
                    output = io.StringIO()
                    with redirect_stdout(output):
                        self.assertEqual(main(options), 1 if problem else 0)
                    receipt = json.loads(output.getvalue())
                    self.assertEqual(receipt["ok"], problem is None)
                    self.assertEqual(receipt["problems"], [problem] if problem else [])

    def test_conformance_does_not_treat_not_run_as_passed(self):
        class C: required_evidence=("authz-negative",)
        ir=PlanningIR.for_test(verification=(VerificationRequirement("authz-negative"),))
        result=project_conformance(C(),ir,({"id":"authz-negative","status":"not-run"},))
        self.assertEqual(result["demonstrated"], [])
        self.assertEqual(result["gaps"], ["authz-negative"])

    def test_conformance_requires_textual_evidence_status(self):
        capsule = {"required_evidence": ["receipt"]}
        for status in (None, True, 3, ["passed"], {"claim": "local"}):
            with self.subTest(status=status):
                with self.assertRaisesRegex(ValueError, "invalid evidence status: expected a string"):
                    project_conformance(capsule, {}, ({"id": "receipt", "status": status},))
        for status, field in (("passed", "demonstrated"), ("failed", "failed"),
                              ("not-run", "not_run"), ("blocked", "blocked")):
            with self.subTest(status=status):
                evidence = ({"id": "receipt", "status": status},)
                self.assertEqual(project_conformance(capsule, {}, evidence)[field], ["receipt"])

    def test_conformance_accepts_the_serialized_planning_seed(self):
        descriptor = describe_task("Verify a Production release and its rollback readiness", {})
        capsule = solve_context(load_compiled("verification"), descriptor, "verification")
        ir = new_planning_ir(descriptor, capsule)
        seed = json.loads(canonical_json(ir.to_dict()))
        self.assertTrue(seed["verification"])
        self.assertTrue(all(isinstance(record, dict) for record in seed["verification"]))
        requirement = seed["verification"][0]["id"]
        evidence = ({"id": requirement, "status": "not-run"},)

        typed = project_conformance(capsule, ir, evidence)
        received = project_conformance(json.loads(canonical_json(capsule.to_dict())), seed, evidence)
        self.assertEqual(received, typed)
        self.assertIn(requirement, received["gaps"])
        self.assertEqual(received["demonstrated"], [])

    def test_conformance_retains_supplied_exception_records(self):
        descriptor = describe_task("Verify a Production release and its rollback readiness", {})
        capsule = solve_context(load_compiled("verification"), descriptor, "verification")
        seed = json.loads(canonical_json(new_planning_ir(descriptor, capsule).to_dict()))
        requirement = seed["verification"][0]["id"]
        preview = {"id": requirement, "reason": "Preview receipt", "scope": {"environment": "preview"}}
        qa = {"id": requirement, "reason": "QA receipt", "scope": {"environment": "qa"}}
        auxiliary = {"id": "auxiliary-fixture", "reason": "Separate scope"}
        exceptions = (preview, auxiliary, qa)

        for status, field in (("failed", "failed"), ("not-run", "not_run"), ("blocked", "blocked")):
            with self.subTest(status=status):
                evidence = ({"id": requirement, "status": status, "reason": "Fixture observation"},)
                omitted = project_conformance(capsule.to_dict(), seed, evidence)
                self.assertIn(requirement, omitted["gaps"])
                self.assertEqual(omitted["exception_records"], [])
                projection = project_conformance(capsule.to_dict(), seed, evidence, exceptions)
                self.assertEqual(projection[field], [requirement])
                self.assertEqual(projection["demonstrated"], [])
                self.assertNotIn(requirement, projection["gaps"])
                self.assertEqual(projection["exceptions"], sorted({requirement, "auxiliary-fixture"}))
                received = json.loads(canonical_json(projection))
                self.assertEqual(received["exception_records"], list(exceptions))

    def test_conformance_validates_exception_records(self):
        plan = PlanningIR.for_test(verification=("fixture-check",))
        outcomes = (
            (None, "^exception record must be a JSON object$"),
            (["id"], "^exception record must be a JSON object$"),
            ("fixture-check", "^exception record must be a JSON object$"),
            ({}, "^exception id required$"),
            ({"id": None}, "^exception id required$"),
            ({"id": ""}, "^exception id must be a nonblank string$"),
            ({"id": " \u202f\t "}, "^exception id must be a nonblank string$"),
            ({"id": 17}, "^exception id must be a nonblank string$"),
            ({"id": False}, "^exception id must be a nonblank string$"),
            ({"id": ["fixture-check"]}, "^exception id must be a nonblank string$"),
        )
        for invalid, message in outcomes:
            with self.subTest(invalid=invalid):
                with self.assertRaisesRegex(ValueError, message):
                    project_conformance({}, plan, (), ({"id": "valid"}, invalid))

        unrun = ({"id": "fixture-check", "status": "not-run"},)
        mapping = UserDict({"id": "fixture-check", "scope": {"environment": "fixture-a"}})
        alternate = {"id": "fixture-check", "scope": {"environment": "fixture-b"}}
        padded = {"id": " fixture-check "}
        exceptions = (mapping, padded, alternate)
        receipt = project_conformance({}, plan, unrun, exceptions)
        self.assertEqual(receipt["exceptions"], [" fixture-check ", "fixture-check"])
        self.assertEqual(receipt["exception_records"], list(exceptions))
        self.assertIsNot(receipt["exception_records"][0], mapping)
        self.assertEqual(receipt["not_run"], ["fixture-check"])
        self.assertEqual(receipt["demonstrated"], [])
        self.assertEqual(receipt["gaps"], [])
        self.assertEqual(project_conformance({}, plan, unrun, (padded,))["gaps"], ["fixture-check"])

        with self.assertRaisesRegex(ValueError, "^exception id required$"):
            project_conformance({}, plan, ({"status": False},), ({}, None))

    def test_conformance_snapshots_caller_evidence_and_exception_records(self):
        ir = PlanningIR.for_test(verification=("check", "other"))
        evidence = {"id": "check", "status": "not-run", "details": {"observations": ["first"]}}
        exception = {"id": "other", "scope": {"environment": "preview"}}
        receipt = project_conformance({}, ir, (evidence,), (exception,))
        first_receipt = canonical_json(receipt)

        evidence["status"] = "passed"
        evidence["details"]["observations"].append("later")
        exception["id"] = "additional"
        exception["scope"]["environment"] = "qa"

        self.assertEqual(canonical_json(receipt), first_receipt)
        self.assertEqual(receipt["gaps"], ["check"])
        current = project_conformance({}, ir, (evidence,), (exception,))
        self.assertEqual(current["demonstrated"], ["check"])
        self.assertEqual(current["gaps"], ["other"])
        self.assertEqual(current["exception_records"], [exception])

    def test_conformance_validates_evidence_ids_without_coercing_text(self):
        seed = PlanningIR.for_test(verification=("exact fixture",))
        for value in (True, 17, ["nested"], {"value": "nested"}, " \u202f "):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "evidence id must be a nonblank string"):
                    project_conformance({}, seed, ({"id": value, "status": "passed"},))
        rows = ({"id": " exact fixture ", "status": "passed"}, {"id": "évidence", "status": "blocked"})
        receipt = project_conformance({}, seed, rows)
        self.assertEqual(receipt["demonstrated"], [" exact fixture "])
        self.assertEqual(receipt["blocked"], ["évidence"])
        self.assertEqual(receipt["gaps"], ["exact fixture"])
        self.assertEqual(receipt["evidence"], {row["id"]: row for row in rows})

    def test_conformance_rejects_duplicate_evidence_ids(self):
        class C: required_evidence=("x",)
        ir=PlanningIR.for_test(verification=(VerificationRequirement("x"),))
        with self.assertRaises(ValueError):
            project_conformance(C(),ir,({"id":"x","status":"passed"},{"id":"x","status":"failed"}))

    def test_conformance_rejects_non_object_observation_records(self):
        plan = PlanningIR.for_test(verification=("fixture-check",))
        for value in json.loads('[null, [], "fixture", 1, false]'):
            with self.subTest(value=value):
                with self.assertRaisesRegex(ValueError, "^evidence record must be a JSON object$"):
                    project_conformance({}, plan, (value,))
        compatible = UserDict({"id": "fixture-check", "status": "passed"})
        receipt = project_conformance({}, plan, (compatible,))
        self.assertEqual(receipt["evidence"]["fixture-check"], compatible)
        self.assertIsNot(receipt["evidence"]["fixture-check"], compatible)

    def test_not_applicable_requires_reason(self):
        class C: required_evidence=("x",)
        ir=PlanningIR.for_test()
        with self.assertRaises(ValueError):
            project_conformance(C(),ir,({"id":"x","status":"not-applicable"},))

    def test_not_applicable_blank_text_cannot_close_a_required_observation(self):
        descriptor = describe_task("Verify a Production release and its rollback readiness", {})
        capsule = solve_context(load_compiled("verification"), descriptor, "verification")
        ir = new_planning_ir(descriptor, capsule)
        requirement = ir.verification[0].id
        exceptions = (
            {"id": requirement, "scope": {"repository": "inert fixture"}, "reason": "Caller exception"},
            {"id": requirement, "scope": {"repository": "separate fixture"}},
        )
        wire = json.loads(canonical_json({"capsule": capsule.to_dict(), "ir": ir.to_dict()}))
        for ctx, plan in ((capsule, ir), (wire["capsule"], wire["ir"])):
            for blank in (" ", "\t\r\n", "\u00a0\u2003\u202f"):
                with self.subTest(wire=isinstance(ctx, dict), blank=repr(blank)):
                    record = {"id": requirement, "status": "not-applicable", "reason": blank}
                    with self.assertRaisesRegex(ValueError, "not-applicable requires reason or exception"):
                        project_conformance(ctx, plan, (record,))
                    excepted = project_conformance(ctx, plan, (record,), exceptions)
                    self.assertNotIn(requirement, excepted["gaps"])
                    self.assertEqual(excepted["exception_records"], list(exceptions))
                    self.assertEqual(excepted["evidence"][requirement], record)

            for reason in ("  Inert fixture lacks a deployed endpoint.  ", {"summary": "Documented by caller"}):
                record = {"id": requirement, "status": "not-applicable", "reason": reason}
                valid = project_conformance(ctx, plan, (record,))
                self.assertEqual(valid["evidence"][requirement], record)
                self.assertNotIn(requirement, valid["gaps"])

            extra = {"id": "inert-extra", "status": "not-applicable", "reason": " "}
            extra_projection = project_conformance(ctx, plan, (extra,))
            self.assertIn(requirement, extra_projection["gaps"])
            self.assertEqual(extra_projection["evidence"]["inert-extra"], extra)

    def test_not_applicable_bare_scalars_cannot_close_required_evidence(self):
        ir = PlanningIR.for_test(verification=("language-check",))
        for plan in (ir, ir.to_dict()):
            for reason in (True, 2, -1, 0.75):
                with self.subTest(wire=isinstance(plan, dict), reason=reason):
                    record = {"id": "language-check", "status": "not-applicable", "reason": reason}
                    with self.assertRaisesRegex(ValueError, "not-applicable requires reason or exception"):
                        project_conformance({}, plan, (record,))

                    exception = {"id": "language-check", "scope": {"surface": "fixture"}}
                    excepted = project_conformance({}, plan, (record,), (exception,))
                    self.assertEqual(excepted["gaps"], [])
                    self.assertEqual(excepted["exception_records"], [exception])
                    self.assertEqual(excepted["evidence"]["language-check"], record)

                    extra = {**record, "id": "fixture-extra"}
                    informational = project_conformance({}, plan, (extra,))
                    self.assertEqual(informational["gaps"], ["language-check"])
                    self.assertEqual(informational["evidence"]["fixture-extra"], extra)
                    self.assertEqual(informational["demonstrated"], [])

    def test_invalid_handbook_root_preserves_outputs_and_reports_freshness_problem(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            source = work / "source"
            source.mkdir()
            (source / "policy.md").write_text(source_doc("std-test", [unit("current")]), encoding="utf-8")
            output = work / "compiled"
            compile_handbook(source, output)
            known_good = {file.name: file.read_bytes() for file in output.iterdir()}

            for invalid in (work / "absent", source / "policy.md"):
                with self.subTest(invalid=invalid):
                    error = f"Handbook source root must be an existing directory ({invalid.resolve()})."
                    stderr = io.StringIO()
                    with redirect_stderr(stderr):
                        self.assertEqual(main(["compile-handbook", "--root", str(invalid), "--output", str(output)]), 2)
                    self.assertEqual(stderr.getvalue().strip(), error)
                    self.assertEqual(check_compiled_fresh(invalid, output), [error])
                    self.assertEqual({file.name: file.read_bytes() for file in output.iterdir()}, known_good)

            missing = work / "absent"
            with self.assertRaisesRegex(AgentContextError, "Handbook source root must be an existing directory"):
                compile_handbook(missing, missing / "machine-readable/compiled")
            self.assertFalse(missing.exists())

    def test_compiled_output_directory_occupied_by_file(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "fixture.md").write_text(source_doc("std-test", [unit("initial")]), encoding="utf-8")
            occupied = root / "fixture-output.txt"
            occupied.write_bytes(b"keep this marker")
            error = f"Compiled output path must be a directory ({occupied.resolve()})."
            stdout, stderr = io.StringIO(), io.StringIO()
            with redirect_stdout(stdout), redirect_stderr(stderr):
                status = main(["compile-handbook", "--root", str(root), "--output", str(occupied)])
            self.assertEqual(status, 2)
            self.assertEqual(stdout.getvalue(), "")
            self.assertEqual(stderr.getvalue().strip(), error)
            self.assertEqual(occupied.read_bytes(), b"keep this marker")

    def test_compiled_artifact_directory_preserves_existing_outputs(self):
        for filename in ("manifest.json", "discovery.json"):
            with self.subTest(filename=filename), tempfile.TemporaryDirectory() as directory:
                root = Path(directory).resolve()
                source = root / "fixture.md"
                source.write_text(source_doc("std-test", [unit("original")]), encoding="utf-8")
                output = root / "machine-readable" / "compiled"
                compile_handbook(root, output)
                source.write_text(source_doc("std-test", [unit("revised")]), encoding="utf-8")
                target = output / filename
                target.unlink()
                target.mkdir()
                marker = target / "preserve.txt"
                marker.write_bytes(b"keep")
                missing = output / "verification.json"
                missing.unlink()
                before = {file.name: file.read_bytes() for file in output.iterdir() if file.is_file()}

                problem = f"expected compiled artifact file {target}"
                stderr = io.StringIO()
                with redirect_stderr(stderr):
                    status = main(["compile-handbook", "--root", str(root), "--output", str(output)])
                self.assertEqual(status, 2)
                self.assertEqual(stderr.getvalue().strip(), problem)
                self.assertEqual({file.name: file.read_bytes() for file in output.iterdir() if file.is_file()}, before)
                self.assertEqual(marker.read_bytes(), b"keep")

                problems = check_compiled_fresh(root, output)
                self.assertIn(problem, problems)
                self.assertIn(f"missing {missing}", problems)
                self.assertIn(f"stale {output / 'planning.json'}", problems)
                stdout = io.StringIO()
                with redirect_stdout(stdout):
                    self.assertEqual(main(["check", "--root", str(root)]), 1)
                self.assertEqual(json.loads(stdout.getvalue()), {"ok": False, "problems": problems})

    def test_freshness_check_with_unavailable_temporary_storage(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "policy.md").write_text(source_doc("std-test", [unit("u")]), encoding="utf-8")
            compiled = root / "compiled"
            compile_handbook(root, compiled)
            with mock.patch("tempfile.TemporaryDirectory", side_effect=PermissionError("fixture")):
                self.assertEqual(check_compiled_fresh(root, compiled), [])
                (compiled / "routing.json").write_text("{}", encoding="utf-8")
                (compiled / "graph.json").unlink()
                self.assertEqual(check_compiled_fresh(root, compiled), [
                    f"missing {compiled / 'graph.json'}",
                    f"stale {compiled / 'routing.json'}",
                ])

    def test_authority_json_rejects_nonstandard_number_literals(self):
        from automation.engineering_context.canonical import load_json_with_unique_members

        for literal in ("NaN", "Infinity", "-Infinity"):
            with self.subTest(literal=literal):
                with self.assertRaises(ValueError) as failure:
                    load_json_with_unique_members('{"example": [' + literal + ']}', label="Authority")
                self.assertEqual(str(failure.exception), f"Authority has invalid JSON number {literal!r}.")
        self.assertEqual(
            load_json_with_unique_members('{"example":["NaN","Infinity",-2.5e2,null]}', label="Authority"),
            {"example": ["NaN", "Infinity", -250.0, None]},
        )

    def test_authority_json_rejects_float_overflow_and_preserves_integer_parsing(self):
        from automation.engineering_context.canonical import load_json_with_unique_members

        for token in ("1e400", "-3.5e350"):
            with self.subTest(token=token):
                with self.assertRaises(ValueError) as failure:
                    load_json_with_unique_members(f"[{token}]", label="Authority")
                self.assertEqual(str(failure.exception), "Authority JSON number is outside the supported finite range.")
        large_integer = 10 ** 400
        self.assertEqual(
            load_json_with_unique_members(f'[1.5e308,5e-324,{large_integer},"1e400"]', label="Authority"),
            [1.5e308, 5e-324, large_integer, "1e400"],
        )

    def test_profile_rejects_directory_in_declared_context_slot_before_writing_output(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            consumer, output = root / "consumer", root / "output"
            (consumer / ".engineering" / "context.json").mkdir(parents=True)
            output.mkdir()
            receipt = output / "repo.json"
            known = b'{ "prior": "kept" }\n'
            receipt.write_bytes(known)

            with self.assertRaisesRegex(ValueError, "Repository context .* must be a regular file"):
                main(["profile-repo", "--repo", str(consumer), "--output", str(output)])
            self.assertEqual(receipt.read_bytes(), known)

    def test_profile_rejects_duplicate_declared_json_members(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / ".engineering/context.json"
            source.parent.mkdir()
            cases = (
                ('{"decisions":{"review":"daily","review":"weekly"}}', "review"),
                (r'{"landmarks":{"notes":[],"no\u0074es":[]}}', "notes"),
                ('{"landmarks":{},"landmarks":{"notes":[]}}', "landmarks"),
            )
            for payload, member in cases:
                with self.subTest(member=member):
                    source.write_text(payload, encoding="utf-8")
                    with self.assertRaises(ValueError) as failure:
                        profile_repo(root)
                    self.assertEqual(str(failure.exception), f"Repository context has duplicate JSON member {member!r}.")

    def test_repository_context_requires_unicode_scalars(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            source = root / ".engineering/context.json"
            source.parent.mkdir()
            for invalid in (r'{"decisions":{"\uD834":"note"}}', r'{"routes":{"notes":["\udd1e"]}}'):
                with self.subTest(invalid=invalid):
                    source.write_text(invalid, encoding="utf-8")
                    with self.assertRaisesRegex(ValueError, "Repository context contains an unpaired Unicode surrogate"):
                        profile_repo(root)
            for wire, expected in ((r'"\ud834\udd1e"', "\U0001d11e"), ('"\U0001d11e"', "\U0001d11e"), (r'"\\uD834"', r"\uD834")):
                with self.subTest(wire=wire):
                    source.write_text('{"decisions":{"note":' + wire + '}}', encoding="utf-8")
                    self.assertEqual(profile_repo(root)["declared"]["decisions"]["note"], expected)

    def test_profile_derives_declared_values_and_segment_hash_from_one_read(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            source = root / ".engineering/context.json"
            source.parent.mkdir()
            raw = b'{\r\n  "decisions": {"scope": "first"}\r\n}\r\n'
            source.write_bytes(raw)
            reads = []
            original_open = Path.open

            def open_once(path, *args, **kwargs):
                if path == source:
                    reads.append(path)
                    self.assertEqual(len(reads), 1, "declaration file reopened during profiling")
                return original_open(path, *args, **kwargs)

            with mock.patch.object(Path, "open", open_once):
                profile = profile_repo(root)
            self.assertEqual(reads, [source])
            self.assertEqual(profile["declared"]["decisions"], {"scope": "first"})
            expected = stable_hash([(".engineering/context.json", hashlib.sha256(raw).hexdigest())])
            self.assertEqual(profile["meta"]["segment_hashes"]["declared"], expected)

    def test_profile_runtime_segment_tracks_pnpm_workspace_catalog(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            catalog = root / "pnpm-workspace.yaml"
            catalog.write_text("catalog:\n  fixture-library: ^1.2.3\n", encoding="utf-8")
            first = profile_repo(root)
            self.assertIn("runtime", profile_repo(root, previous=first)["meta"]["reused_segments"])
            catalog.write_text("catalog:\n  fixture-library: ^2.2.3\n", encoding="utf-8")
            changed = profile_repo(root, previous=first)
            self.assertNotIn("runtime", changed["meta"]["reused_segments"])
            self.assertNotEqual(first["profile_hash"], changed["profile_hash"])
            self.assertEqual(first["meta"]["segment_hashes"]["declared"], changed["meta"]["segment_hashes"]["declared"])

    def test_checked_in_compiled_corpus_is_fresh(self):
        self.assertEqual(check_compiled_fresh(ROOT, COMPILED), [])

    def test_real_corpus_expiring_tenant_invitation_fits_budget_and_covers_risks(self):
        descriptor=describe_task("add expiring tenant invitation links", {"detected":{"capabilities":{"persistence":True,"auth":True}}})
        capsule=solve_context(load_compiled(), descriptor, "planning")
        self.assertEqual(capsule.uncovered, ())
        self.assertEqual(set(capsule.covered), set(descriptor.risks))
        self.assertLess(capsule.estimated_tokens, 600)

    def test_real_corpus_visual_accessibility_change_fits_budget_and_covers_risks(self):
        descriptor=describe_task("fix visual spacing and focus targets", {"detected":{"capabilities":{"pwa":True,"persistence":True,"auth":True}}})
        capsule=solve_context(load_compiled(), descriptor, "planning")
        self.assertIn("accessibility", descriptor.risks)
        self.assertEqual(capsule.uncovered, ())
        self.assertEqual(set(capsule.covered), set(descriptor.risks))
        self.assertLess(capsule.estimated_tokens, 600)

    def test_real_corpus_migration_change_fits_budget_and_covers_risks(self):
        descriptor=describe_task("add archived_at column and migration", {"detected":{"capabilities":{"persistence":True}}})
        capsule=solve_context(load_compiled(), descriptor, "planning")
        self.assertEqual(set(descriptor.risks), {"compatibility","data-loss"})
        self.assertEqual(capsule.uncovered, ())
        self.assertEqual(set(capsule.covered), set(descriptor.risks))
        self.assertLess(capsule.estimated_tokens, 600)

    def test_real_corpus_includes_intent_only_mandatory_policy_units(self):
        planning=solve_context(load_compiled("planning"), describe_task("add a new helper", {"detected":{"capabilities":{}}}), "planning")
        self.assertIn("reuse-before-new-design", {x["id"] for x in planning.units})
        verification=solve_context(load_compiled("verification"), describe_task("modify helper", {"detected":{"capabilities":{}}}), "verification")
        ids={x["id"] for x in verification.units}
        self.assertIn("verification-evidence-before-claims", ids)
        self.assertIn("verification-unrun-status", ids)


if __name__ == "__main__":
    unittest.main()
