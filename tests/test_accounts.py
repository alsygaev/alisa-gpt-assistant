"""Owner transitions with synthetic IDs, no browser or external accounts."""
from contextlib import ExitStack
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

from alisa_cli import ROOT


@unittest.skipUnless((ROOT / "runtime.json").is_file(), "prepare the runtime for integration tests")
class NativeOwner(unittest.TestCase):
    def setUp(self):
        from alisa_cli import accounts, runtime
        stack = ExitStack()
        self.addCleanup(stack.close)
        local = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        self.candidate, self.current = local / "candidate.json", local / "session.json"
        self.path = runtime.NATIVE + "/state/"
        self.old = {"voice": "ember", "selected": "2", "previous": "1", "version": 1,
                    "chats": [{"id": "1"}, {"id": "2"}]}
        self.files = {self.path + "settings.json": json.dumps(self.old).encode(),
                      self.path + "web-session.json": b'{"account_id":"original"}'}
        self.current.write_bytes(self.files[self.path + "web-session.json"])
        station = Mock()
        station.put.side_effect = self.files.__setitem__

        def read(cmd, **kwargs):
            self.assertTrue(cmd.startswith("cat "))
            return subprocess.CompletedProcess(cmd, 0, self.files[cmd[4:]])

        station.run.side_effect = read
        self.accounts = accounts
        self.stop = stack.enter_context(patch.object(accounts, "stop"))
        self.start = stack.enter_context(patch.object(runtime, "start"))
        stack.enter_context(patch.object(accounts, "Station", return_value=station))
        stack.enter_context(patch.object(accounts, "status", return_value={"agent_connected": True}))

    def enter(self, owner):
        self.candidate.write_bytes(json.dumps({"account_id": owner}).encode())
        verified = json.dumps({"account_id": owner, "checked": True}).encode()
        with patch.object(self.accounts, "verify_session", return_value=verified):
            self.accounts.install_session({"mode": "native"}, self.candidate, self.current)
        self.stop.assert_called_once()
        self.start.assert_called_once()
        self.assertEqual(self.current.read_bytes(), verified)
        self.assertEqual(self.files[self.path + "web-session.json"], verified)
        return json.loads(self.files[self.path + "settings.json"])

    def test_returning_owner_keeps_selected_and_previous_chats(self):
        self.assertEqual(self.enter("original"), self.old)
        self.assertEqual(len(self.files), 2)

    def test_new_owner_keeps_voice_and_archives_old_chats(self):
        self.assertEqual(self.enter("replacement"), dict(version=1, voice="ember", selected="",
                                                        previous="", chats=[]))
        archives = [json.loads(data) for name, data in self.files.items()
                    if name.startswith(self.path + "account-history/")]
        self.assertEqual(archives, [self.old])
