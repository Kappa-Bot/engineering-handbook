from __future__ import annotations

import copy
import base64
import hashlib
import importlib.util
import json
import io
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from contextlib import redirect_stdout

ROOT = Path(__file__).resolve().parents[2]


def updater():
    spec = importlib.util.spec_from_file_location("handbook_update", ROOT / "automation/codex/handbook_update.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class UpdateSafetyTests(unittest.TestCase):
    def setUp(self):
        self.u = updater()
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.target = self.root / "skills/engineering-handbook"
        self.bootstrap = self.root / "codex/handbook-bootstrap"
        self.bootstrap.mkdir(parents=True)
        self.config = {"schema": "handbook-install/v2", "remote": self.u.CANONICAL_REMOTE,
                       "bootstrap": str(self.bootstrap), "target": str(self.target),
                       "codex_home": str(self.bootstrap.parent), "revision": "a" * 40}

    def snapshot(self, text="old"):
        files = {"SKILL.md": text.encode(), "references/README.md": b"readme"}
        manifest = self.u.make_manifest(files, "a" * 40)
        self.u.activate(self.config, files, manifest)
        return files, manifest

    def legacy_hook(self, event, *, windows=False):
        script = self.bootstrap / "handbook_update.py"
        argv = [sys.executable, "-I", str(script), "preflight", "--hook", "--event", event]
        handler = {"type": "command", "command": shlex.join(argv)}
        if windows:
            code = "& " + " ".join("'" + part.replace("'", "''") + "'" for part in argv) + "; exit $LASTEXITCODE"
            encoded = base64.b64encode(code.encode("utf-16-le")).decode("ascii")
            handler["commandWindows"] = "powershell.exe -NoProfile -NonInteractive -EncodedCommand " + encoded
        return {"hooks": [handler]}

    def test_verified_snapshot_decodes_the_exact_manifest_bytes_it_hashed(self):
        root = self.root / "standalone-v2-fixture"
        root.mkdir()
        files = {"SKILL.md": b"# Inert local fixture\n"}
        (root / "SKILL.md").write_bytes(files["SKILL.md"])
        model = self.u.make_manifest(files, "a" * 40)
        manifest = root / "install-manifest.json"
        trusted = b"\xef\xbb\xbf" + self.u.json_bytes(model)
        reformatted = json.dumps(model, indent=2).encode("utf-8")
        self.assertNotEqual(trusted, reformatted)
        self.assertEqual(json.loads(trusted), json.loads(reformatted))
        manifest.write_bytes(trusted)
        expected = self.u.digest(trusted)
        self.assertEqual(self.u.verify_snapshot(root, expected), model)
        reads = []
        read_bytes, read_text = Path.read_bytes, Path.read_text

        def capture_bytes(path):
            value = read_bytes(path)
            if path == manifest:
                reads.append(value)
                manifest.write_bytes(reformatted)
            return value

        def capture_text(path, *args, **kwargs):
            if path == manifest:
                reads.append(read_bytes(path))
            return read_text(path, *args, **kwargs)

        with patch.object(Path, "read_bytes", capture_bytes), patch.object(Path, "read_text", capture_text):
            self.assertEqual(self.u.verify_snapshot(root, expected), model)
        self.assertEqual(reads, [trusted])
        with self.assertRaisesRegex(self.u.UpdateBlocked, "installed manifest drift or missing trusted manifest"):
            self.u.verify_snapshot(root, expected)

    def test_local_drift_blocks_update_without_touching_it(self):
        self.snapshot()
        (self.target / "SKILL.md").write_text("user edit")
        with self.assertRaisesRegex(self.u.UpdateBlocked, "drift"):
            self.u.activate(self.config, {"SKILL.md": b"new"}, self.u.make_manifest({"SKILL.md": b"new"}, "b" * 40))
        self.assertEqual((self.target / "SKILL.md").read_text(), "user edit")

    def test_modified_manifest_and_unexpected_file_are_not_trusted(self):
        self.snapshot()
        manifest_path = self.target / "install-manifest.json"
        manifest = json.loads(manifest_path.read_text())
        manifest["revision"] = "b" * 40
        manifest_path.write_text(json.dumps(manifest))
        with self.assertRaises(self.u.UpdateBlocked):
            self.u.verify_installed(self.config)

    def test_safe_activation_retains_previous_and_recovers_crash(self):
        self.snapshot()
        files = {"SKILL.md": b"new"}
        self.u.activate(self.config, files, self.u.make_manifest(files, "b" * 40))
        self.assertEqual((self.target / "SKILL.md").read_text(), "new")
        backups = list((self.bootstrap / "backups").glob("*/SKILL.md"))
        self.assertTrue(any(p.read_text() == "old" for p in backups))
        self.assertEqual(self.u.verify_installed(self.config)["revision"], "b" * 40)

    def test_paths_symlinks_case_collisions_and_invalid_hashes_rejected(self):
        for bad in ({"../escape": b"x"}, {"/absolute": b"x"}, {"C:/drive": b"x"}, {"refs/A": b"x", "refs/a": b"y"}, {"refs/CON": b"x"}, {"refs/a.": b"x"}, {"refs/a": b"x", "refs/a/b": b"y"}):
            files = {"SKILL.md": b"valid", **bad}
            with self.subTest(files=files), self.assertRaises(self.u.UpdateBlocked):
                self.u.make_manifest(files, "a" * 40)
        self.snapshot()
        destination = self.root / "outside"; destination.write_text("outside")
        (self.target / "references/README.md").unlink()
        (self.target / "references/README.md").symlink_to(destination)
        with self.assertRaises(self.u.UpdateBlocked):
            self.u.verify_installed(self.config)

    def test_lock_serializes_refresh_and_does_not_steal_live_lock(self):
        with self.u.update_lock(self.bootstrap), patch.object(self.u, "LOCK_WAIT_SECONDS", 0.05):
            with self.assertRaisesRegex(self.u.UpdateBlocked, "lock"):
                with self.u.update_lock(self.bootstrap):
                    self.fail("second writer entered")

    def test_kernel_lock_persists_but_releases_ownership(self):
        lock = self.bootstrap / "update.lock"
        with self.u.update_lock(self.bootstrap):
            pass
        # Windows byte-range locks can deny second-handle reads while held;
        # inspect metadata only AFTER releasing the exclusive region.
        marker = json.loads(lock.read_text())
        self.assertEqual(marker["schema"], self.u.LOCK_FORMAT)
        original_bytes = lock.read_bytes()
        with self.u.update_lock(self.bootstrap):
            pass
        # Reacquiring does not rewrite/truncate a healthy persistent inode.
        self.assertEqual(lock.read_bytes(), original_bytes)


    def test_empty_preexisting_lock_is_unverified_but_not_a_chat_blocker(self):
        (self.bootstrap / "update.lock").write_bytes(b"")
        stream = io.StringIO()
        with patch.object(self.u, "load_config", return_value=self.config), redirect_stdout(stream):
            code = self.u.main(["preflight", "--hook", "--event", "SessionStart"])
        self.assertEqual(code, 0)
        output = json.loads(stream.getvalue())
        self.assertTrue(output["continue"])
        self.assertEqual(output, {"continue": True, "suppressOutput": True})
        self.assertFalse((self.bootstrap / "update.lock").read_bytes())

    def test_legacy_exclusive_lock_is_not_stolen(self):
        lock = self.bootstrap / "update.lock"
        old = '{"pid":123,"created":1}'
        lock.write_text(old)
        with self.assertRaisesRegex(self.u.UpdateBlocked, "legacy"):
            with self.u.update_lock(self.bootstrap):
                self.fail("legacy writer bypassed")
        self.assertEqual(lock.read_text(), old)

    def test_no_root_prompt_refresh_even_if_old_hook_is_installed(self):
        source = self.bootstrap / "handbook_update.py"
        old = {"hooks": {}}
        user = {"hooks": [{"type": "command", "command": "echo keep-me"}]}
        old["hooks"]["UserPromptSubmit"] = [self.legacy_hook("UserPromptSubmit"), user]
        merged = self.u.merge_hooks(old, source)
        self.assertEqual(merged["hooks"]["UserPromptSubmit"], [user])
        stream = io.StringIO()
        with patch.object(self.u, "load_config", side_effect=AssertionError("prompt read config")), redirect_stdout(stream):
            result = self.u.main(["preflight", "--hook", "--event", "UserPromptSubmit"])
        self.assertEqual(result, 0)
        self.assertEqual(json.loads(stream.getvalue()), {"continue": True, "suppressOutput": True})

    def test_offline_uses_only_verified_last_known_good(self):
        self.snapshot()
        with patch.object(self.u, "fetch_revision", side_effect=self.u.NetworkUnavailable("offline")):
            result = self.u.refresh(self.config)
            self.assertEqual(result["status"], "STALE_OFFLINE")
        (self.target / "SKILL.md").write_text("user edit")
        with patch.object(self.u, "fetch_revision", side_effect=self.u.NetworkUnavailable("offline")):
            with self.assertRaises(self.u.UpdateBlocked):
                self.u.refresh(self.config)

    def test_rejected_remote_candidate_uses_verified_old_snapshot_without_install(self):
        self.snapshot()
        original = self.u.verify_installed(self.config)
        with patch.object(self.u, "fetch_revision", return_value=("b" * 40, self.root / "cache")), \
             patch.object(self.u, "require_fast_forward"), \
             patch.object(self.u, "bundle_from_git", side_effect=self.u.UpdateBlocked("candidate canonical source/index drift")):
            result = self.u.refresh(self.config)
        self.assertEqual(result["status"], "STALE_REJECTED")
        self.assertFalse(result["remote_checked"])
        self.assertIn("candidate canonical source/index drift", result["rejected_reason"])
        self.assertEqual(result["snapshot"], original["snapshot"])
        self.assertEqual(self.u.verify_installed(self.config), original)

    def test_rejected_source_is_advisory_for_hook_but_fails_manual_preflight(self):
        self.snapshot()
        previous = self.u.verify_installed(self.config)
        rejected = {"status": "STALE_REJECTED", **previous, "remote_checked": False,
                    "rejected_reason": "candidate canonical source/index drift"}
        with patch.object(self.u, "load_config", return_value=self.config), \
             patch.object(self.u, "refresh", return_value=rejected):
            output = io.StringIO()
            with redirect_stdout(output):
                code = self.u.main(["preflight", "--hook"])
            self.assertEqual(code, 0)
            data = json.loads(output.getvalue())
            self.assertTrue(data["continue"])
            self.assertEqual(data, {"continue": True, "suppressOutput": True})

            output = io.StringIO()
            with redirect_stdout(output):
                code = self.u.main(["preflight"])
            self.assertEqual(code, 2)
            self.assertEqual(json.loads(output.getvalue())["status"], "STALE_REJECTED")

    def test_rescue_check_returns_nonzero_without_modifying_hooks(self):
        script = self.bootstrap / "handbook_update.py"
        hooks_path = self.bootstrap.parent / "hooks.json"
        old = {"hooks": {"SessionStart": [self.legacy_hook("SessionStart")]}}
        hooks_path.write_text(json.dumps(old))
        before = hooks_path.read_bytes()
        output = io.StringIO()
        with redirect_stdout(output):
            code = self.u.main(["rescue-hooks", "--codex-home", str(self.bootstrap.parent), "--check"])
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(output.getvalue())["status"], "NEEDS_RESCUE")
        self.assertEqual(hooks_path.read_bytes(), before)

    def test_invalid_local_snapshot_is_never_reclassified_as_trusted_stale(self):
        self.snapshot()
        (self.target / "SKILL.md").write_text("unverified edit")
        with patch.object(self.u, "fetch_revision") as fetch, \
             self.assertRaisesRegex(self.u.UpdateBlocked, "drift"):
            self.u.refresh(self.config)
        fetch.assert_not_called()

    def test_root_hook_still_continues_on_stale_lock_and_rejects_manual_preflight(self):
        self.bootstrap.joinpath("update.lock").write_text('{"pid":123,"created":1}')
        output = io.StringIO()
        with patch.object(self.u, "load_config", return_value=self.config), \
             redirect_stdout(output):
            code = self.u.main(["preflight", "--hook", "--event", "SessionStart"])
        self.assertEqual(code, 0)
        result = json.loads(output.getvalue())
        self.assertTrue(result["continue"])
        self.assertNotIn("decision", result)
        self.assertNotIn("stopReason", result)
        self.assertEqual(result, {"continue": True, "suppressOutput": True})

        output = io.StringIO()
        with patch.object(self.u, "load_config", return_value=self.config), \
             redirect_stdout(output):
            code = self.u.main(["preflight"])
        self.assertEqual(code, 2)
        self.assertEqual(json.loads(output.getvalue())["status"], "BLOCKED")

    def test_rescue_hooks_is_offline_scoped_and_preserves_user_hooks(self):
        hooks_path = self.bootstrap.parent / "hooks.json"
        retained = {"hooks": [{"type": "command", "command": "echo user-own-command"}]}
        foreign = {"hooks": [{"type": "command", "command": "python -I /foreign/handbook_update.py preflight --hook --event UserPromptSubmit"}]}
        foreign_start = {"hooks": [{"type": "command", "command": "python -I /foreign/handbook_update.py preflight --hook --event SessionStart"}]}
        old = {"hooks": {"SessionStart": [self.legacy_hook("SessionStart"), foreign_start]}}
        old["hooks"]["UserPromptSubmit"] = [
            self.legacy_hook("UserPromptSubmit"),
            retained,
            foreign,
        ]
        original = {"hooks": {**old["hooks"], "PreToolUse": [retained]}, "extra": "preserved"}
        hooks_path.write_text(json.dumps(original))
        with patch.object(self.u, "fetch_revision", side_effect=AssertionError("rescue touched remote")):
            preview = self.u.rescue_hooks(self.bootstrap.parent, check=True)
            self.assertEqual(preview["status"], "NEEDS_RESCUE")
            self.assertEqual(preview["removed"], 2)
            self.assertEqual(json.loads(hooks_path.read_text()), original)
            repaired = self.u.rescue_hooks(self.bootstrap.parent)
            self.assertEqual(repaired["status"], "RESCUED")
            new = json.loads(hooks_path.read_text())
            self.assertEqual(new["extra"], "preserved")
            self.assertEqual(new["hooks"]["UserPromptSubmit"], [retained, foreign])
            self.assertEqual(new["hooks"]["PreToolUse"], [retained])
            self.assertEqual(new["hooks"]["SessionStart"], [foreign_start])
            self.assertEqual(json.loads(Path(repaired["backup"]).read_text()), original)
            self.assertEqual(self.u.rescue_hooks(self.bootstrap.parent)["status"], "NO_OWNED_HOOKS")

    def test_rescue_refuses_malformed_hooks_without_overwriting(self):
        hooks_path = self.bootstrap.parent / "hooks.json"
        hooks_path.write_text('{"hooks":{"SessionStart":"incorrect type"}}')
        before = hooks_path.read_bytes()
        with self.assertRaisesRegex(self.u.UpdateBlocked, "hook"):
            self.u.rescue_hooks(self.bootstrap.parent)
        self.assertEqual(hooks_path.read_bytes(), before)

    def test_doctor_and_rescue_check_mixed_legacy_group(self):
        files = {"SKILL.md": b"fixture", "references/agent-config/codex/AGENTS.global.md": b"baseline"}
        self.u.activate(self.config, files, self.u.make_manifest(files, "a" * 40))
        hooks_path = self.bootstrap.parent / "hooks.json"
        legacy = self.legacy_hook("SessionStart", windows=True)["hooks"][0]
        sibling = {"type": "command", "command": "echo retain"}
        group = {"matcher": "startup|resume|clear", "hooks": [sibling, legacy]}
        original = {"hooks": {"SessionStart": [group]}, "marker": "retain"}
        before = json.dumps(original).encode()
        hooks_path.write_bytes(before)
        output = io.StringIO()
        config = {**self.config, "bootstrap_sha256": self.u.digest(b"verified test bootstrap")}
        with patch.object(self.u, "load_config", return_value=config), redirect_stdout(output):
            self.assertEqual(self.u.main(["doctor"]), 2)
        checked = json.loads(output.getvalue())
        self.assertEqual(checked["global_instruction_status"], "HOOKS_INCOMPLETE")
        self.assertEqual(checked["hook_definitions"]["SessionStart"], "STALE_OWNED_HOOK")
        self.assertEqual(checked["hook_execution"], "NOT_VERIFIED")
        self.assertEqual(self.u.rescue_hooks(self.bootstrap.parent, check=True)["removed"], 1)
        self.assertEqual(hooks_path.read_bytes(), before)

        result = self.u.rescue_hooks(self.bootstrap.parent)
        self.assertEqual(result["status"], "RESCUED")
        self.assertEqual(Path(result["backup"]).read_bytes(), before)
        self.assertEqual(json.loads(hooks_path.read_bytes()), {
            "hooks": {"SessionStart": [{**group, "hooks": [sibling]}]}, "marker": "retain",
        })
        self.assertEqual(self.u.doctor(self.config)["global_instruction_status"], "READY_FOR_MANUAL_USE")

    def test_recovery_and_install_preserve_custom_platform_commands(self):
        hooks_path = self.bootstrap.parent / "hooks.json"
        for key in ("commandWindows", "command"):
            with self.subTest(key=key):
                group = self.legacy_hook("SessionStart", windows=True)
                group["hooks"][0][key] = "echo custom"
                before = json.dumps({"hooks": {"SessionStart": [group]}}, indent=2).encode()
                hooks_path.write_bytes(before)
                result = self.u.rescue_hooks(self.bootstrap.parent)
                self.assertEqual(result["status"], "REVIEW_REQUIRED")
                self.assertEqual(result["removed"], 0)
                self.assertEqual(hooks_path.read_bytes(), before)
        output = io.StringIO()
        files = {"SKILL.md": b"fixture", "references/agent-config/codex/AGENTS.global.md": b"baseline"}
        with patch.object(self.u, "fetch_revision", return_value=("a" * 40, self.root / "cache")), \
             patch.object(self.u, "bundle_from_git", return_value=files), redirect_stdout(output):
            exit_code = self.u.main(["install", "--codex-home", str(self.bootstrap.parent), "--skills-home", str(self.target.parent)])
        self.assertEqual(exit_code, 2)
        self.assertTrue(json.loads(output.getvalue())["review_required"])
        self.assertEqual(hooks_path.read_bytes(), before)
        self.assertEqual(self.u.doctor(self.config)["hook_definitions"]["SessionStart"], "REVIEW_REQUIRED")

    @unittest.skipUnless(sys.platform == "win32", "native unquoted Windows command")
    def test_unquoted_windows_legacy_path_is_recognized(self):
        script = Path(r"C:\Fixture\handbook-bootstrap\handbook_update.py")
        command = f"python -I {script} preflight --hook --event SessionStart"
        self.assertEqual(self.u.legacy_hook_status({"type": "command", "command": command}, "SessionStart", script), "OWNED")

    def test_hook_timeout_is_advisory_but_manual_timeout_is_error(self):
        with patch.object(self.u, "load_config", return_value=self.config), \
             patch.object(self.u, "refresh", side_effect=self.u.UpdateBlocked("preflight time budget exhausted")):
            stream = io.StringIO()
            with redirect_stdout(stream):
                code = self.u.main(["preflight", "--hook"])
            self.assertEqual(code, 0)
            result = json.loads(stream.getvalue())
            self.assertTrue(result["continue"])
            self.assertEqual(result, {"continue": True, "suppressOutput": True})
            stream = io.StringIO()
            with redirect_stdout(stream):
                code = self.u.main(["preflight"])
            self.assertEqual(code, 2)
            self.assertEqual(json.loads(stream.getvalue())["status"], "BLOCKED")

    def test_git_environment_cannot_rewrite_transport_or_read_prompt(self):
        # Replacing the mapping leaves the native process environment intact.
        # On Windows, restoring an empty value via os.environ can unset it.
        fixture_environment = {
            "PATH": "fixture-bin",
            "GIT_CONFIG_COUNT": "1",
            "GIT_CONFIG_KEY_0": "url.file:///tmp/.insteadOf",
            "GIT_CONFIG_VALUE_0": "https://",
            "GIT_SSH_COMMAND": "malicious",
            "GIT_CONFIG_GLOBAL": "/tmp/evil",
        }
        with patch.object(self.u.os, "environ", fixture_environment):
            environment = self.u.git_environment(self.bootstrap)
        self.assertNotIn("GIT_CONFIG_COUNT", environment)
        self.assertNotIn("GIT_SSH_COMMAND", environment)
        self.assertEqual(environment["PATH"], "fixture-bin")
        self.assertEqual(environment["GIT_CONFIG_GLOBAL"], self.u.os.devnull)
        self.assertEqual(environment["GIT_TERMINAL_PROMPT"], "0")
        self.assertEqual(environment["GIT_ALLOW_PROTOCOL"], "https")

    def test_hooks_merge_is_idempotent_and_preserves_unrelated_hooks(self):
        existing = {"hooks": {"SessionStart": [{"matcher": "startup", "hooks": [{"type": "command", "command": "echo user-hook"}]}]}, "custom": True}
        merged = self.u.merge_hooks(copy.deepcopy(existing), self.bootstrap / "handbook_update.py")
        self.assertEqual(merged["hooks"]["SessionStart"][0], existing["hooks"]["SessionStart"][0])
        self.assertTrue(merged["custom"])
        self.assertEqual(self.u.merge_hooks(copy.deepcopy(merged), self.bootstrap / "handbook_update.py"), merged)
        self.assertNotIn("UserPromptSubmit", merged["hooks"])
        self.assertEqual(len(merged["hooks"]["SessionStart"]), 1)
        self.assertNotIn("SubagentStart", merged["hooks"])
        with self.assertRaises(self.u.UpdateBlocked):
            self.u.merge_hooks({"hooks": []}, self.bootstrap / "handbook_update.py")

    def test_reinstall_removes_old_hooks_and_does_not_reenroll(self):
        script = self.bootstrap / "handbook_update.py"
        old = {"hooks": {
            "SessionStart": [self.legacy_hook("SessionStart")],
            "UserPromptSubmit": [self.legacy_hook("UserPromptSubmit")],
        }}
        with patch("sys.executable", "/new/python"):
            merged = self.u.merge_hooks(old, script)
        self.assertEqual(merged["hooks"], {})
        self.assertEqual(self.u.merge_hooks(copy.deepcopy(merged), script), merged)

    def test_override_is_reported_and_user_agents_file_is_not_replaced(self):
        self.snapshot()
        agents = self.bootstrap.parent / "AGENTS.md"; agents.write_text("my instructions")
        override = self.bootstrap.parent / "AGENTS.override.md"; override.write_text("higher priority")
        state = self.u.doctor(self.config)
        self.assertEqual(state["global_instruction_status"], "SHADOWED")
        self.assertEqual(agents.read_text(), "my instructions")

    def test_missing_extra_and_immutable_snapshot_drift_are_blocked(self):
        self.snapshot()
        extra = self.target / "custom.txt"; extra.write_text("user file")
        with self.assertRaises(self.u.UpdateBlocked):
            self.u.verify_installed(self.config)
        extra.unlink()
        state = self.u.verify_installed(self.config)
        (Path(state["snapshot"]) / "SKILL.md").write_text("edited immutable snapshot")
        with self.assertRaises(self.u.UpdateBlocked):
            self.u.verify_installed(self.config)

    def test_interrupted_activation_rolls_back_without_losing_either_copy(self):
        self.snapshot()
        old = self.u.verify_installed(self.config)
        real_replace = self.u.os.replace
        def interrupt(source, destination):
            if Path(source).name.startswith(".handbook-stage-") and Path(destination) == self.target:
                raise SystemExit("power loss")
            return real_replace(source, destination)
        files = {"SKILL.md": b"new"}
        with patch.object(self.u.os, "replace", side_effect=interrupt):
            with self.assertRaises(SystemExit):
                self.u.activate(self.config, files, self.u.make_manifest(files, "b" * 40))
        self.assertTrue((self.bootstrap / "activation.json").exists())
        self.u.recover_activation(self.config)
        self.assertEqual(self.u.verify_installed(self.config), old)
        self.assertEqual((Path(old["snapshot"]) / "SKILL.md").read_text(), "old")
        self.assertTrue(list(self.target.parent.glob(".handbook-stage-*/SKILL.md")))

    def test_rollback_retains_journal_while_previous_immutable_snapshot_is_missing(self):
        self.snapshot()
        old = self.u.verify_installed(self.config)
        snapshot = Path(old["snapshot"])
        held = self.root / "retained-snapshot"
        state = self.bootstrap / "state.json"
        write = self.u.atomic_write

        def interrupt_state_write(path, data):
            if path == state:
                raise SystemExit("interrupted before publishing state")
            write(path, data)

        files = {"SKILL.md": b"candidate"}
        with patch.object(self.u, "atomic_write", side_effect=interrupt_state_write), self.assertRaises(SystemExit):
            self.u.activate(self.config, files, self.u.make_manifest(files, "b" * 40))
        journal = self.bootstrap / "activation.json"
        original_journal = journal.read_bytes()
        backup = Path(json.loads(original_journal)["backup"])

        for backup_restored in (False, True):
            if backup_restored:
                with patch.object(self.u, "atomic_write", side_effect=interrupt_state_write), self.assertRaises(SystemExit):
                    self.u.recover_activation(self.config)
            snapshot.rename(held)
            with self.assertRaises(self.u.UpdateBlocked):
                self.u.recover_activation(self.config)
            self.assertEqual(journal.read_bytes(), original_journal)
            self.assertEqual(json.loads(state.read_bytes()), old)
            self.assertEqual(backup.exists(), not backup_restored)
            self.assertEqual((self.target / "SKILL.md").read_bytes(), b"old" if backup_restored else b"candidate")
            held.rename(snapshot)

        self.u.recover_activation(self.config)
        self.assertEqual(self.u.verify_installed(self.config), old)
        self.assertFalse(journal.exists())

    def test_windows_paths_do_not_create_any_automatic_hook(self):
        script = Path("C:/Users/O'Brien & Co/handbook_update.py")
        hooks = self.u.merge_hooks({}, script)
        self.assertEqual(hooks["hooks"], {})

    def test_hook_failure_warns_without_blocking_or_reading_prompt(self):
        stream = io.StringIO()
        with redirect_stdout(stream), patch("sys.stdin") as stdin:
            stdin.read.side_effect = AssertionError("must not read prompt")
            code = self.u.main(["preflight", "--hook", "--event", "SessionStart", "--config", str(self.root / "missing.json")])
        self.assertEqual(code, 0)
        output = json.loads(stream.getvalue())
        self.assertTrue(output["continue"])
        self.assertNotIn("decision", output)
        self.assertNotIn("stopReason", output)
        self.assertEqual(output, {"continue": True, "suppressOutput": True})

    def test_partial_snapshot_is_not_published_and_same_revision_can_retry(self):
        self.snapshot()
        previous = self.u.verify_installed(self.config)
        files = {"SKILL.md": b"new", "references/README.md": b"new readme"}
        manifest = self.u.make_manifest(files, "b" * 40)
        real_write = self.u.write_snapshot
        def interrupt(path, contents, metadata):
            if path.parent == self.bootstrap / "snapshots":
                path.mkdir()
                (path / "SKILL.md").write_bytes(contents["SKILL.md"])
                raise SystemExit("power loss during snapshot construction")
            return real_write(path, contents, metadata)
        with patch.object(self.u, "write_snapshot", side_effect=interrupt):
            with self.assertRaises(SystemExit):
                self.u.activate(self.config, files, manifest)
        self.assertEqual(self.u.verify_installed(self.config), previous)
        self.assertFalse((self.bootstrap / "activation.json").exists())
        result = self.u.activate(self.config, files, manifest)
        self.assertEqual(result["revision"], "b" * 40)
        self.assertEqual((Path(result["snapshot"]) / "references/README.md").read_bytes(), b"new readme")

    def test_candidate_contract_rejects_missing_runtime_catalog_drift_and_malformed_types(self):
        original = self.u.local_bundle(ROOT)
        self.u.validate_candidate(original)
        cases = []
        files = dict(original)
        files.pop("references/automation/engineering_context/__main__.py")
        cases.append(("missing runtime entrypoint", files))
        files = dict(original)
        files.pop("references/automation/engineering_context/visual_directions.py")
        cases.append(("missing visual module", files))
        files = dict(original)
        files.pop("references/machine-readable/visual-directions.v1.json")
        cases.append(("missing visual registry", files))
        files = dict(original)
        files["references/machine-readable/visual-directions.v1.json"] = b"{invalid JSON"
        cases.append(("malformed visual registry", files))
        files = dict(original)
        registry_path = "references/machine-readable/visual-directions.v1.json"
        visual = json.loads(files[registry_path]); visual["default_by_surface"]["public-site"] = "glassmorphism"
        files[registry_path] = self.u.json_bytes(visual)
        cases.append(("wrong visual default scope", files))
        files = dict(original)
        visual = json.loads(files[registry_path]); visual["surfaces"].remove("internal-console")
        files[registry_path] = self.u.json_bytes(visual)
        cases.append(("missing internal console surface", files))
        files = dict(original)
        visual = json.loads(files[registry_path]); visual["directions"][1]["aliases"].append("glassmorphism")
        files[registry_path] = self.u.json_bytes(visual)
        cases.append(("ambiguous visual aliases", files))
        files = dict(original)
        visual = json.loads(files[registry_path]); visual["directions"][1]["aliases"].append("\u0301")
        files[registry_path] = self.u.json_bytes(visual)
        cases.append(("blank normalized visual alias", files))
        files = dict(original)
        catalog = "references/machine-readable/catalog.yaml"
        files[catalog] = files[catalog].replace(b"status: active", b"status: retired", 1)
        cases.append(("catalog drift", files))
        for path in ("manifest.json", "discovery.json", "planning.json"):
            files = dict(original)
            files["references/machine-readable/compiled/" + path] = b"[]"
            cases.append(("non-object " + path, files))
        for name, files in cases:
            with self.subTest(case=name), self.assertRaises(self.u.UpdateBlocked):
                self.u.validate_candidate(files)

    def test_candidate_text_hashes_match_compiler_newline_handling(self):
        files = self.u.local_bundle(ROOT)
        catalog = "references/machine-readable/catalog.yaml"
        source = "references/standards/privacy-data-handling-baseline.md"
        for path in (catalog, source):
            files[path] = files[path].replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
        self.u.validate_candidate(files)
        digest_with_crlf = self.u.make_manifest(files, "a" * 40)["files"]

        files[source] = files[source].replace(b"\r\n", b"\n")
        self.u.validate_candidate(files)
        self.assertNotEqual(self.u.make_manifest(files, "a" * 40)["files"], digest_with_crlf)

        files[source] += b"\nAdditional source text.\n"
        with self.assertRaisesRegex(self.u.UpdateBlocked, "canonical source/index drift"):
            self.u.validate_candidate(files)

    def test_every_executable_model_selector_rejects_luna(self):
        original = self.u.local_bundle(ROOT)
        self.u.validate_candidate(original)
        path = "references/machine-readable/agent-runtime-routing.v1.json"
        for field in ("preferred", "backstop", "tier", "route", "fallback"):
            files = dict(original); runtime = json.loads(files[path])
            if field == "preferred":
                runtime["cheap_implementer"]["current_preferred_model"] = "gpt-6-luna"
            elif field == "backstop":
                runtime["spawn_configuration"]["backstop_model"] = "gpt-6-luna"
            elif field == "tier":
                runtime["model_routing"]["current_tiers"]["efficient"] = "gpt-6-luna"
            elif field == "route":
                runtime["model_routing"]["routes"][0]["model"] = "gpt-6-luna"
            else:
                runtime["model_routing"]["fallback_models"] = ["gpt-6-luna"]
            files[path] = self.u.json_bytes(runtime)
            with self.subTest(field=field), self.assertRaisesRegex(self.u.UpdateBlocked, "Luna"):
                self.u.validate_candidate(files)

    def test_candidate_rejects_wrong_nested_collection_types(self):
        original = self.u.local_bundle(ROOT)
        self.u.validate_candidate(original)
        manifest_path = "references/machine-readable/compiled/manifest.json"
        cases = (("artifact_hashes", []), ("documents", None), ("routes", []))
        for field, value in cases:
            files = dict(original)
            manifest = json.loads(files[manifest_path])
            if field == "artifact_hashes":
                manifest[field] = value
            elif field == "documents":
                path = "references/machine-readable/compiled/discovery.json"
                index = json.loads(files[path]); index[field] = value
                index["index_hash"] = self.u.stable_hash({key: item for key, item in index.items() if key != "index_hash"})
                files[path] = self.u.json_bytes(index)
                manifest["discovery_hash"] = index["index_hash"]
                manifest["artifact_hashes"]["discovery.json"] = self.u.stable_hash(index)
            else:
                path = "references/machine-readable/agent-runtime-routing.v1.json"
                runtime = json.loads(files[path]); runtime["model_routing"]["routes"] = {"invalid": "route"}
                files[path] = self.u.json_bytes(runtime)
            files[manifest_path] = self.u.json_bytes(manifest)
            with self.subTest(field=field), self.assertRaises(self.u.UpdateBlocked):
                self.u.validate_candidate(files)

    def test_malformed_candidate_returns_structured_hook_block(self):
        files = self.u.local_bundle(ROOT)
        files["references/machine-readable/compiled/manifest.json"] = b"[]"
        output = io.StringIO()
        with patch.object(self.u, "load_config", return_value=self.config), patch.object(self.u, "refresh", side_effect=lambda *_a, **_kw: self.u.validate_candidate(files)), redirect_stdout(output):
            code = self.u.main(["preflight", "--hook", "--event", "SessionStart"])
        self.assertEqual(code, 0)
        result = json.loads(output.getvalue())
        self.assertTrue(result["continue"])
        self.assertNotIn("stopReason", result)
        self.assertEqual(result, {"continue": True, "suppressOutput": True})

    def test_only_network_unavailability_can_use_offline_fallback(self):
        for message, expected in (
            ("Could not resolve host: github.com", self.u.NetworkUnavailable),
            ("Failed to connect to github.com port 443: Connection timed out", self.u.NetworkUnavailable),
            ("SSL certificate problem: unable to get local issuer certificate", self.u.UpdateBlocked),
            ("fatal: fsck error in packed object", self.u.UpdateBlocked),
            ("fatal: couldn't find remote ref refs/heads/main", self.u.UpdateBlocked),
            ("fatal: Authentication failed", self.u.UpdateBlocked),
            ("unclassified fetch failure", self.u.UpdateBlocked),
        ):
            result = subprocess.CompletedProcess(["git", "fetch"], 128, stdout=b"", stderr=message.encode())
            with self.subTest(message=message), patch.object(self.u, "prepare_cache", return_value=self.root / "cache"), patch.object(self.u, "git_command", return_value=result), self.assertRaises(expected):
                self.u.fetch_revision(self.config)

    def test_doctor_separates_files_hook_definitions_and_unobserved_execution(self):
        self.snapshot()
        result = self.u.doctor(self.config)
        self.assertEqual(result.get("global_baseline"), "MISSING")
        self.assertEqual(result.get("hook_definitions"), {"SessionStart": "REMOVED", "UserPromptSubmit": "REMOVED"})
        self.assertFalse(result["auto_update"])
        self.assertEqual(result["hook_trust_and_client_support"], "NOT_APPLICABLE_MANUAL_MODE")
        self.assertEqual(result["hook_inventory_scope"], "USER_HOOKS_JSON_ONLY")
        self.assertNotEqual(result["global_instruction_status"], "FRESH_BASELINE_VIA_HOOK")

    def test_doctor_reports_pending_activation_without_recovering(self):
        files = {"SKILL.md": b"# Test skill", "references/agent-config/codex/AGENTS.global.md": b"# Test baseline"}
        manifest = self.u.make_manifest(files, "a" * 40)
        digest = self.u.digest(self.u.json_bytes(manifest))
        snapshot = self.bootstrap / "snapshots" / ("a" * 40 + "-" + digest[:12])
        self.u.write_snapshot(snapshot, files, manifest)
        self.u.write_snapshot(self.target, files, manifest)
        state = {"schema": "handbook-state/v2", "revision": "a" * 40,
                 "manifest_sha256": digest, "snapshot": str(snapshot)}
        state_bytes = self.u.json_bytes(state)
        (self.bootstrap / "state.json").write_bytes(state_bytes)
        journal = self.bootstrap / "activation.json"

        config = {**self.config, "bootstrap_sha256": self.u.digest(b"verified test bootstrap")}
        with patch.object(self.u, "load_config", return_value=config), \
                patch.object(self.u, "recover_activation") as recover, \
                patch.object(self.u, "update_lock") as lock, patch.object(self.u, "fetch_revision") as fetch:
            for pending in (False, True):
                with self.subTest(pending=pending):
                    if pending:
                        journal.write_bytes(b'{"target":')
                    output = io.StringIO()
                    with redirect_stdout(output):
                        self.assertEqual(self.u.main(["doctor"]), 2 if pending else 0)
                    result = json.loads(output.getvalue())
                    self.assertEqual(result["status"], "VERIFIED_LOCAL")
                    self.assertEqual(result["revision"], state["revision"])
                    self.assertEqual(result["snapshot"], state["snapshot"])
                    self.assertEqual(result["global_instruction_status"],
                                     "ACTIVATION_PENDING" if pending else "READY_FOR_MANUAL_USE")
                    self.assertEqual(result["activation_journal_status"],
                                     "PENDING_RECOVERY" if pending else "NOT_OBSERVED")
                    self.assertEqual(result["remote_checked"], False)
                    if pending:
                        self.assertIn("recovery procedure", result["activation_journal_recovery"])
                        self.assertEqual(journal.read_bytes(), b'{"target":')
                    self.assertEqual((self.bootstrap / "state.json").read_bytes(), state_bytes)
            recover.assert_not_called()
            lock.assert_not_called()
            fetch.assert_not_called()

    def test_override_added_after_install_blocks_refresh_without_fetching(self):
        self.snapshot()
        (self.bootstrap.parent / "AGENTS.override.md").write_text("new override")
        with patch.object(self.u, "fetch_revision") as fetch:
            with self.assertRaisesRegex(self.u.UpdateBlocked, "override|shadows"):
                self.u.refresh(self.config)
        fetch.assert_not_called()

    def git(self, repo, *args):
        result = subprocess.run(["git", "-c", "user.name=Handbook test", "-c", "user.email=handbook-test@example.invalid", "-C", str(repo), *args], capture_output=True, check=True)
        return result.stdout.decode().strip()

    def test_real_git_fast_forward_accepts_only_ancestry(self):
        repo = self.root / "history"; repo.mkdir()
        self.git(repo, "init", "-b", "main")
        source = repo / "file.txt"; source.write_text("a")
        self.git(repo, "add", "."); self.git(repo, "commit", "-m", "first")
        first = self.git(repo, "rev-parse", "HEAD")
        source.write_text("b"); self.git(repo, "commit", "-am", "second")
        second = self.git(repo, "rev-parse", "HEAD")
        self.u.require_fast_forward(self.config, repo / ".git", first, second)
        with self.assertRaisesRegex(self.u.UpdateBlocked, "rewound"):
            self.u.require_fast_forward(self.config, repo / ".git", second, first)
        self.git(repo, "checkout", "-b", "divergent", first)
        source.write_text("c"); self.git(repo, "commit", "-am", "divergent")
        branch = self.git(repo, "rev-parse", "HEAD")
        with self.assertRaises(self.u.UpdateBlocked):
            self.u.require_fast_forward(self.config, repo / ".git", second, branch)

    def test_dedicated_git_cache_rejects_config_rewrites_and_symlinks(self):
        cache = self.u.prepare_cache(self.config)
        (cache / "config").write_text('[url "file:///tmp/"]\n insteadOf = https://\n')
        with self.assertRaisesRegex(self.u.UpdateBlocked, "configuration drift"):
            self.u.prepare_cache(self.config)
        (cache / "config").write_bytes(self.u.CACHE_CONFIG)
        outside = self.root / "outside"; outside.write_text("not a Git ref")
        (cache / "FETCH_HEAD").symlink_to(outside)
        with self.assertRaises(self.u.UpdateBlocked):
            self.u.prepare_cache(self.config)

    def test_real_git_bundle_materializes_objects_and_rejects_stale_artifacts(self):
        repo = self.root / "source"
        shutil.copytree(ROOT, repo, ignore=shutil.ignore_patterns(".git", "__pycache__"))
        self.git(repo, "init", "-b", "main"); self.git(repo, "add", "."); self.git(repo, "commit", "-m", "candidate")
        revision = self.git(repo, "rev-parse", "HEAD")
        files = self.u.bundle_from_git(self.config, repo / ".git", revision)
        self.assertIn("references/machine-readable/compiled/discovery.json", files)
        # Worktree changes cannot alter the pinned Git object snapshot.
        (repo / "README.md").write_text("dirty worktree")
        self.assertEqual(files, self.u.bundle_from_git(self.config, repo / ".git", revision))
        self.git(repo, "commit", "-am", "stale source")
        with self.assertRaisesRegex(self.u.UpdateBlocked, "source/index drift"):
            self.u.bundle_from_git(self.config, repo / ".git", self.git(repo, "rev-parse", "HEAD"))

    def test_refresh_does_not_replace_local_copy_on_divergent_history(self):
        self.snapshot()
        previous = self.u.verify_installed(self.config)
        with (
            patch.object(self.u, "fetch_revision", return_value=("b" * 40, self.root / "cache")),
            patch.object(self.u, "require_fast_forward", side_effect=self.u.UpdateBlocked("divergent")),
            patch.object(self.u, "activate") as activate,
        ):
            result = self.u.refresh(self.config)
        self.assertEqual(result["status"], "STALE_REJECTED")
        self.assertFalse(result["remote_checked"])
        self.assertEqual(result["rejected_reason"], "divergent")
        self.assertEqual(result["revision"], previous["revision"])
        self.assertEqual(self.u.verify_installed(self.config), previous)
        activate.assert_not_called()
        self.assertEqual((self.target / "SKILL.md").read_text(), "old")

    def test_manual_installer_cannot_replace_enrolled_target(self):
        self.snapshot()
        with patch.object(self.u, "local_bundle", return_value={"SKILL.md": b"manual replacement"}):
            with self.assertRaisesRegex(self.u.UpdateBlocked, "enrolled"):
                self.u.manual_bundle(ROOT, self.target.parent, backup_existing=True)
        self.assertEqual((self.target / "SKILL.md").read_text(), "old")

    def test_pinned_install_rejects_non_commit_pins_before_creating_homes(self):
        codex_home = self.root / "new-codex"
        skills_home = self.root / "new-skills"
        with patch.object(self.u, "fetch_revision") as fetch:
            for bad_pin in ("main", "a" * 39, "z" * 40, "a" * 41):
                with self.subTest(pin=bad_pin), self.assertRaisesRegex(self.u.UpdateBlocked, "full 40-character"):
                    self.u.install(codex_home, skills_home, expected_revision=bad_pin)
        fetch.assert_not_called()
        self.assertFalse(codex_home.exists())
        self.assertFalse(skills_home.exists())

    def test_pinned_install_leaves_unmanaged_skill_when_main_moved(self):
        self.target.mkdir(parents=True)
        (self.target / "SKILL.md").write_bytes(b"Personal skill content")
        with (
            patch.object(self.u, "fetch_revision", return_value=("b" * 40, self.root / "cache")),
            self.assertRaisesRegex(self.u.UpdateBlocked, "expected canonical main"),
        ):
            self.u.install(self.bootstrap.parent, self.target.parent, backup_existing=True, expected_revision="a" * 40)
        self.assertEqual((self.target / "SKILL.md").read_bytes(), b"Personal skill content")
        for relative in ("state.json", "config.json", "handbook_update.py", "backups"):
            self.assertFalse((self.bootstrap / relative).exists(), relative)

    def test_pinned_install_rejects_moved_main_before_recovery_or_activation(self):
        self.snapshot()
        expected = "a" * 40
        fetched = "b" * 40
        manifest = self.target / "install-manifest.json"
        state = self.bootstrap / "state.json"
        script = self.bootstrap / "handbook_update.py"
        script.write_bytes(b"previous bootstrap")
        config = self.bootstrap / "config.json"
        config.write_bytes(self.u.json_bytes(self.config))
        hooks = self.bootstrap.parent / "hooks.json"
        hooks.write_bytes(b"{}\n")
        pinned_manifest = Path(json.loads(state.read_bytes())["snapshot"]) / manifest.name
        prior = {path: path.read_bytes() for path in (manifest, state, script, config, hooks, pinned_manifest)}
        output = io.StringIO()
        with (
            patch.object(self.u, "fetch_revision", return_value=(fetched, self.root / "cache")),
            patch.object(self.u, "recover_activation") as recover,
            patch.object(self.u, "bundle_from_git") as bundle,
            patch.object(self.u, "activate") as activate,
            redirect_stdout(output),
        ):
            code = self.u.main([
                "install", "--codex-home", str(self.bootstrap.parent),
                "--skills-home", str(self.target.parent), "--expected-revision", expected,
            ])
        self.assertEqual(code, 2, output.getvalue())
        result = json.loads(output.getvalue())
        self.assertEqual(result["status"], "BLOCKED")
        self.assertIn(expected, result["reason"])
        self.assertIn(fetched, result["reason"])
        recover.assert_not_called()
        bundle.assert_not_called()
        activate.assert_not_called()
        self.assertEqual((self.target / "SKILL.md").read_bytes(), b"old")
        self.assertEqual({path: path.read_bytes() for path in prior}, prior)

    def test_pinned_install_requires_explicit_recovery_before_fetching(self):
        self.snapshot()
        journal = self.bootstrap / "activation.json"
        journal.write_bytes(b"pending recovery fixture")
        state = self.bootstrap / "state.json"
        prior_state = state.read_bytes()
        with (
            patch.object(self.u, "fetch_revision") as fetch,
            patch.object(self.u, "recover_activation") as recover,
            self.assertRaisesRegex(self.u.UpdateBlocked, "activation recovery is pending"),
        ):
            self.u.install(self.bootstrap.parent, self.target.parent, expected_revision="a" * 40)
        fetch.assert_not_called()
        recover.assert_not_called()
        self.assertEqual(journal.read_bytes(), b"pending recovery fixture")
        self.assertEqual(state.read_bytes(), prior_state)
        self.assertEqual((self.target / "SKILL.md").read_bytes(), b"old")

    def test_complete_enrollment_preserves_user_configuration_and_runs_installed_doctor(self):
        repo = self.root / "enrollment-source"
        shutil.copytree(ROOT, repo, ignore=shutil.ignore_patterns(".git", "__pycache__"))
        self.git(repo, "init", "-b", "main"); self.git(repo, "add", "."); self.git(repo, "commit", "-m", "enrollment candidate")
        revision = self.git(repo, "rev-parse", "HEAD")
        agents = self.bootstrap.parent / "AGENTS.md"; agents.write_text("personal instructions")
        hooks_path = self.bootstrap.parent / "hooks.json"
        user_group = {"hooks": [{"type": "command", "command": "echo user-hook"}]}
        hooks_path.write_text(json.dumps({"hooks": {"UserPromptSubmit": [user_group]}}))
        self.target.mkdir(parents=True)
        (self.target / "SKILL.md").write_text("old unmanaged personal skill")
        with patch.object(self.u, "fetch_revision", return_value=(revision, repo / ".git")):
            result = self.u.install(self.bootstrap.parent, self.target.parent, backup_existing=True,
                                    expected_revision=revision.upper())
        self.git(repo, "commit", "--allow-empty", "-m", "next release")
        advanced = self.git(repo, "rev-parse", "HEAD")
        altered = self.root / "altered-bootstrap.py"
        altered.write_bytes(Path(self.u.__file__).read_bytes() + b"\n# unreviewed checkout edit\n")
        with patch.object(self.u, "fetch_revision", return_value=(advanced, repo / ".git")):
            with (
                patch.object(self.u, "__file__", str(altered)),
                self.assertRaisesRegex(self.u.UpdateBlocked, "executing bootstrap differs"),
            ):
                self.u.install(self.bootstrap.parent, self.target.parent, expected_revision=advanced)
            self.assertEqual(self.u.verify_installed(self.config)["revision"], revision)
            again = self.u.install(self.bootstrap.parent, self.target.parent, expected_revision=advanced)
        self.assertEqual(result["revision"], revision)
        self.assertEqual(again["revision"], advanced)
        self.u.verify_snapshot(Path(result["snapshot"]), result["manifest_sha256"])
        self.assertEqual(agents.read_text(), "personal instructions")
        hooks = json.loads(hooks_path.read_text())["hooks"]
        self.assertEqual(len(hooks["UserPromptSubmit"]), 1)
        self.assertEqual(hooks["UserPromptSubmit"][0], user_group)
        self.assertTrue(any(p.read_text() == "old unmanaged personal skill" for p in (self.bootstrap / "backups").glob("*/SKILL.md")))
        script = self.bootstrap / "handbook_update.py"
        checked = subprocess.run([sys.executable, "-I", str(script), "doctor"], capture_output=True, text=True)
        self.assertEqual(checked.returncode, 0, checked.stdout + checked.stderr)
        diagnosed = json.loads(checked.stdout)
        self.assertEqual(diagnosed["status"], "VERIFIED_LOCAL")
        self.assertEqual(diagnosed["global_instruction_status"], "READY_FOR_MANUAL_USE")
        self.assertEqual(diagnosed["hook_definitions"], {"SessionStart": "REMOVED", "UserPromptSubmit": "REMOVED"})
        self.assertEqual(diagnosed["hook_execution"], "NOT_CONFIGURED")
        self.assertEqual(diagnosed["revision"], advanced)
        self.assertEqual(diagnosed["bootstrap_sha256"], self.u.digest(script.read_bytes()))

        config_path = self.bootstrap / "config.json"
        config = json.loads(config_path.read_bytes())
        config["bootstrap_sha256"] = "0" * 64
        config_path.write_bytes(self.u.json_bytes(config))
        rejected = subprocess.run([sys.executable, "-I", str(script), "doctor"], capture_output=True, text=True)
        self.assertEqual(rejected.returncode, 2, rejected.stdout + rejected.stderr)
        blocked = json.loads(rejected.stdout)
        self.assertEqual(blocked["status"], "BLOCKED")
        self.assertNotIn("bootstrap_sha256", blocked)
        self.assertEqual(script.read_bytes(), Path(self.u.__file__).read_bytes())
        self.assertFalse(result["auto_update"])


if __name__ == "__main__":
    unittest.main()
