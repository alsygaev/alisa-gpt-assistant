"""Run the pinned integration tests against the composed app, in isolated homes."""
import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "build/compat"
BRIDGE = APP / "engines/bridge"


def run(cwd, args, *, python=sys.executable, bash=False):
    with tempfile.TemporaryDirectory() as temp:
        sandbox = Path(temp)
        env = dict(os.environ, HOME=temp, ALISA_HOME=str(sandbox / "data"),
                   PYTHONDONTWRITEBYTECODE="1")
        for key in ("ALISA_NATIVE_DEVICE", "ALISA_WINDOWS_HANDOFF", "ALISA_UPDATE_WORKER",
                    "ALISA_SSH_CONFIG", "SSH_AUTH_SOCK"):
            env.pop(key, None)
        if bash:
            # Debian dash lacks read -t used by the target shell on the Station.
            (sandbox / "sh").symlink_to(shutil.which("bash"))
            env["PATH"] = temp + os.pathsep + env["PATH"]
        env["PYTHONPATH"] = os.pathsep.join([str(cwd), str(cwd / "tests"), env.get("PYTHONPATH", "")])
        print("Running:", python, *args[:3], "in", cwd, flush=True)
        subprocess.run([python, "-B", *args], env=env, cwd=cwd, check=True)


def suite(cwd, skip):
    names = sorted(f.stem for f in (cwd / "tests").glob("test_*.py") if f.stem not in skip)
    if not names:
        raise RuntimeError("Выполните python3 tools/prepare.py --tests")
    run(cwd, ["-m", "unittest", "-v", *names])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("suite", choices=["cli", "bridge", "windows"])
    p.add_argument("--fixture-python", default=sys.executable,
                   help="Интерпретатор для имитаторов маршрутов VPN")
    p.add_argument("--offline-dom", action="store_true", help="Загрузить HTML в память Chromium через Playwright")
    opt = p.parse_args()
    if not (APP / "runtime.json").exists():
        p.error("Сначала выполните python3 tools/prepare.py --tests")
    if opt.suite == "cli":
        run(APP, ["-m", "unittest", "-v", "test_vpn_startup"], python=opt.fixture_python)
        run(APP, ["-m", "unittest", "-v", "test_mini3_ring"], bash=True)
        suite(APP, {"test_vpn_startup", "test_mini3_ring"})
    elif opt.suite == "bridge":
        run(BRIDGE, ["scripts/build.py", "--target", "host"])
        split = {"test_browser_health", "test_voice_intro"} if opt.offline_dom else set()
        suite(BRIDGE, split)
        if opt.offline_dom:
            run(BRIDGE, [str(ROOT / "tools/check_dom.py")])
    else:
        run(APP, ["-m", "unittest", "discover", "-s", "windows/tests", "-v"])
