"""Read-only admission check. All paths are fixed and belong to the station OS."""
import shutil
import subprocess
import sys

from .dependencies import login_missing
from .errors import PublicError
from .firmware import ARCHITECTURES, MAIND, VQE, WARNING, classify
from .runtime import NATIVE
from .ssh import Station

HASH_PATHS = ("/system/vendor/quasar/maind", "/system/vendor/quasar/libs/libyandex_evil.so")


def probe(native):
    script = """id -u
uname -m
cat /proc/device-tree/compatible
echo
sha256sum %s
df -Pk /data
for tool in aplay base64 sha256sum ip; do command -v "$tool" || :; done
command -v socat || command -v /data/opt/entware/bin/socat || :
printf 'ALISA_FIRMWARE_VERSION='
head -c 256 /system/vendor/quasar/version_full 2>/dev/null || :
echo
""" % " ".join(HASH_PATHS)
    if native:
        session = NATIVE + "/state/web-session.json"
        script += (f"if [ -f {session} ] && [ -s {session} ] && [ -r {session} ]; "
                   "then echo ALISA_NATIVE_LOGIN_SAVED=1; fi\n")
    return script


def windows_chromium():
    if sys.platform == "win32":
        from .windows import browser
        return browser()
    return None


def host_tools(native, saved):
    if sys.platform == "win32":
        from .windows import missing
        absent = missing()
    else:
        tools = ["ssh"] if saved else ["ssh", "chromium"]
        absent = [x for x in tools if not shutil.which(x)]
        if not saved:
            absent.extend(login_missing())
    if not native:
        absent.extend(x for x in ("pactl", "pacat", "paplay") if not shutil.which(x))
        if sys.platform != "linux":
            absent.append("Windows audio backend (следующий этап)")
        if not absent:
            try:
                sound = subprocess.run(["pactl", "info"], capture_output=True, timeout=5).returncode == 0
            except (OSError, subprocess.TimeoutExpired):
                sound = False
            if not sound:
                absent.append("работающий PipeWire/PulseAudio")
    return absent


def inspect(config):
    native = config["mode"] == "native"
    lines = Station(config).text(probe(native)).splitlines()
    if len(lines) < 3:
        raise RuntimeError("Неполный ответ Станции")
    uid, arch, tree = lines[:3]
    checksums = {}
    version = free = None
    for line in lines[3:]:
        fields = line.split()
        if len(fields) == 2 and fields[1] in HASH_PATHS:
            checksums[fields[1]] = fields[0]
        # df -Pk /data may report a parent or bind mount, e.g. /bkupgrade.
        if len(fields) >= 6 and fields[1].isdigit() and fields[3].isdigit() and fields[4].endswith("%"):
            free = int(fields[3])
        if line.startswith("ALISA_FIRMWARE_VERSION="):
            version = line.partition("=")[2].strip() or None
    pair = [checksums.get(p) for p in HASH_PATHS]
    info = classify(tree, pair)
    board = info["model"]
    saved = native and "ALISA_NATIVE_LOGIN_SAVED=1" in lines
    expected = ["aplay", "base64", "sha256sum"] + ([] if native else ["socat"])
    present = {s.rsplit("/", 1)[-1] for s in lines[3:] if s.startswith("/") and " " not in s}
    info.update(ssh=True, root=uid.strip() == "0", architecture=arch.strip(), plum=board is not None,
                mode_supported=bool(board and (native or board in {"lite2", "mini2"})),
                firmware_version=version, firmware_sha256=dict(zip(("maind", "vqe"), pair)),
                free_data_kib=free, host_missing=host_tools(native, saved),
                station_missing=[x for x in expected if x not in present])
    if native:
        info["login_saved"] = saved
    info["ok"] = not list(failures(info))
    return info


def failures(info):
    if not info.get("root"):
        yield "требуется root по SSH"
    if not info.get("plum"):
        yield "устройство не распознано (Лайт 1/2, Мини 2/3, Станция 2 или экспериментальная Миди)"
    elif not info.get("mode_supported", True):
        yield "модель работает только в нативном режиме, мост доступен для Лайт 2 и Мини 2"
    if not info.get("firmware_files_present", info.get("firmware_abi_supported")):
        yield "не удалось прочитать maind или VQE"
    if info.get("architecture", "aarch64") not in ARCHITECTURES:
        yield "неподдерживаемая архитектура"
    if (info.get("free_data_kib") or 0) <= 12000:
        yield "нужно больше 12000 КиБ на /data"
    for field, where in [("station_missing", "Станция"), ("host_missing", "Компьютер")]:
        if info.get(field):
            yield where + " — нужны " + ", ".join(info[field])


def require(config, report=None, warn=True):
    info = inspect(config) if report is None else report
    errors = list(failures(info))
    missing = set(info.get("host_missing", []))
    if len(errors) == 1 and missing and missing <= {"Xvfb", "xauth"}:
        raise PublicError("login_display_missing")
    if errors or not info.get("ok"):
        raise RuntimeError("Установка остановлена. " + ". ".join(errors or ["Проверка не пройдена"]))
    if warn and not info.get("firmware_abi_supported"):
        from . import ui
        ui.note(WARNING, "yellow")
    return info
