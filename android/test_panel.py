"""Check the Java client against the pinned Native HTTP server on loopback."""
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

BASE = Path(__file__).resolve().parents[1]
NATIVE = BASE / "build/compat/engines/native/native"


def main():
    if not (NATIVE / "http_server.hpp").exists():
        raise SystemExit("Выполните python3 tools/prepare.py --tests")
    with tempfile.TemporaryDirectory() as work:
        tmp = Path(work)
        original = (NATIVE / "http_server.hpp").read_text(encoding="utf-8")
        if original.count("INADDR_ANY") != 1:
            raise RuntimeError("Проверьте адрес привязки тестовой панели")
        (tmp / "http_server.hpp").write_text(
            original.replace("INADDR_ANY", "htonl(INADDR_LOOPBACK)"), encoding="utf-8")
        shutil.copyfile(NATIVE / "daemon.hpp", tmp / "daemon.hpp")
        shutil.copyfile(BASE / "tests/voice_stub.hpp", tmp / "voice_call.hpp")
        binary = tmp / "panel"
        subprocess.run(["c++", "-std=c++17", "-I", tmp, "-I", NATIVE,
                        BASE / "tests/daemon_queue.cpp", "-pthread", "-lcurl", "-lssl",
                        "-lcrypto", "-ldl", "-o", binary], check=True)
        session = tmp / "synthetic/ui-auth.json"
        server = subprocess.Popen([binary, tmp, "panel", "18080"])
        try:
            for _ in range(100):
                if server.poll() is not None:
                    raise RuntimeError("Проверьте доступность локального порта 18080")
                if session.exists() and session.stat().st_size:
                    break
                time.sleep(0.05)
            else:
                raise TimeoutError("Не запущена тестовая панель")
            subprocess.run(["bash", "android/test.sh", session], cwd=BASE, check=True)
        finally:
            server.terminate()
            server.wait(timeout=5)


if __name__ == "__main__":
    main()
