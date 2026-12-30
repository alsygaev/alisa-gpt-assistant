"""Mini 2 installer integration. Only local synthetic profiles and mocked devices."""
import copy
from contextlib import ExitStack
import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

from alisa_cli import ROOT, win_access, win_process
from tools import prepare

READY = (ROOT / "runtime.json").exists()
if READY:
    from alisa_cli import accounts, cli, login_proxy, network, runtime, state, vless, vpn, vpn_switch, winssh


def reply(data=b"", code=0):
    return subprocess.CompletedProcess([], code, data, b"")


class WindowsAccess(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.base = self.root / "AlisaVoice"

    def test_refuse_admin_and_mismatched_known_folder_before_writes(self):
        for other, elevated in [(self.root, True), (self.root / "other", False)]:
            with self.assertRaisesRegex(RuntimeError, "обычной консоли"):
                win_access.verify_context(self.root, other, elevated)
        self.assertFalse(self.base.exists())
        self.assertEqual(win_access.verify_context(self.root, self.root, False), self.base)

    def test_user_inheritance_and_acl_boundaries(self):
        acl = "O:userD:P(A;OICI;FA;;;SY)(A;OICI;FA;;;user)"
        self.assertTrue(win_access.private_acl(acl, "user", True))
        self.assertFalse(win_access.private_acl(acl + "(A;;FR;;;WD)", "user", False))
        self.assertFalse(win_access.private_acl(acl.replace("OICI", ""), "user", True))
        with self.assertRaises(RuntimeError):
            win_access.private_acl(acl, "other", True)

    def test_link_refused(self):
        self.base.symlink_to(self.root, target_is_directory=True)
        with self.assertRaisesRegex(RuntimeError, "ссылка"):
            win_access.verify_context(self.root, self.root, False)

    def test_acl_repair_needs_consent_and_restores_changed_files(self):
        app = self.base / "app"
        app.mkdir(parents=True)
        (app / "windows-package.json").write_text("{}")
        (self.base / "alisa.cmd").touch()
        acl = Mock(sid="user")
        acl.read.return_value = "O:userD:P"
        paths = [(self.base, acl.read()), (app, acl.read())]
        with self.assertRaisesRegex(RuntimeError, "отменён"):
            win_access.repair(self.base, acl, paths, Mock(), lambda _: "")
        acl.set_dacl.assert_not_called()
        acl.set_dacl.side_effect = [None, PermissionError("test"), None]
        with self.assertRaisesRegex(RuntimeError, "восстановлены"):
            win_access.repair(self.base, acl, paths, lambda p:p.mkdir(mode=0o700), lambda _: "ДА")
        acl.set_dacl.assert_called_with(*paths[0])
        self.assertTrue(list(self.root.glob("AlisaVoice-ACL-*/permissions.json")))

    def test_launcher_handoff_uses_live_job_and_excludes_foreign_windows(self):
        job = win_process.BrowserJob.__new__(win_process.BrowserJob)
        job.initial = 1
        job.members = Mock(return_value=[2, 3])
        job.windows = lambda pid: ["owned"] if pid == 3 else []
        self.assertIsNone(job.poll())
        self.assertEqual(job.pid, 3)
        job.members.return_value = []
        self.assertEqual(job.poll(), 0)

    @unittest.skipUnless(READY, "prepare first")
    def test_launcher_failure_restores_old_application_and_session(self):
        module = importlib.util.spec_from_file_location("installer", ROOT / "windows/install.py")
        installer = importlib.util.module_from_spec(module)
        module.loader.exec_module(installer)
        import hashlib
        root = self.root / "payload"
        for path, data in [(self.base / "app", b"legacy"), (root, b"new")]:
            path.mkdir(parents=True)
            (path / "alisa.py").write_bytes(data)
            (path / "windows-package.json").write_text(json.dumps({
                "package": installer.PACKAGE, "files": {"alisa.py": hashlib.sha256(data).hexdigest()}}))
        (self.base / "alisa.cmd").write_text("rem ALISA_VOICE_WINDOWS old")
        session = self.base / "state/session.json"
        session.parent.mkdir()
        session.write_bytes(b"fixture")
        with ExitStack() as stack:
            for name, value in [("ROOT", root), ("install_launcher", Mock(return_value=("new", root)))]:
                stack.enter_context(patch.object(installer, name, value))
            stack.enter_context(patch("sys.platform", "win32"))
            stack.enter_context(patch("sys.argv", ["install.py", "--no-run"]))
            stack.enter_context(patch.object(win_access, "profile_base", return_value=self.base))
            stack.enter_context(patch.object(win_access, "preflight"))
            stack.enter_context(patch.object(win_access, "smoke", side_effect=RuntimeError("test")))
            with self.assertRaisesRegex(RuntimeError, "сохранены"):
                installer.main()
        self.assertEqual(session.read_bytes(), b"fixture")
        self.assertEqual((self.base / "app/alisa.py").read_bytes(), b"legacy")
        self.assertTrue((self.base / "alisa.cmd").read_text().endswith("old"))

    def test_overlay_refuses_unexpected_input_before_patch(self):
        with patch.object(prepare.subprocess, "run") as run:
            with self.assertRaisesRegex(RuntimeError, "сумма адаптера"):
                prepare.apply_overlay(self.root)
        run.assert_not_called()


@unittest.skipUnless(READY, "prepare first")
class Transports(unittest.TestCase):
    identity = "00000000-0000-4000-8000-000000000001"
    key = "BAgJCg0ODxAREhMUFRYXGBkaGxwdHh8gISIjJCUmJyg"
    uri = (f"vless://{identity}@[2001:db8::1]:443?security=reality&type=grpc&fp=chrome"
           f"&pbk={key}&sid=1234&sni=site.example&alpn=h2&serviceName=a%2Fb%20c")

    def test_equivalent_json_yaml_uri_and_real_pinned_xray(self):
        node = vless.parse_link(self.uri)
        self.assertEqual(node["_engine"], "xray")
        self.assertEqual(node["tls"]["alpn"], ["h2"])
        config = vless.core_config(node)
        stream = config["outbounds"][0]["streamSettings"]
        self.assertEqual(stream["network"], "grpc")
        self.assertEqual(stream["grpcSettings"], {"serviceName": "a/b c"})
        self.assertNotIn("xhttpSettings", stream)
        self.assertNotIn("flow", node)
        with tempfile.TemporaryDirectory() as tmp:
            core = ROOT / "assets/vpn/linux-amd64/xray"
            if core.exists() and __import__("sys").platform == "linux":
                p = Path(tmp) / "config.json"
                p.write_text(json.dumps(config))
                check = subprocess.run([core, "run", "-test", "-c", p], capture_output=True, timeout=15)
                self.assertEqual(check.returncode, 0)
                self.assertIn(b"Configuration OK", check.stdout + check.stderr)
        stream["realitySettings"]["alpn"] = ["h2"]
        sing = {k: v for k, v in node.items() if not k.startswith("_") and k != "tag"}
        yaml = f"""proxies:
  - type: vless
    server: "2001:db8::1"
    port: 443
    uuid: "{self.identity}"
    network: grpc
    servername: site.example
    client-fingerprint: chrome
    alpn: [h2]
    grpc-opts: {{grpc-service-name: "a/b c"}}
    reality-opts: {{public-key: "{self.key}", short-id: "1234"}}
"""
        for text in (json.dumps(config), json.dumps({"outbounds": [sing]}), yaml):
            values, rejected = vless.subscription(text)
            self.assertEqual(rejected, 0)
            values[0].pop("_name", None)
            self.assertEqual(values[0], node)

    def test_empty_name_tls_alpn_and_invalid_options(self):
        tls = f"vless://{self.identity}@one.example?type=grpc&security=tls&alpn=h2,http/1.1"
        stream = vless.core_config(vless.parse_link(tls))["outbounds"][0]["streamSettings"]
        self.assertEqual(stream["grpcSettings"], {"serviceName": ""})
        self.assertEqual(stream["tlsSettings"]["alpn"], ["h2", "http/1.1"])
        for suffix in ("&flow=xtls-rprx-vision", "&path=private", "&fp=dup", "&security=none"):
            with self.assertRaises(ValueError):
                vless.parse_link(self.uri + suffix)

    def test_mixed_groups_do_not_cross_engines(self):
        text = "\n".join([self.uri, self.uri + "&unsupported=1",
                          f"vless://{self.identity}@one.example?type=ws",
                          f"vless://{self.identity}@two.example?type=tcp"])
        nodes, bad = vless.subscription(text)
        self.assertEqual((len(nodes), bad), (3, 1))
        with patch.object(vpn, "fetch_subscription", return_value=(nodes, bad)):
            self.assertEqual(vpn.select_server("https://test.invalid", 0)["selected"]["_engine"], "xray")
            self.assertEqual(vpn.select_server("https://test.invalid", "auto")["auto"], nodes[1:])
        self.assertEqual(len(vless.auto_config(nodes)["outbounds"]), 3)


@unittest.skipUnless(READY, "prepare first")
class Readiness(unittest.TestCase):
    def test_listener_routes_and_external_https_differ(self):
        for error, label in [(0, "Процесс"), (1, "SOCKS"), (2, "Маршруты"), (3, "DNS")]:
            station = Mock()
            station.run.side_effect = [reply(b"private\ndns_timeout\n", int(i == error)) for i in range(4)]
            result = network.vpn_health(station)
            self.assertFalse(result["https_ok"])
            self.assertNotIn("private", str(result))
            self.assertIn(label, result["message"])
            self.assertIsNone(result["voice_verified"])
        station = Mock()
        station.run.side_effect = [reply(), reply(), reply(), reply(b'{"chatgpt_http_status":403}')]
        result = network.vpn_health(station)
        self.assertTrue(result["https_ok"])
        self.assertIsNone(result["voice_verified"])
        self.assertIn("socks5h://127.0.0.1:18081", station.run.call_args.args[0])

    def test_pid_without_network_never_starts_voice(self):
        cfg = {"mode": "native", "vpn": {"enabled": True, "required": True}}
        with patch.object(vpn, "operate", return_value=dict(running=True, https_ok=False, message="TLS")), \
                patch.object(runtime, "start") as start:
            with self.assertRaisesRegex(RuntimeError, "запрещён"):
                cli.start_mode(cfg)
            start.assert_not_called()

    def test_switch_restores_working_profile_on_probe_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "station").mkdir()
            (root / "station/vpn.sh").write_bytes(b"script")
            (root / "vless.json").write_bytes(b"old")
            arm = root / "xray"
            arm.write_bytes(b"fixture")
            cfg = state.defaults("native")
            cfg["vpn"].update(enabled=True, required=True, engine="sing-box")
            before = copy.deepcopy(cfg)
            api = Mock(ROOT=root, TOOLS="/tools", NATIVE="/native")
            api.status.return_value = {"agent_connected": True}
            station = Mock()

            def run(command, **kwargs):
                if command.startswith("cat "):
                    return reply(b"sing-box\n" if "engine" in command else b"old")
                if command.startswith("sha256sum"):
                    return reply(code=1)
                return reply(b"Configuration OK")
            station.run.side_effect = run
            with patch.object(network, "require_vpn", side_effect=[RuntimeError("DNS"), {}]):
                with self.assertRaisesRegex(RuntimeError, "восстановлены"):
                    vpn_switch.switch(api, station, cfg, root, "xray", arm, {}, {"servers": []}, "fixture")
            self.assertEqual(cfg, before)
            self.assertEqual((root / "vless.json").read_bytes(), b"old")
            station.put.assert_any_call("/tools/vless.json", b"old", 0o600)
            station.put.assert_any_call("/tools/vpn-engine", b"sing-box\n", 0o600)
            station.run.assert_any_call("/native/run.sh start")


