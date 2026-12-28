"""Reversible deployment of selected program files, never of account data."""
from contextlib import contextmanager
from copy import deepcopy
from hashlib import sha256
import importlib.util
import json
import os
from pathlib import PurePosixPath
import shlex
import sys
import time

from . import devices, storage, ui
from .doctor import require
from .runtime import NATIVE, TOOLS, start, stop, status, apply_settings, native_action
from .ssh import Station
from .state import HOME, ROOT, save, write_private

SCRIPTS = ("vpn.sh", "boot.sh", "native-call.sh")
GENERATED = ("launch.bridge.json", "quasar.speech.json", "tts-asound.conf")


def manifest_files():
    base = ROOT / "assets/native"
    doc = json.loads((base / "manifest.json").read_text(encoding="utf-8"))
    if (not isinstance(doc, dict) or doc.get("revision") != 14
            or not isinstance(doc.get("files"), dict) or len(doc["files"]) != 29):
        raise RuntimeError("Повреждён файл пакета manifest.json или неверная ревизия Станции")
    for name, digest in doc["files"].items():
        path = PurePosixPath(name)
        if (path.is_absolute() or not path.parts or ".." in path.parts or str(path) != name
                or ":" in name or "\\" in name or path.parts[0] == "state" or name in GENERATED):
            raise ValueError("Недопустимый путь компонента")
        folder = TOOLS if name == "mark.so" else NATIVE
        yield f"{folder}/{name}", base / name, digest


def native_paths():
    return ([remote for remote, *_ in manifest_files()] + [f"{NATIVE}/{x}" for x in GENERATED]
            + [f"{TOOLS}/{x}" for x in SCRIPTS])


