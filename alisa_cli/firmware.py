"""Model policy. A known firmware pair is evidence, not an admission ticket."""
import json
from pathlib import Path
import re

ARCHITECTURES = ("aarch64", "armv7l", "armv8l", "arm")
MODEL_NAMES = {
    "lite1": "Станция Лайт 1", "lite2": "Станция Лайт 2", "mini2": "Станция Мини 2",
    "bergamot": "Станция Мини 3", "yandexmidi": "Станция 2",
    "cucumber": "Станция Миди (экспериментально)",
}
WARNING = ("Эта сборка прошивки ещё не проверена. Установка разрешена, "
           "но работа микрофона, звука и голосовых команд не гарантируется.")
LIGHTING_UNAVAILABLE = "Модель не поддерживает управление подсветкой."
_BOARDS = json.loads(Path(__file__).with_name("models.json").read_bytes())
BUILDS = {name: (tuple(row["markers"]), [tuple(p) for p in row["known_pairs_maind_vqe"]])
          for name, row in _BOARDS.items()}
MAIND, VQE = BUILDS["lite2"][1][0]


def classify(device_tree, pair):
    if isinstance(device_tree, bytes):
        device_tree = device_tree.decode("ascii", "replace")
    found = set(device_tree.lower().replace("\0", " ").split())
    board = next((name for name, (tags, _) in BUILDS.items() if not found.isdisjoint(tags)), None)
    valid = len(pair) == 2 and all(isinstance(s, str) and re.fullmatch("[a-f0-9]{64}", s)
                                   for s in pair)
    if board is None:
        status = "unsupported-model"
    elif not valid:
        status = "unavailable"
    elif tuple(pair) in BUILDS[board][1]:
        status = "verified"
    else:
        status = "unverified"
    return dict(model=board, firmware_files_present=valid, firmware_status=status,
                firmware_abi_supported=status == "verified",
                warnings=[WARNING] if status == "unverified" else [])


def supports_lighting(model):
    return model is None or model in MODEL_NAMES


def apply_model(config, model):
    if model in MODEL_NAMES:
        config["model"] = model