@unittest.skipUnless(READY, "prepare first")
class Login(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        self.root = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        self.session = self.root / "native/session.json"
        self.session.parent.mkdir()
        self.session.write_bytes(b"old")
        self.config = state.defaults("native")
        self.config["vpn"].update(enabled=True, required=True)
        self.tunnel = Mock(port=12345)
        self.tunnel.poll.return_value = None
        self.station = Mock()
        self.station.forward_local.return_value = self.tunnel
        self.patch = lambda obj, name, **kwargs: stack.enter_context(patch.object(obj, name, **kwargs))
        stack.enter_context(patch.object(accounts, "HOME", self.root))
        stack.enter_context(patch("sys.platform", "win32"))
        self.patch(accounts, "require_login_tools")
        self.patch(accounts, "Station", return_value=self.station)
        self.patch(accounts.ui, "note")
        self.patch(win_process, "profile_free")
        self.patch(network, "require_vpn")
        self.probe = self.patch(login_proxy, "probe")
        self.open = self.patch(accounts, "open_window")
        self.close = self.patch(accounts, "close_profile")
        self.wait = self.patch(accounts.ui, "wait_until")
        from alisa_cli import win_browser
        self.do_import = self.patch(win_browser, "import_session")
        self.save = self.patch(accounts, "install_session")

    def assert_released(self):
        self.tunnel.terminate.assert_called_once()
        self.tunnel.wait.assert_called_once()
        self.assertFalse(list(self.root.rglob(".login-candidate-*")))

    def test_denied_and_unreachable_are_distinct_and_sanitized(self):
        class ChannelError(Exception):
            def __init__(self, code):
                self.code = code
                super().__init__("not-for-logs")
        self.patch(winssh, "library", return_value=Mock(ChannelException=ChannelError))
        for code, text in [(1, "запрещает"), (2, "SOCKS")]:
            obj = Mock()
            obj.channel.side_effect = ChannelError(code)
            with self.assertRaisesRegex(RuntimeError, text) as exc:
                winssh.Forward.preflight(obj)
            self.assertNotIn("not-for-logs", str(exc.exception))

    def test_port_conflict_closes_authenticated_client(self):
        client = self.patch(winssh, "connect").return_value
        sock = self.patch(winssh.socket, "socket").return_value
        sock.bind.side_effect = OSError("address in use")
        with self.assertRaisesRegex(RuntimeError, "порт"):
            winssh.Forward({}, 0)
        client.close.assert_called_once()
        sock.close.assert_called_once()

    def test_busy_profile_never_opens_or_closes_someone_elses_window(self):
        win_process.profile_free.side_effect = RuntimeError("занят")
        with self.assertRaisesRegex(RuntimeError, "занят"):
            accounts.login(self.config, change=True)
        self.station.forward_local.assert_not_called()
        self.close.assert_not_called()

    def test_failed_proxy_does_not_open_browser(self):
        self.probe.side_effect = TimeoutError()
        with self.assertRaisesRegex(RuntimeError, "HTTPS"):
            accounts.login(self.config, change=True)
        self.tunnel.preflight.assert_called_once()
        self.open.assert_not_called()
        self.assert_released()

    def test_dead_tunnel_during_sign_in_preserves_session(self):
        self.tunnel.poll.return_value = 1
        self.wait.side_effect = lambda text, ready: ready()
        with self.assertRaisesRegex(RuntimeError, "туннель"):
            accounts.login(self.config, change=True)
        self.assertEqual(self.session.read_bytes(), b"old")
        self.do_import.assert_not_called()
        self.close.assert_called_once()
        self.assert_released()

    def test_import_error_does_not_leave_window_or_candidate(self):
        def fail(profile, candidate, proxy):
            candidate.write_bytes(b"incomplete")
            raise RuntimeError("import")
        self.do_import.side_effect = fail
        with self.assertRaisesRegex(RuntimeError, "import"):
            accounts.login(self.config, change=True)
        self.assertEqual(self.session.read_bytes(), b"old")
        self.save.assert_not_called()
        self.assert_released()

    def test_authorization_and_verification_share_tunnel(self):
        self.open.side_effect = lambda profile, proxy: profile.mkdir()
        def verify(cfg, candidate, destination, tunnel):
            self.assertIs(tunnel, self.tunnel)
            tunnel.terminate.assert_not_called()
            self.assertTrue((destination.parent / "browser-profile").is_dir())
        self.save.side_effect = verify
        accounts.login(self.config, change=True)
        self.save.assert_called_once()
        self.probe.assert_called_once_with(self.tunnel, 12345)
        self.assertEqual(self.open.call_args.args[1], "socks5://127.0.0.1:12345")
        self.assert_released()

    def test_promotion_error_restores_profile(self):
        original = self.root / "native/browser-profile"
        original.mkdir()
        (original / "old").touch()
        self.open.side_effect = lambda profile, proxy: profile.mkdir()
        self.save.side_effect = RuntimeError("failed")
        with self.assertRaisesRegex(RuntimeError, "failed"):
            accounts.login(self.config, change=True)
        self.assertTrue((original / "old").exists())
        self.assert_released()
