"""Versioned private configuration. The active native profile is immutable per process."""
import json
import os
from pathlib import Path
import re
import tempfile

from . import ROOT

_DEFAULT = (Path(os.getenv("LOCALAPPDATA", Path.home() / "AppData/Local")) / "AlisaVoice/state"
            if os.name == "nt" else Path.home() / ".local/state/alisa-voice")
BASE_HOME = Path(os.getenv("ALISA_HOME", _DEFAULT)).absolute()
DEVICE = os.getenv("ALISA_NATIVE_DEVICE", "default")
MODES = ("native", "bridge")
VOICES = tuple("breeze cove ember fathom glimmer juniper maple orbit vale".split())
DEFAULT_PHRASES = {"open": "открой чат", "close": "закрой чат", "new": "создай новый чат",
                   "previous": "открой предыдущий чат"}
STYLE_NAMES = dict(rainbow="Радуга", red="Красный", blue="Синий", green="Зелёный",
                   purple="Фиолетовый", white="Белый", off="Выключена")
STYLES = (*list(STYLE_NAMES)[:-1], *("pulse-" + s for s in list(STYLE_NAMES)[1:-1]), "off")
LED_SCOPE_NAMES = {"speaking": "Только во время ответа", "active": "Во время ответа и прослушивания"}
LED_SCOPES = tuple(LED_SCOPE_NAMES)


def unlinked(path):
    if path.is_symlink() or getattr(path, "is_junction", lambda: False)():
        raise ValueError(f"Недопустимая ссылка в профиле: {path.name}")
    return path


def profile(key):
    unlinked(BASE_HOME)
    if key == "default":
        return BASE_HOME
    if not isinstance(key, str) or not re.fullmatch(r"[a-f0-9]{32}", key):
        raise ValueError("Некорректный профиль колонки")
    return unlinked(unlinked(BASE_HOME / "devices") / key)


HOME = profile(DEVICE)


def private_directory(directory):
    missing = []
    current = directory
    while not current.exists():
        unlinked(current)
        missing.append(current)
        current = current.parent
    unlinked(current)
    for folder in reversed(missing):
        folder.mkdir(mode=0o700, exist_ok=True)
        unlinked(folder)
    if os.name == "nt":
        from . import windows
        windows.private_directory(directory)
    elif (directory != BASE_HOME and directory.is_relative_to(BASE_HOME)
          and directory.stat().st_mode & 0o077):
        directory.chmod(0o700)


def write_private(path, value):
    path = unlinked(Path(path))
    private_directory(path.parent)
    data = value if isinstance(value, bytes) else (json.dumps(
        value, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode()
    fd, temp = tempfile.mkstemp(dir=path.parent, prefix=".pending-")
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temp, path)
    finally:
        Path(temp).unlink(missing_ok=True)


def defaults(mode):
    if mode not in MODES:
        raise ValueError("Неизвестный режим")
    return dict(version=1, mode=mode, user="root", host="", port=2222, identity=None,
                installed=False, autostart=False, listen_led=False, disable_stun=False,
                led="rainbow", led_scope="speaking", display="eyes", phrases=DEFAULT_PHRASES.copy(),
                vpn=dict(enabled=False, autostart=False, required=False))


def normalize_phrase(value):
    if not isinstance(value, str):
        raise ValueError("Фраза должна быть текстом")
    words = re.findall("[а-яa-z0-9]+", value.lower().replace("ё", "е"))
    if words[:1] == ["алиса"]:
        words.pop(0)
    if len(words) > 1 and words[-1] == "пожалуйста":
        words.pop()
    result = " ".join(words)
    if not result or result == "алиса" or len(result.encode()) > 200:
        raise ValueError("После обращения к Алисе нужна фраза длиной 1–200 байт")
    return result


def command_file(phrases):
    if not isinstance(phrases, dict) or set(phrases) != set(DEFAULT_PHRASES):
        raise ValueError("Нужны четыре голосовые команды")
    phrases = [normalize_phrase(phrases[k]) for k in ("open", "new", "close", "previous")]
    if len(set(phrases)) < 4:
        raise ValueError("Фразы действий должны отличаться")
    return "".join(f"{i}\t{phrase}\n" for i, phrase in enumerate(phrases, 1)).encode()


def validate(value):
    if not isinstance(value, dict) or value.get("version") != 1 or value.get("mode") not in MODES:
        raise ValueError("Некорректный формат настроек")
    host = value.get("host")
    if not isinstance(host, str) or not re.fullmatch(r"(?!-)[\w.:%-]+", host):
        raise ValueError("Укажите корректный SSH-адрес. Сначала выполните настройку ssh.")
    port = value.get("port")
    if port is not None and (type(port) is not int or not 1 <= port <= 65535):
        raise ValueError("Некорректный SSH-порт")
    if value.get("user") and not re.fullmatch(r"(?!-)[a-zA-Z0-9_-]+", value["user"]):
        raise ValueError("Некорректный пользователь SSH")
    if "password" in value or value.get("ssh_auth") not in (None, "password", "empty-password"):
        raise ValueError("Пароли SSH нельзя сохранять")
    if (value.get("led") not in STYLES or value.get("led_scope", "speaking") not in LED_SCOPES
            or value.get("display", "eyes") not in ("eyes", "clock")):
        raise ValueError("Недопустимый стиль индикации")
    for option in ("installed", "autostart", "listen_led", "disable_stun", "midi_matrix", "midi_fire", "midi_eyes"):
        if type(value.get(option, False)) is not bool:
            raise ValueError("Ожидался логический параметр " + option)
    vpn = value.get("vpn")
    if not isinstance(vpn, dict) or any(type(vpn.get(f, False)) is not bool for f in ("enabled", "required", "autostart")):
        raise ValueError("Неверные параметры VPN")
    if vpn.get("required") and not vpn.get("enabled"):
        raise ValueError("При обязательном VPN прямое подключение запрещено")
    command_file(value.get("phrases"))


def config_path(mode):
    if mode not in MODES:
        raise ValueError("Неизвестный режим")
    root = BASE_HOME if mode == "bridge" and DEVICE != "default" else HOME
    return unlinked(unlinked(root / mode) / "config.json")


def load(mode):
    path = config_path(mode)
    if not path.exists():
        return defaults(mode)
    data = json.loads(path.read_bytes())
    if not isinstance(data, dict) or data.get("mode") != mode:
        raise ValueError("Файл принадлежит другому режиму")
    for key in ("listen_led", "led_scope", "disable_stun", "display"):
        data.setdefault(key, defaults(mode)[key])
    validate(data)
    return data


def save(value):
    validate(value)
    write_private(config_path(value["mode"]), value)
