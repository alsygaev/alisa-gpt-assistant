"""Materialize only tracked, pinned runtime dependencies. No code runs from the checkout."""
import argparse
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys
import tarfile
import tempfile

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
from alisa_cli import REPOSITORY, __version__

PIN = "a0850352a1ad289e318019927ffba51de6da6953"
REMOTE = "https://github.com/rison1337/Alisa-ChatGPT-voice-assistant.git"
BUILD = BASE / "build"
ADAPTERS = set("""
accounts app_install autostart dependencies display errors lighting login_browser
menus runtime ssh ssh_setup storage ui uninstall updates vless voice_probe vpn win_browser
windows windows_credentials winssh
""".split())
# This list is also the boundary for local files in an offline distribution.
LOCAL = set("cli state firmware devices contracts install verification workflows doctor network grpc vpn_switch login_proxy win_process win_access __init__".split())


def git(repo, *args):
    return ["git", "--no-replace-objects", "-C", str(repo), *args]


def source(path):
    if path is None:
        path = BUILD / "upstream"
        if not path.exists():
            subprocess.run(["git", "init", "--bare", "--quiet", path], check=True)
        if subprocess.run(git(path, "cat-file", "-e", PIN + "^{commit}"),
                          stderr=subprocess.DEVNULL).returncode:
            subprocess.run(git(path, "fetch", "--depth=1", "--no-tags", REMOTE, PIN), check=True)
    subprocess.run(git(path, "cat-file", "-e", PIN + "^{commit}"), check=True)
    return path


def include(name, tests):
    f = PurePosixPath(name)
    if f.parent == PurePosixPath("alisa_cli"):
        return f.suffix == ".py" and f.stem in ADAPTERS
    if name.startswith(("alisa_cli/_vendor/", "assets/", "station/")):
        return True
    if name.startswith("engines/bridge/"):
        return tests or (len(f.parts) == 3 and f.suffix in {".js", ".py"}
                         or f.parts[2] == "build" or f.name in {"profile.sh", "indicator.sh"})
    if name.startswith("engines/native/tools/"):
        return f.name in {"deploy.py", "import_web_session.py", "probe-isolated.sh"}
    if name.startswith("windows/"):
        return tests or f.parent == PurePosixPath("windows")
    if tests and name in {"bootstrap-linux.sh", "install-linux.sh", "README.md"}:
        return True
    if tests and name.startswith(("tests/", "engines/native/", "scripts/", "docs/")):
        return True
    return name in {"scripts/update_worker.py", "scripts/fetch_vpn.py", "scripts/fetch_xray.py",
                    "THIRD-PARTY.md", "START-WINDOWS.cmd",
                    "scripts/fetch_windows.py", "docs/pyyaml-source.json",
                    "docs/native-dependencies.json", "docs/terminal-ui-sources.json",
                    "docs/neteq-sources.json"}


def extract(repo, destination, tests):
    # Read the object database, not the worktree (which may contain sessions).
    with subprocess.Popen(git(repo, "archive", "--format=tar", PIN), stdout=subprocess.PIPE) as process:
        with tarfile.open(fileobj=process.stdout, mode="r|") as archive:
            for member in archive:
                if member.isdir() or not include(member.name, tests):
                    continue
                relative = PurePosixPath(member.name)
                if (not member.isfile() or relative.is_absolute() or ".." in relative.parts
                        or "\\" in member.name or ":" in member.name):
                    raise ValueError(f"Недопустимый объект {relative}")
                out = destination / relative
                out.parent.mkdir(parents=True, exist_ok=True)
                with out.open("xb") as writer:
                    shutil.copyfileobj(archive.extractfile(member), writer)
                if member.mode & 0o111:
                    out.chmod(0o755)
            process.stdout.read()
        if process.wait():
            raise RuntimeError("Не удалось прочитать объекты Git")


def apply_overlay(dest, fixtures=False):
    folder = BASE / "tools/overlays"
    name = "fixtures" if fixtures else "mini2"
    hashes = json.loads((folder / (name + ".json")).read_bytes())
    if fixtures and not all(path.startswith(("tests/", "windows/tests/")) for path in hashes):
        raise RuntimeError("Попытка изменить приложение в тестовом наборе")

    def check(index):
        for name, pair in hashes.items():
            path = dest / name
            if (not path.is_file() or path.is_symlink() or
                    hashlib.sha256(path.read_bytes()).hexdigest() != pair[index]):
                raise RuntimeError(f"Контрольная сумма адаптера {name} не совпала (этап {index})")

    check(0)
    subprocess.run(["git", "apply", "--no-index", "--whitespace=nowarn",
                    str(folder / (name + ".patch"))], cwd=dest, check=True)
    if fixtures:
        check(1)
        return
    launcher = dest / "START-WINDOWS.cmd"
    launcher.write_bytes(launcher.read_bytes().replace(b"\r\n", b"\n"))
    check(1)
    launcher.write_bytes(launcher.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
    return {name: hashlib.sha256((dest / name).read_bytes()).hexdigest() for name in hashes}


def populate(repo, dest, tests=False):
    extract(repo, dest, tests)
    for name in sorted(LOCAL):
        rel = Path("alisa_cli") / (name + ".py")
        shutil.copyfile(BASE / rel, dest / rel)
    for name in ("alisa.py", "NOTICE.md", "alisa_cli/models.json"):
        shutil.copyfile(BASE / name, dest / name)
    if tests:
        apply_overlay(dest, fixtures=True)
    modified = apply_overlay(dest)
    manifest = json.loads((dest / "assets/native/manifest.json").read_bytes())
    if manifest["revision"] != 14 or len(manifest["files"]) != 29:
        raise ValueError("Неверная ревизия компонентов")
    for path, digest in manifest["files"].items():
        if hashlib.sha256((dest / "assets/native" / path).read_bytes()).hexdigest() != digest:
            raise ValueError(f"Повреждён компонент {path}")
    (dest / "runtime.json").write_text(json.dumps({
        "version": __version__, "revision": PIN, "source": REMOTE, "native": 14,
        "audio_pipeline": 5, "updates": REPOSITORY, "modified": modified,
    }, indent=2) + "\n", encoding="utf-8")


def prepare(repo=None, tests=False):
    BUILD.mkdir(exist_ok=True)
    repo = source(repo)
    target = BUILD / ("compat" if tests else "app")
    if "ALISA_HOME" in os.environ and Path(os.environ["ALISA_HOME"]).resolve().is_relative_to(target.resolve()):
        raise RuntimeError("Выберите ALISA_HOME вне каталога сборки")
    if target.is_symlink() or (target.exists() and not (target / "runtime.json").is_file()):
        raise RuntimeError(f"Чужой каталог {target}")
    with tempfile.TemporaryDirectory(dir=BUILD) as temp:
        stage = Path(temp) / "new"
        stage.mkdir()
        populate(repo, stage, tests)
        backup = Path(temp) / "old"
        if target.exists():
            target.rename(backup)
        try:
            stage.rename(target)
        except BaseException:
            if backup.exists():
                backup.rename(target)
            raise
    print(f"Alisa GPT Assistant {__version__} · {target} · native 14 · 29/29")
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, help="Существующий Git-репозиторий Alisa Voice")
    parser.add_argument("--tests", action="store_true", help="Подготовить build/compat с тестами зависимости")
    args = parser.parse_args()
    prepare(args.source, args.tests)
