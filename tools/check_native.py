"""Compile host-only tests against the native source of the pinned runtime."""
import argparse
import http.client
import json
from pathlib import Path
import socket
import shutil
import subprocess
import tempfile
import time

BASE = Path(__file__).resolve().parents[1]
ENGINE = BASE / "build/compat/engines/native"


def panel(binary, home):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    process = subprocess.Popen([binary, home, "panel", str(port)])
    try:
        def request(path, data=None, cookie=None, **extra):
            client = http.client.HTTPConnection("127.0.0.1", port, timeout=2)
            try:
                headers = {"Content-Type": "application/json", **extra}
                if cookie:
                    headers["Cookie"] = cookie
                client.request("GET" if data is None else "POST", path,
                               None if data is None else json.dumps(data), headers)
                result = client.getresponse()
                return result.status, result.getheader("Set-Cookie", ""), result.read()
            finally:
                client.close()

        for _ in range(100):
            if process.poll() is not None:
                raise RuntimeError("Panel fixture stopped")
            try:
                if request("/")[0] == 200:
                    break
            except ConnectionRefusedError:
                time.sleep(0.02)
        else:
            raise TimeoutError("Panel fixture timeout")
        assert request("/api/status")[0] == 401
        code = json.loads((home / "synthetic/ui-auth.json").read_bytes())["code"]
        assert len(code) == 8 and code.isdigit()
        status, cookie, _ = request("/pair", {"code": code})
        assert status == 200 and "HttpOnly" in cookie and "SameSite=Strict" in cookie
        assert "Max-Age=2592000" in cookie
        cookie = cookie.split(";", 1)[0]
        assert request("/api/status", cookie=cookie)[0] == 200
        def status_at(phase):
            for _ in range(150):
                status, _, body = request("/api/status", cookie=cookie)
                assert status == 200
                data = json.loads(body)
                if data["phase"] == phase:
                    return data
                time.sleep(0.02)
            raise TimeoutError(phase)

        def command(action, **args):
            status, _, body = request("/api/command", dict(action=action, **args), cookie)
            assert status == 200 and json.loads(body)["ok"]

        for headers, expected in [({"Origin": "http://example.invalid"}, 403),
                                  ({"Host": "example.invalid"}, 403),
                                  ({"Content-Length": "16385"}, 413)]:
            assert request("/api/command", {"action": "open"}, cookie, **headers)[0] == expected
        assert status_at("idle")["calls"] == 0
        command("open")
        settings = status_at("active")["settings"]
        entry = settings["chats"][0]
        assert entry["confirmed"] and entry["id"] == settings["selected"]
        private = {"account_id", "parent_message_id", "conversation_id", "voice_session_id"}
        assert not private.intersection(entry)
        command("rename", chat_id=entry["id"], title="Первый")
        command("voice", voice="ember")
        command("close")
        saved = status_at("idle")["settings"]
        assert saved["voice"] == "ember" and saved["chats"][0]["title"] == "Первый"
        command("select", chat_id=entry["id"])
        assert status_at("active")["settings"]["selected"] == entry["id"]
        command("close")
        status_at("idle")
        for _ in range(5):
            assert request("/pair", {"code": "invalid"})[0] == 401
        assert request("/pair", {"code": code})[0] == 429
        print("Panel pairing, request limits, status privacy and chat actions OK")
    finally:
        process.terminate()
        process.wait(timeout=5)


def run(sonic):
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        # Bind the test panel only on the loopback interface. The package is untouched.
        original = (ENGINE / "native/http_server.hpp").read_text(encoding="utf-8")
        if original.count("INADDR_ANY") != 1:
            raise ValueError("Check test panel binding")
        local = original.replace("INADDR_ANY", "htonl(INADDR_LOOPBACK)")
        (folder / "http_server.hpp").write_text(local, encoding="utf-8")
        shutil.copyfile(ENGINE / "native/daemon.hpp", folder / "daemon.hpp")
        shutil.copyfile(BASE / "tests/voice_stub.hpp", folder / "voice_call.hpp")
        for name in ("daemon_queue", "unit", "voice_state", "voice_diagnostics", "chat_limits", "audio"):
            file = (BASE if name in {"chat_limits", "daemon_queue"} else ENGINE) / "tests" / (name + ".cpp")
            binary = folder / name
            command = ["c++", "-std=c++17", "-I", folder, "-I", ENGINE / "native", file, "-o", binary]
            if name == "audio":
                subprocess.run(["cc", "-O2", "-c", sonic / "sonic.c", "-o", folder / "sonic.o"], check=True)
                command.extend(["-I", sonic, folder / "sonic.o"])
            subprocess.run([*command, "-pthread", "-lcurl", "-lssl", "-lcrypto", "-ldl"], check=True)
            subprocess.run([binary, folder], check=True)
            if name == "daemon_queue":
                panel(binary, folder)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sonic", type=Path, required=True)
    run(parser.parse_args().sonic)
