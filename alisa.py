#!/usr/bin/env python3
"""Entry point for source checkouts and assembled packages."""
import os
from pathlib import Path
import sys

sys.dont_write_bytecode = True


def launch(args):
    from alisa_cli import __version__, DEVELOPMENT, ROOT
    if sys.platform == "win32" and not DEVELOPMENT:
        from alisa_cli.win_access import profile_base
        profile_base()
    if args == ["--version"]:
        print(__version__)
        return 0
    if DEVELOPMENT and args[:1] == ["prepare"]:
        from tools.prepare import prepare
        if len(args) > 2:
            raise ValueError("alisa.py prepare [путь к локальному репозиторию Alisa Voice]")
        prepare(Path(args[1]) if len(args) == 2 else None)
        return 0
    if DEVELOPMENT and not (ROOT / "runtime.json").is_file():
        print("Alisa GPT Assistant · native | bridge\n"
              "Подготовьте компоненты: python3 alisa.py prepare [путь к Alisa Voice]\n"
              "Затем: python3 alisa.py selftest или python3 alisa.py --help")
        return 0 if args in (["--help"], ["-h"]) else 1
    if sys.platform == "win32":
        sys.path.insert(0, str(ROOT / "windows/vendor"))
        for output in (sys.stderr, sys.stdout):
            if hasattr(output, "reconfigure"):
                output.reconfigure(encoding="utf-8", errors="replace")
        from alisa_cli.windows import console_setup
        console_setup()
    if args == ["selftest"] and DEVELOPMENT:
        from alisa_cli.contracts import selftest
        return selftest()
    from alisa_cli import cli, updates
    try:
        return cli.main()
    except updates.UpdateScheduled as update:
        if sys.platform == "win32":
            from alisa_cli.state import write_private
            if not os.getenv("ALISA_WINDOWS_HANDOFF"):
                raise RuntimeError("Обновление требует запуска из alisa.cmd")
            write_private(os.environ["ALISA_WINDOWS_HANDOFF"],
                          dict(schema=1, executable=update.executable, arguments=update.arguments,
                               directory=update.directory, relaunch=update.relaunch))
            return 75
        os.chdir(update.directory)
        os.execv(update.executable, update.arguments)


if __name__ == "__main__":
    try:
        sys.exit(launch(sys.argv[1:]))
    except (OSError, ValueError, RuntimeError) as error:
        print(error, file=sys.stderr)
        sys.exit(1)
    except KeyboardInterrupt:
        sys.exit(130)
