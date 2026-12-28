"""Lock the catalog only for the read/modify/write cycle, never while prompting."""
from contextlib import contextmanager
import hashlib
import json
import os
import sys
import unicodedata
import uuid

from . import state, ui
from .app_install import exclusive_lock
from .firmware import MODEL_NAMES

SWITCHED = 76
home = state.profile


class Switch(Exception):
    def __init__(self, device, arguments):
        self.device = device
        self.arguments = list(arguments)


def valid_name(text):
    return (isinstance(text, str) and 1 <= len(text) <= 80 and text.strip() == text
            and not any(unicodedata.category(ch).startswith("C") for ch in text))


def checked(data):
    if not isinstance(data, dict) or data.get("version") != 1 or not isinstance(data.get("devices"), list):
        raise ValueError("Повреждён список колонок")
    ids, names = set(), set()
    for entry in data["devices"]:
        if not isinstance(entry, dict) or not valid_name(entry.get("name")):
            raise ValueError("Некорректное имя колонки")
        key = entry.get("id")
        home(key)
        name = entry["name"].casefold()
        if key in ids or name in names:
            raise ValueError("Название колонки или идентификатор уже используется")
        ids.add(key)
        names.add(name)
    if "default" not in ids or data.get("selected") not in ids:
        raise ValueError("Некорректный выбор колонки")
    return data


def catalog():
    path = state.unlinked(state.BASE_HOME / "native-devices.json")
    if path.exists():
        return checked(json.loads(path.read_bytes()))
    name = "Основная колонка"
    legacy = state.unlinked(state.unlinked(state.BASE_HOME / "native") / "config.json")
    if legacy.exists():
        cfg = json.loads(legacy.read_bytes())
        label = MODEL_NAMES.get(cfg.get("model"), "Колонка")
        proposed = " · ".join(filter(None, (label, cfg.get("host"))))
        if valid_name(proposed):
            name = proposed
    return dict(version=1, selected="default", devices=[dict(id="default", name=name)])


@contextmanager
def edit_catalog():
    state.private_directory(state.BASE_HOME)
    lock = state.unlinked(state.BASE_HOME / "native-devices.lock")
    with exclusive_lock(lock, "Список меняется в другом окне. Повторите действие."):
        data = catalog()
        yield data
        state.write_private(state.BASE_HOME / "native-devices.json", checked(data))


def current_name():
    for item in catalog()["devices"]:
        if state.DEVICE == item["id"]:
            return item["name"]
    raise ValueError("Неизвестный профиль")


def choose():
    rows = [(d["name"], d["id"]) for d in catalog()["devices"]]
    action = ui.select("Колонка для управления", rows + [
        ("Добавить колонку…", "add"), ("Переименовать выбранную…", "rename"), ("Назад", "back")
    ], default=state.DEVICE)
    if action in ("back", state.DEVICE):
        return
    if action in ("add", "rename"):
        name = ui.text("Название колонки", current_name() if action == "rename" else "",
                       validate=lambda s: valid_name(s) or "Введите имя длиной 1–80 символов")
        if not valid_name(name):
            raise ValueError("Некорректное имя колонки")
    with edit_catalog() as data:
        if action == "rename":
            for entry in data["devices"]:
                if entry["id"] == state.DEVICE:
                    entry["name"] = name
                    return
            raise ValueError("Неизвестный профиль")
        if action == "add":
            action = uuid.uuid4().hex
            data["devices"].append(dict(id=action, name=name))
        data["selected"] = action
    raise Switch(action, ["native"])


def enter(mode, arguments):
    if mode == "bridge":
        key = "default"
    else:
        data = catalog()
        key = os.getenv("ALISA_NATIVE_DEVICE", data["selected"])
        if key not in {d["id"] for d in data["devices"]}:
            raise ValueError("Неизвестный профиль колонки")
    home(key)
    if key != state.DEVICE:
        raise Switch(key, arguments)
    if mode != "bridge" and (state.BASE_HOME / "native-devices.json").exists():
        os.environ.setdefault("ALISA_NATIVE_DEVICE", key)


def restart(request):
    home(request.device)
    args = request.arguments
    if sys.platform == "win32":
        handoff = os.getenv("ALISA_WINDOWS_HANDOFF")
        if not handoff:
            raise RuntimeError("Выберите профиль через установленный alisa.cmd")
        if os.getenv("ALISA_WINDOWS_DEVICE_HANDOFF") == "1":
            state.write_private(handoff, dict(schema=1, action="switch-device", device=request.device,
                                              arguments=args))
            raise SystemExit(SWITCHED)
        if state.ROOT.name != "app":
            raise RuntimeError("Сначала установите Windows-пакет")
        from windows.install import install_launcher
        parent = state.ROOT.parent
        _, supervisor = install_launcher(parent)
        exe = str(supervisor / "runtime/python.exe")
        command = [exe, "-B", "-X", "utf8", str(supervisor / "launcher.py"),
                   "--native-device", request.device, *args]
        state.write_private(handoff, dict(schema=1, executable=exe, arguments=command,
                                          directory=str(parent), relaunch=False))
        raise SystemExit(75)
    env = dict(os.environ, ALISA_NATIVE_DEVICE=request.device)
    if args[:1] == ["bridge"]:
        env.pop("ALISA_NATIVE_DEVICE", None)
    os.execve(sys.executable, [sys.executable, "-B", "-X", "utf8", str(state.ROOT / "alisa.py"), *args], env)


def bundle():
    result = hashlib.sha256()
    for path in ("assets/native/manifest.json", "engines/native/tools/deploy.py",
                 "station/vpn.sh", "station/boot.sh", "station/native-call.sh"):
        result.update((state.ROOT / path).read_bytes())
    return result.hexdigest()


def needs_update(config):
    return bool(config.get("installed") and config.get("native_bundle") and config["native_bundle"] != bundle())


def component_note(config):
    if needs_update(config):
        return "Нужно обновить компоненты"
    if config.get("installed") and not config.get("native_bundle"):
        return "Версия компонентов не проверена"
    return ""


def require_current(config, action):
    allowed = {"stop", "devices", "help", "install", "uninstall", "status", "storage", "doctor", "network", "update"}
    if config["mode"] == "native" and action not in allowed and needs_update(config):
        raise RuntimeError("Компоненты выбранной колонки устарели. Выполните alisa native install components")
