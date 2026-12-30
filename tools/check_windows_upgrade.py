"""Exercise the actual two package manifests on disk, without running Windows code."""
from pathlib import Path
import argparse
import sys
import tempfile

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))
from alisa_cli import __version__, app_install, updates

TARGET = "windows-amd64"


def unpack(archive, directory, version):
    digest = updates.checksum(Path(str(archive) + ".sha256").read_text(encoding="ascii"))
    if app_install.file_hash(archive) != digest:
        raise ValueError(f"Контрольная сумма {archive.name} не совпадает")
    directory.mkdir()
    source = updates.unpack(archive, directory, TARGET)
    app_install.validate(source, TARGET, version, strict=True)
    return source


def check(old, new):
    with tempfile.TemporaryDirectory(dir=BASE / "build") as tmp:
        base = Path(tmp)
        destination = base / "installed/app"
        source = unpack(old, base / "old", "0.3.12")
        candidate = unpack(new, base / "new", __version__)
        app_install.replace(source, destination, TARGET)
        state = destination.parent / "state"
        files = ("native/session.json", "native/config.json", "devices/fixture/native/vless.json")
        for path in files:
            (state / path).parent.mkdir(parents=True, exist_ok=True)
            (state / path).write_bytes(b"synthetic unchanged fixture")

        def verify(version):
            app_install.validate(destination, TARGET, version, strict=True)
            if any((state / path).read_bytes() != b"synthetic unchanged fixture" for path in files):
                raise RuntimeError("Нарушена целостность состояния")

        record = app_install.replace(candidate, destination, TARGET)
        verify(__version__)
        app_install.rollback(record)
        verify("0.3.12")
        print(f"Windows files 0.3.12 -> {__version__} -> 0.3.12, state unchanged")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path)
    parser.add_argument("current", type=Path)
    args = parser.parse_args()
    check(args.previous, args.current)