def module_at(name, file):
    spec = importlib.util.spec_from_file_location(name, file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def native_files(station, model=None):
    files = {}
    root = (ROOT / "assets/native").resolve()
    for remote, local, checksum in manifest_files():
        if local.is_symlink() or not local.is_file() or not local.resolve().is_relative_to(root):
            raise ValueError("Недопустимая ссылка в пакете")
        content = local.read_bytes()
        if sha256(content).hexdigest() != checksum:
            raise RuntimeError(f"Повреждён файл пакета {local.name}")
        files[remote] = content
    generator = module_at("station_profiles", ROOT / "engines/native/tools/deploy.py")
    launch, speech = [json.loads(station.text(f"cat /system/vendor/quasar/{name}"))
                      for name in ("launch.json", "quasar.cfg")]
    for name, value in zip(GENERATED[:2], generator.profiles(launch, speech, model)):
        files[f"{NATIVE}/{name}"] = json.dumps(value).encode()
    files[f"{NATIVE}/{GENERATED[2]}"] = (
        b'</usr/share/alsa/alsa.conf>\npcm.alice_native_tts { type plug slave.pcm "default" }\n')
    for script in SCRIPTS:
        files[f"{TOOLS}/{script}"] = (ROOT / "station" / script).read_bytes()
    return files


def permissions(path):
    return 0o700 if "/bin/" in path or path.endswith((".so", ".sh")) else 0o600


class Backup:
    """Distinguish a missing file from an unreadable one before making any change."""
    def __init__(self, station, mode):
        self.station = station
        self.folder = HOME / mode / "backups" / str(time.time_ns())
        self.entries = {}

    def snapshot(self, paths):
        for path in dict.fromkeys(paths):
            q = shlex.quote(path)
            response = self.station.run("cat " + q, check=False)
            if response.returncode != 0:
                # Only a successful absence check permits removal on rollback.
                if response.returncode != 255 and not self.station.run(
                        f"test ! -e {q} && test ! -L {q}", check=False).returncode:
                    self.entries[path] = None
                    continue
                raise RuntimeError("Не удалось прочитать файл для резервной копии")
            name = sha256(path.encode()).hexdigest()
            data = response.stdout
            write_private(self.folder / name, data)
            if (self.folder / name).read_bytes() != data:
                raise RuntimeError("Проверка резервной копии не пройдена")
            self.entries[path] = name
        write_private(self.folder / "files.json", self.entries)

    def restore(self):
        failed = []
        for path, name in reversed(self.entries.items()):
            try:
                if name is None:
                    self.station.run("rm -f " + shlex.quote(path))
                else:
                    self.station.put(path, (self.folder / name).read_bytes(), permissions(path))
            except Exception:
                failed.append(path)
        return failed


@contextmanager
def bridge_context(station):
    folder = ROOT / "engines/bridge"
    host, config_file = station.configure_bridge()
    original = os.environ.pop("ALISA_SSH_CONFIG", None)
    if config_file:
        os.environ["ALISA_SSH_CONFIG"] = str(config_file)
    sys.path.insert(0, str(folder))
    try:
        yield module_at("bridge_deploy", folder / "bridge.py"), host
    finally:
        sys.path.remove(str(folder))
        os.environ.pop("ALISA_SSH_CONFIG", None)
        if original is not None:
            os.environ["ALISA_SSH_CONFIG"] = original


def install(config, activate=True, dry_run=False):
    mode = config["mode"]
    native = mode == "native"
    candidate = deepcopy(config)
    if native and candidate["vpn"].get("required") and not candidate["vpn"].get("enabled"):
        raise RuntimeError("Проверьте обязательный VPN перед установкой")
    with ui.activity("Проверяю Станцию и рассчитываю место"):
        report = require(candidate)
        if report.get("model"):
            candidate["model"] = report["model"]
        station = Station(candidate)
        files = native_files(station, candidate.get("model")) if native else storage.payload(candidate, station)
        space = storage.report(candidate, vpn_engine=None, files=files)
        storage.require(space)
    if dry_run:
        return dict(mode=mode, dry_run=True, storage=space, preflight=report, verified_files=len(files))

    current = status(candidate)
    if current.get("voice_active") or current.get("phase") in ("active", "connecting", "starting", "opening", "stopping"):
        raise RuntimeError("Сначала завершите разговор")
    running = current.get("agent_connected") if native else current.get("phase") == "running"
    changes = files
    extra = []
    if native:
        sizes = storage.remote_sizes(station, files)
        changes = {p: data for p, data in files.items() if
                   sizes.get(p, (0, None))[1] != sha256(data).hexdigest()}
        extra = [NATIVE + "/" + key for key in ("commands.txt", "runtime.env", "listen-led", "led-scope")]
        extra.append(TOOLS + "/vpn-required")
        if candidate.get("model") == "bergamot":
            extra.append(NATIVE + "/display-mode")
        if candidate.get("model") == "cucumber":
            extra.extend((NATIVE + "/midi-fire", NATIVE + "/midi-display"))
        candidate["native_bundle"] = devices.bundle()
    backup = Backup(station, mode)
    if changes:
        backup.snapshot([*changes, *extra])
    if running and changes:
        stop(config)
    try:
        if native:
            for path, data in changes.items():
                station.put(path, data, permissions(path))
        else:
            with bridge_context(station) as (bridge, host):
                bridge.stage_station(host, write_file=station.put)
        apply_settings(candidate)
        if native:
            info = json.loads(station.text(NATIVE + "/bin/alisa-standalone info"))
            if info.get("audio_pipeline_revision") != 5:
                raise RuntimeError("Несовместимая ревизия аудиотракта")
            if running and not changes and current.get("led_style") != candidate["led"]:
                native_action(candidate, "led", candidate["led"])
        candidate["installed"] = True
        save(candidate)
    except BaseException as error:
        failed = backup.restore()
        if running and changes:
            try:
                start(config)
            except Exception:
                failed.append("start")
        if failed:
            write_private(backup.folder / "recovery.json", dict(phase="recovery_needed", failed=failed))
            raise RuntimeError(f"Требуется восстановление по копии {backup.folder}") from error
        raise
    config.update(candidate)
    result = dict(mode=mode, installed=True, files_updated=len(changes),
                  files_unchanged=len(files)-len(changes), started=bool(running and not changes))
    result["message"] = "Компоненты обновлены." if changes else "Все компоненты уже актуальны."
    if activate and not result["started"]:
        result.update(start(config))
        result["started"] = True
    return result
