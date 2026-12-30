"""Read back both release formats and exercise the Linux launcher in a fresh HOME."""
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
from alisa_cli import __version__, app_install, updates


def check(platform, filename):
    archive = BASE / "dist" / filename
    digest = updates.checksum(Path(str(archive) + ".sha256").read_text(encoding="ascii"))
    if app_install.file_hash(archive) != digest:
        raise RuntimeError(f"Контрольная сумма {filename} не совпала")
    with tempfile.TemporaryDirectory(dir=BASE / "build") as directory:
        root = Path(directory)
        payload = updates.unpack(archive, root, platform)
        manifest = app_install.validate(payload, platform, __version__, strict=True)
        for name in manifest["files"]:
            if set(Path(name).parts) & {"state", ".git", "backups", "browser-profile", "__pycache__"}:
                raise RuntimeError(f"В пакет попали локальные данные: {name}")
        required = {"scripts/update_worker.py", "assets/native/manifest.json",
                    "scripts/fetch_xray.py", "scripts/fetch_vpn.py", "alisa_cli/models.json"}
        if platform == "windows-amd64":
            required.update(["windows/runtime/python.exe", "START-WINDOWS.cmd",
                             "windows/vendor/paramiko/__init__.py", "windows/install.py"])
        else:
            required.update(["assets/vpn/linux-amd64/xray", "scripts/release.py",
                             "engines/bridge/build/packet_playback.so"])
        required.update({"alisa_cli/" + name + ".py" for name in
                         ("win_access", "win_process", "vpn_switch", "grpc", "login_proxy")})
        modified = json.loads((payload / "runtime.json").read_bytes())["modified"]
        for path, digest in modified.items():
            if platform != "windows-amd64" and path.startswith(("windows/", "START-WINDOWS")):
                continue
            if manifest["files"].get(path) != digest:
                raise RuntimeError(f"Контрольная сумма адаптера {path} не совпадает")
        if not required.issubset(manifest["files"]):
            raise RuntimeError("Отсутствуют компоненты: " + str(required.difference(manifest["files"])))
        print(platform, len(manifest["files"]), "SHA-256 OK")
        if platform == "linux-x86_64" and sys.platform == "linux":
            home = root / "home"
            home.mkdir()
            env = dict(os.environ, HOME=str(home), ALISA_HOME=str(home / "state"))
            for key in ("ALISA_NATIVE_DEVICE", "PYTHONPATH", "ALISA_WINDOWS_HANDOFF"):
                env.pop(key, None)
            subprocess.run([sys.executable, "-B", "scripts/release.py", "--install"], cwd=payload, env=env, check=True)
            launcher = home / ".local/bin/alisa"
            for args in (["--version"], ["native", "help"], ["bridge", "help"]):
                output = subprocess.check_output([launcher, *args], env=env, cwd=home, text=True)
                if not output or ("--version" in args and output.strip() != __version__):
                    raise RuntimeError("Ошибка проверки установленной команды")
            app_install.validate(home / ".local/share/alisa-voice", platform, __version__, strict=True)
            print("Linux install, native help, bridge help OK")


if __name__ == "__main__":
    for key, (file, _) in updates.ASSETS.items():
        check(key, file)
