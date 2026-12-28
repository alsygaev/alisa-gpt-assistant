"""Exercise the actual bridge probe without opening a microphone or browser."""
from contextlib import ExitStack
import json
from pathlib import Path
import subprocess
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from alisa_cli import ROOT


@unittest.skipUnless((ROOT / "runtime.json").is_file(), "prepare the runtime for integration tests")
class BridgeProbe(unittest.TestCase):
    def setUp(self):
        from alisa_cli import runtime, verification, voice_probe

        self.verify = verification.verify
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.mutes = []
        self.actions = []
        self.processes = []
        self.clock = 0.0
        self.frames = 0

        def control(command, **kwargs):
            self.actions.append(command[-1])
            return subprocess.CompletedProcess(command, 0, b'{"ok":true,"voice_active":true}')

        def pulse(command):
            if command[-1] == "sinks":
                return json.dumps([dict(index=1, name="alice_station_capture")])
            # Only stream 10 belongs to the bridge and is not muted yet.
            return json.dumps([dict(index=i, sink=sink, mute=mute,
                                    properties={"application.process.id": "42"})
                               for i, sink, mute in [(10, 1, False), (11, 1, True), (12, 2, False)]])

        def process(command, **kwargs):
            if command[0] == "paplay":
                self.assertGreaterEqual(self.clock, 2)
                self.assertIn("--device=alice_station_capture", command)
            child = Mock()
            child.poll.return_value = None
            self.processes.append(child)
            return child

        def read(fd, size):
            if self.frames < 0:
                raise OSError("recording failed")
            # Early sound and quiet samples never count toward the threshold.
            if self.clock > 6:  # Probe samples elapsed time before select().
                if not self.frames:
                    return b"\x01\x00" * 24
                self.frames -= 1
            return b"\x00\x10" * 24

        def tick(timeout):
            self.clock += 0.25
            return True

        selector = Mock()
        selector.select.side_effect = tick
        audio = SimpleNamespace(Popen=process, check_output=pulse, DEVNULL=-3, PIPE=-1,
                                run=lambda args, **kw: self.mutes.append(args[2:]))
        stack.enter_context(patch.object(runtime, "bridge_env", return_value=({}, None)))
        stack.enter_context(patch.object(verification, "subprocess", SimpleNamespace(run=control)))
        stack.enter_context(patch.object(voice_probe, "subprocess", audio))
        stack.enter_context(patch.object(voice_probe, "time", SimpleNamespace(monotonic=lambda: self.clock)))
        stack.enter_context(patch.object(voice_probe, "os", SimpleNamespace(read=read)))
        stack.enter_context(patch.object(voice_probe.selectors, "DefaultSelector", return_value=selector))
        stack.enter_context(patch.object(Path, "read_bytes", return_value=b"pacat\0alice_station_capture"))

    def check_cleanup(self):
        self.assertEqual(self.actions, ["open", "close"])
        self.assertEqual(self.mutes, [["10", "1"], ["10", "0"]])
        self.assertTrue(self.processes)
        for child in self.processes:
            child.terminate.assert_called_once()
            child.wait.assert_called_once_with(timeout=5)

    def test_25_blocks_time_out_and_restore_stream(self):
        self.frames = 25
        with self.assertRaisesRegex(RuntimeError, "ответ"):
            self.verify({"mode": "bridge"})
        self.assertGreaterEqual(self.clock, 30)
        self.check_cleanup()

    def test_26_blocks_are_a_reply(self):
        self.frames = 26
        result = self.verify({"mode": "bridge"})
        self.assertTrue(result["real_reply_verified"] and result["synthetic_microphone_input"])
        self.assertEqual(result["audible_blocks"], 26)
        self.assertEqual(len(self.processes), 2)
        self.check_cleanup()

    def test_recorder_failure_still_restores_stream(self):
        self.frames = -1
        with self.assertRaisesRegex(OSError, "recording failed"):
            self.verify({"mode": "bridge"})
        self.check_cleanup()
