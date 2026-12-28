"""Render only the nine local browser fixtures in headless Chromium without file://."""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from urllib.parse import urlsplit, unquote

from playwright.sync_api import sync_playwright

BRIDGE = Path(__file__).resolve().parents[1] / "build/compat/engines/bridge"
sys.path[:0] = [str(BRIDGE), str(BRIDGE / "tests")]
import test_browser_health
import test_voice_intro


def check():
    modules = (test_browser_health, test_voice_intro)
    with tempfile.TemporaryDirectory() as work, patch.object(tempfile, "tempdir", work):

        def render(command, **kwargs):
            path = Path(unquote(urlsplit(command[-1]).path)).resolve()
            if (command[-2] != "--dump-dom" or not path.is_relative_to(Path(work))
                    or path.name not in {"fixture.html", "intro.html"}):
                raise ValueError("Разрешены только тестовые HTML-файлы")
            # unittest drives a separate event loop for each fixture. Keep Playwright
            # in its own child process so there is no shared browser or loop state.
            result = subprocess.run([sys.executable, "-B", __file__, "--render"],
                                    input=path.read_bytes(), capture_output=True, timeout=20, check=True)
            return result

        suite = unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromModule(m) for m in modules)
        adapter = SimpleNamespace(run=render)
        with patch.object(modules[0], "subprocess", adapter), patch.object(modules[1], "subprocess", adapter):
            return unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful()


if __name__ == "__main__":
    if sys.argv[1:] == ["--render"]:
        with sync_playwright() as driver:
            browser = driver.chromium.launch(executable_path=shutil.which("chromium"), chromium_sandbox=True,
                                             args=["--disable-background-networking"])
            try:
                page = browser.new_page(offline=True)
                page.route("**/*", lambda route: route.abort())
                page.set_content(sys.stdin.buffer.read().decode(), timeout=8000)
                print(page.content())
            finally:
                browser.close()
    else:
        sys.exit(0 if check() else 1)
