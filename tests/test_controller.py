"""Application-level probes, all I/O confined to fixtures and temporary state."""
from contextlib import ExitStack, redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from alisa_cli import ROOT, state, firmware, contracts


class PrivateStore(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for key in ("BASE_HOME", "HOME"):
            value = patch.object(state, key, self.root)
            value.start()
            self.addCleanup(value.stop)

    def test_isolated_default_and_private_settings(self):
        config = state.defaults("native")
        config.update(host="192.0.2.1")
        state.save(config)
        config["phrases"]["open"] = "новая фраза"
        self.assertNotEqual(config, state.load("native"))
        if sys.platform != "win32":
            self.assertEqual(state.config_path("native").stat().st_mode & 0o777, 0o600)
        self.assertFalse(state.load("bridge")["host"])
        with self.assertRaises(ValueError):
            state.save(dict(config, password="synthetic"))
        with self.assertRaises(ValueError):
            state.save(dict(config, port=True))
        before = state.config_path("native").read_bytes()
        with patch("os.replace", side_effect=OSError("interrupted")), self.assertRaises(OSError):
            state.save(config)
        self.assertEqual(state.config_path("native").read_bytes(), before)
        self.assertFalse(list(self.root.rglob(".pending-*")))

    def test_profile_links(self):
        if sys.platform == "win32":
            self.skipTest("POSIX symlink fixture")
        (self.root / "devices").symlink_to(self.root, target_is_directory=True)
        with self.assertRaises(ValueError):
            state.profile("a" * 32)
        with self.assertRaises(ValueError):
            state.profile("../state")

    def test_commands(self):
        self.assertEqual(state.normalize_phrase("АЛИСА, СЧЁТ 42, пожалуйста!"), "счет 42")
        self.assertEqual(len(state.normalize_phrase("я" * 100).encode()), 200)
        for value in ("я" * 101, "", "Алиса!", 4):
            with self.assertRaises(ValueError):
                state.normalize_phrase(value)
        with self.assertRaises(ValueError):
            state.command_file(dict(state.DEFAULT_PHRASES, new="Алиса, открой чат"))

    def test_board_identity_is_not_inferred_from_soc(self):
        pair = [firmware.MAIND, firmware.VQE]
        self.assertEqual(firmware.classify("amlogic,axg", pair)["firmware_status"], "unsupported-model")
        self.assertEqual(firmware.classify(b"Yandex,prune\x00vendor", pair)["model"], "lite2")
        self.assertEqual(firmware.classify("Yandex,station-midi", pair)["firmware_status"], "unverified")
        self.assertIsNone(firmware.classify("yandex,bergamot-evt10", pair)["model"])

    def test_capture_is_allowlisted(self):
        value = contracts.capture_report({"phase": "active", "account": "private",
            "audio": {"sent": True, "channel_open": True, "transcript": "private"},
            "native": {"focus_ready": False, "commands": 5}, "error": "private"})
        self.assertEqual(value, {"phase": "active", "channel_open": True, "commands": 5, "error": "other"})


class StationFixture:
    """An in-memory station. No shell is invoked by this double."""
    def __init__(self):
        self.files = {}
        self.revision = 5
        self.fail_at = None
        self.uploads = 0

    def text(self, command, **kwargs):
        if command.endswith(" info"):
            return json.dumps({"audio_pipeline_revision": self.revision})
        if command.endswith("launch.json"):
            return json.dumps({"nodes": [{"tasks": [{"arg": [arg]} for arg in ("--platformd", "--mediad")]}]})
        if command.endswith("quasar.cfg"):
            params = {name: {"gstPipeline": "appsrc name=stream-src ! {SINK}"}
                      for name in ("PCM_STREAM", "OPUS_STREAM")}
            return json.dumps({"audioclient": {"controller": {"playbackParams": params}}})
        if command.startswith("df -Pk"):
            return "/dev/test 500000 100 499900 1% /data\nMEM\n123456\n"
        if command.startswith("for f in"):
            return "\n".join(f"{p}\t{len(b)}\t{hashlib.sha256(b).hexdigest()}"
                             for p, b in self.files.items() if p in command)
        raise AssertionError(command)

    def run(self, cmd, **kwargs):
        if cmd.startswith("cat "):
            key = cmd[4:]
            return subprocess.CompletedProcess([], int(key not in self.files), self.files.get(key, b""))
        if cmd.startswith("rm -f "):
            self.files.pop(cmd[6:], None)
        elif not cmd.startswith("test ! -e "):
            raise AssertionError(cmd)
        return subprocess.CompletedProcess([], 0, b"")

    def put(self, path, data, mode=0o600):
        self.uploads += 1
        if self.uploads == self.fail_at:
            raise OSError("interrupted")
        self.files[path] = data


@unittest.skipUnless((ROOT / "runtime.json").is_file(), "prepare the runtime for integration tests")
class Application(unittest.TestCase):
    def setUp(self):
        from alisa_cli import cli, install, runtime, storage
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.home = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        self.cli, self.install, self.runtime = cli, install, runtime
        self.unit = StationFixture()
        self.cfg = dict(state.defaults("native"), host="192.0.2.3")
        for module in (install, storage, state, runtime):
            stack.enter_context(patch.object(module, "HOME", self.home))
        stack.enter_context(patch.object(state, "BASE_HOME", self.home))
        for module in (install, runtime, storage):
            stack.enter_context(patch.object(module, "Station", return_value=self.unit))
        stack.enter_context(patch.object(install, "require", return_value={"model": "lite2", "ok": True}))
        stack.enter_context(patch.object(install, "status", return_value={"phase": "stopped"}))

    def test_spec_contracts(self):
        output = io.StringIO()
        with redirect_stdout(output):
            self.assertEqual(contracts.selftest(), 0)
        self.assertEqual(json.loads(output.getvalue()), {"examples": 44, "failed": []})

    def test_dry_run_install_repeat_keep_sessions(self):
        local = self.install.install(self.cfg, dry_run=True)
        self.assertEqual(local["verified_files"], 35)
        self.assertFalse(self.unit.files)
        self.assertFalse(self.cfg["installed"])
        self.assertFalse(list(self.home.iterdir()))
        self.assertEqual(self.install.install(self.cfg, activate=False)["files_updated"], 35)
        self.assertEqual(state.load("native")["native_bundle"], self.cfg["native_bundle"])
        self.assertEqual(self.install.install(self.cfg, activate=False)["files_updated"], 0)

    def test_rollback_on_transfer_or_after_activation_check(self):
        initial = {self.runtime.NATIVE + "/state/settings.json": b"private fixture",
                   self.runtime.NATIVE + "/bin/alisa-standalone": b"old",
                   self.runtime.NATIVE + "/commands.txt": b"previous"}
        for fail, revision, error in ((8, 5, OSError), (None, 4, RuntimeError)):
            with self.subTest(fail=fail):
                self.unit.files = initial.copy()
                self.unit.fail_at = fail
                self.unit.revision = revision
                with self.assertRaises(error):
                    self.install.install(self.cfg, activate=False)
                self.assertEqual(self.unit.files, initial)
                self.assertFalse(self.cfg["installed"])

    def test_wrong_ssh_status_is_never_an_absent_file(self):
        with patch.object(self.unit, "run", return_value=subprocess.CompletedProcess([], 255)):
            with self.assertRaises(RuntimeError):
                self.install.install(self.cfg, activate=False)
        self.assertEqual(self.unit.uploads, 0)

    def test_verify_requires_text_and_nine_real_blocks(self):
        from alisa_cli import verification
        self.assertFalse(verification.audible({"audible_blocks": 100}))
        self.assertFalse(verification.audible({"audible_blocks": 8, "assistant_text_seen": True}))
        events = [{"agent_connected": True}, {"phase": "active"},
                  {"audio": {"assistant_text_seen": True, "audible_blocks": 9}}, {}]
        with patch.object(self.runtime, "native_action") as action, \
                patch.object(self.runtime, "status", side_effect=events), patch.object(verification.time, "sleep"):
            self.assertTrue(verification.verify(self.cfg)["real_reply_verified"])
            self.assertEqual([x.args[1] for x in action.call_args_list], ["open", "check", "close"])

    def test_verify_releases_failed_call(self):
        with patch.object(self.runtime, "native_action") as action, \
                patch.object(self.runtime, "status", side_effect=[{"agent_connected": True}, {"error": "private"}]):
            with self.assertRaisesRegex(RuntimeError, "Ошибка голосового сервиса"):
                self.cli.verify(self.cfg)
            self.assertEqual(action.call_args.args[1], "close")

    def test_verify_never_ends_an_existing_conversation(self):
        with patch.object(self.runtime, "native_action") as action, \
                patch.object(self.runtime, "status", return_value={"phase": "active", "agent_connected": True}):
            with self.assertRaises(RuntimeError):
                self.cli.verify(self.cfg)
            action.assert_not_called()

    def test_install_will_not_stop_an_active_call(self):
        with patch.object(self.install, "status", return_value={"phase": "connecting"}), \
                patch.object(self.install, "stop") as stop:
            with self.assertRaises(RuntimeError):
                self.install.install(self.cfg)
            stop.assert_not_called()
        self.assertFalse(self.unit.files)

    def test_preflight_supports_bind_mount_and_strict_threshold(self):
        from alisa_cli import doctor
        ssh = "0\narmv7l\nyandex,prune\n" + "\n".join(
            digest + "  " + name for name, digest in zip(doctor.HASH_PATHS, (firmware.MAIND, firmware.VQE)))
        ssh += "\n/bin/sha256sum\n/bin/aplay\n/bin/base64\n/dev/fs 65536 2000 {} 33% /bkupgrade\n"
        with patch.object(doctor, "host_tools", return_value=[]), patch.object(doctor.Station, "text") as read:
            for size, accepted in [(12000, False), (12001, True)]:
                read.return_value = ssh.format(size)
                self.assertEqual(doctor.inspect(self.cfg)["ok"], accepted)

    def test_machine_readable_status_and_no_direct_fallback(self):
        output = io.StringIO()
        with redirect_stdout(output), patch.object(self.runtime, "status", return_value={
                "phase": "idle", "last_call": {"received": 4, "private": "secret"}}):
            self.assertEqual(self.cli.main(["native", "status", "capture", "--host", "192.0.2.1"]), 0)
        self.assertEqual(json.loads(output.getvalue()), {"phase": "idle", "received": 4})
        self.cfg["vpn"].update(required=True, enabled=False)
        with patch.object(self.runtime, "start") as start, self.assertRaises(RuntimeError):
            self.cli.start_mode(self.cfg)
        start.assert_not_called()
