"""A real copy of the app plus a headless Chrome, for the DOM tests (not itself a test file: discovery ignores it).

    class TestSomething(BrowserHarness, unittest.TestCase):
        def test_x(self):
            async def steps(js, navigate):
                await navigate("/app")
                return await js("document.title")
            self.assertEqual(self.session(steps), "...")

The class skips itself (it does not fail) when Chrome, `websockets` or `uvicorn` is missing, or when Chrome / the server cannot be
started in this environment (for example a locked-down CI sandbox). `INIT_SCRIPTS` run in every frame before the page's own scripts.
"""

import asyncio
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def find_chrome():
    for candidate in (os.environ.get("CHROME_BIN"), "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                      shutil.which("google-chrome"), shutil.which("chromium"), shutil.which("chromium-browser")):
        if candidate and Path(candidate).exists():
            return candidate
    return None


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


try:
    import websockets  # noqa: F401
    import uvicorn  # noqa: F401
    HAVE_TOOLS = True
except ImportError:
    HAVE_TOOLS = False

AVAILABLE = bool(find_chrome()) and HAVE_TOOLS


def _wait(url, tries=80):
    for _ in range(tries):
        try:
            urllib.request.urlopen(url, timeout=1)
            return True
        except Exception:
            time.sleep(0.25)
    return False


class BrowserHarness:
    W, H = 390, 844
    INIT_SCRIPTS = ()

    @classmethod
    def setUpClass(cls):
        if not AVAILABLE:
            raise unittest.SkipTest("needs Chrome, websockets and uvicorn")
        cls.tmp = tempfile.TemporaryDirectory()
        cls.port, cls.cdp = free_port(), free_port()
        env = {**os.environ, "DB_PATH": str(Path(cls.tmp.name) / "browser.db"), "DEMO_MODE": "true", "VYAPAR_TODAY": "2026-12-13"}
        for k in ("LLM_API_KEY", "OPENAI_API_KEY", "LLM_ASSIST", "LLM_REWORD"):
            env.pop(k, None)
        cls.server = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--port", str(cls.port)], cwd=str(ROOT), env=env,
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        cls.chrome = subprocess.Popen([find_chrome(), "--headless=new", f"--remote-debugging-port={cls.cdp}", "--no-first-run",
                                       "--no-default-browser-check", "--no-sandbox", "--disable-gpu", "--disable-dev-shm-usage",
                                       f"--user-data-dir={cls.tmp.name}/chrome", "about:blank"],
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if not (_wait(f"http://127.0.0.1:{cls.port}/api/health") and _wait(f"http://127.0.0.1:{cls.cdp}/json")):
            cls.tearDownClass()
            raise unittest.SkipTest("Chrome or the app could not be started in this environment")

    @classmethod
    def tearDownClass(cls):
        for name in ("chrome", "server"):
            proc = getattr(cls, name, None)
            if proc is None:
                continue
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except Exception:
                proc.kill()
        tmp = getattr(cls, "tmp", None)
        if tmp is not None:
            tmp.cleanup()

    def api(self, method, path, body=None, device="browser-test-device"):
        """Call the app directly (for set-up: create a brief, record a buyer message ...)."""
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=data, method=method,
                                     headers={"Content-Type": "application/json", "X-Device-Id": device})
        return json.load(urllib.request.urlopen(req, timeout=30))

    def session(self, steps):
        """Run `steps(js, navigate)` against one fresh page. `js(expr)` evaluates in the page and returns the value."""
        import websockets

        async def main():
            tabs = json.load(urllib.request.urlopen(f"http://127.0.0.1:{self.cdp}/json"))
            page = next(t for t in tabs if t["type"] == "page")
            async with websockets.connect(page["webSocketDebuggerUrl"], max_size=50_000_000) as ws:
                counter, pending = [0], {}

                async def reader():
                    async for raw in ws:
                        m = json.loads(raw)
                        if "id" in m and m["id"] in pending:
                            pending[m["id"]].set_result(m)

                task = asyncio.get_event_loop().create_task(reader())

                async def send(method, **params):
                    counter[0] += 1
                    fut = asyncio.get_event_loop().create_future()
                    pending[counter[0]] = fut
                    await ws.send(json.dumps({"id": counter[0], "method": method, "params": params}))
                    return (await fut).get("result", {})

                async def js(expr):
                    r = await send("Runtime.evaluate", expression=expr, returnByValue=True, awaitPromise=True)
                    if "exceptionDetails" in r:
                        raise AssertionError(r["exceptionDetails"].get("exception", {}).get("description", "page error")[:300])
                    return r["result"].get("value")

                async def navigate(path, wait=2.2):
                    await send("Page.navigate", url=f"http://127.0.0.1:{self.port}{path}")
                    await asyncio.sleep(wait)

                await send("Page.enable")
                await send("Runtime.enable")
                await send("Emulation.setDeviceMetricsOverride", width=self.W, height=self.H, deviceScaleFactor=2, mobile=True)
                for source in self.INIT_SCRIPTS:
                    await send("Page.addScriptToEvaluateOnNewDocument", source=source)
                try:
                    return await steps(js, navigate)
                finally:
                    task.cancel()

        return asyncio.run(main())
