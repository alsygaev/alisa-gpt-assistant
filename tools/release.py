"""Linux package installer invoked directly or by the external update worker."""
import argparse
from pathlib import Path
import shlex
import sys

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from alisa_cli import app_install, __version__


def install(record=None):
    target = "linux-x86_64"
    app_install.validate(ROOT, target, __version__, strict=True)
    prefix = Path.home() / ".local"
    app = prefix / "share/alisa-voice"
    launcher = prefix / "bin/alisa"
    if (app / ".git").exists() or launcher.is_symlink() or (
            launcher.exists() and str(app / "alisa.py") not in launcher.read_text(encoding="utf-8")):
        raise RuntimeError("Каталог или команда alisa уже заняты. Изменений нет.")
    launcher.parent.mkdir(parents=True, exist_ok=True)
    if ROOT == app.resolve():
        raise RuntimeError("Уже установлено. Для запуска используйте alisa.")
    result = app_install.replace(ROOT, app, target, record_path=record)
    try:
        script = '#!/bin/sh\nexec python3 -B ' + shlex.quote(str(app / "alisa.py")) + ' "$@"\n'
        write_launcher(launcher, script)
    except BaseException:
        if result.get("backup"):
            app_install.rollback(result)
        raise
    print("Установлено:", launcher)


def write_launcher(path, script):
    import tempfile
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, encoding="utf-8", delete=False) as out:
        out.write(script)
    staged = Path(out.name)
    try:
        staged.chmod(0o755)
        staged.replace(path)
    finally:
        staged.unlink(missing_ok=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--install", action="store_true", required=True)
    parser.add_argument("--record", type=Path)
    install(parser.parse_args().record)
