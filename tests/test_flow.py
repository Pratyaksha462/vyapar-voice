import asyncio
import json
import os
import sys
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

try:
    import httpx  # noqa: F401
except ImportError:
    httpx = types.ModuleType("httpx")
    sys.modules["httpx"] = httpx

if not hasattr(httpx, "MockTransport"):
    class _ShimResponse:
        def __init__(self, status_code=200, json_data=None):
            self.status_code = status_code
            self._json_data = json_data

        def json(self):
            return self._json_data

    class _ShimRequest:
        def __init__(self, method, url, headers=None, content=b""):
            self.method = method
            self.url = url
            self.headers = headers or {}
            self.content = content

    class _ShimMockTransport:
        def __init__(self, handler):
            self.handler = handler

        async def handle_async_request(self, request):
            return self.handler(request)

    class _ShimAsyncClient:
        def __init__(self, timeout=None, transport=None, **_kwargs):
            self.timeout = timeout
            self.transport = transport

        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args):
            return False

        async def post(self, url, headers=None, json=None):
            import json as _json
            req = _ShimRequest("POST", url, headers=headers, content=_json.dumps(json or {}).encode())
            return await self.transport.handle_async_request(req)

    class _ShimTimeoutException(Exception):
        pass

    httpx.Response = _ShimResponse
    httpx.Request = _ShimRequest
    httpx.MockTransport = _ShimMockTransport
    httpx.AsyncClient = _ShimAsyncClient
    httpx.TimeoutException = _ShimTimeoutException

import app.flow as flow_mod  # noqa: E402


def _run(coro):
    return asyncio.run(coro)


class TestFlowTokenBrokerAndGlossary(unittest.TestCase):
    def setUp(self):
        self._old_key = os.environ.pop("WISPR_FLOW_API_KEY", None)
        self._old_base = os.environ.pop("WISPR_FLOW_BASE", None)
        self._old_cap = os.environ.pop("FLOW_TOKEN_DAILY_CAP", None)
        self._old_code = os.environ.pop("FLOW_ACCESS_CODE", None)
        flow_mod.reset_daily_cap_state()

    def tearDown(self):
        for env_name, prev in (
            ("WISPR_FLOW_API_KEY", self._old_key),
            ("WISPR_FLOW_BASE", self._old_base),
            ("FLOW_TOKEN_DAILY_CAP", self._old_cap),
            ("FLOW_ACCESS_CODE", self._old_code),
        ):
            if prev is not None:
                os.environ[env_name] = prev
            else:
                os.environ.pop(env_name, None)
        flow_mod.reset_daily_cap_state()

    def test_no_key_returns_available_false(self):
        res = _run(flow_mod.generate_client_token(client_id="dev-1"))
        self.assertEqual(res, {"available": False})
        self.assertFalse(flow_mod.is_flow_configured())

    def test_success_returns_jwt_and_never_leaks_org_key(self):
        org_key = "fl-secret-org-key-999"
        os.environ["WISPR_FLOW_API_KEY"] = org_key
        seen = {}

        def handler(request):
            seen["url"] = str(request.url)
            seen["auth"] = request.headers.get("Authorization") or request.headers.get("authorization")
            seen["body"] = json.loads(request.content.decode())
            return httpx.Response(200, json_data={"access_token": "jwt-client-abc", "expires_in": 600})

        # Support real httpx.Response(json=...) vs shim Response(json_data=...)
        def real_or_shim_handler(request):
            seen["url"] = str(request.url)
            seen["auth"] = request.headers.get("Authorization") or request.headers.get("authorization")
            seen["body"] = json.loads(request.content.decode())
            try:
                return httpx.Response(200, json={"access_token": "jwt-client-abc", "expires_in": 300})
            except TypeError:
                return httpx.Response(200, json_data={"access_token": "jwt-client-abc", "expires_in": 300})

        transport = httpx.MockTransport(real_or_shim_handler)
        res = _run(flow_mod.generate_client_token(client_id="dev-42", transport=transport))

        self.assertTrue(res["available"])
        self.assertEqual(res["access_token"], "jwt-client-abc")
        self.assertEqual(res["expires_in"], 300)
        self.assertEqual(res["ws_url"], "wss://platform-api.wisprflow.ai/api/v1/dash/client_ws")
        self.assertNotIn(org_key, json.dumps(res))
        self.assertEqual(seen["url"], "https://platform-api.wisprflow.ai/api/v1/dash/generate_access_token")
        self.assertEqual(seen["auth"], f"Bearer {org_key}")
        self.assertEqual(seen["body"]["client_id"], "dev-42")
        self.assertEqual(seen["body"]["duration_secs"], 300)
        self.assertEqual(seen["body"]["metadata"], {"app": "vyapar-voice"})

    def test_upstream_500_returns_unavailable_without_key_leak(self):
        org_key = "fl-secret-org-key-500"
        os.environ["WISPR_FLOW_API_KEY"] = org_key

        def handler(_request):
            try:
                return httpx.Response(500, json={"detail": f"bad key {org_key}"})
            except TypeError:
                return httpx.Response(500, json_data={"detail": f"bad key {org_key}"})

        transport = httpx.MockTransport(handler)
        res = _run(flow_mod.generate_client_token(client_id="dev-500", transport=transport))
        self.assertEqual(res, {"available": False, "reason": "flow_unavailable"})
        self.assertNotIn(org_key, json.dumps(res))

    def test_upstream_timeout_returns_unavailable(self):
        org_key = "fl-secret-org-key-timeout"
        os.environ["WISPR_FLOW_API_KEY"] = org_key

        def handler(_request):
            raise httpx.TimeoutException(f"Timeout calling {org_key}")

        transport = httpx.MockTransport(handler)
        res = _run(flow_mod.generate_client_token(client_id="dev-to", transport=transport))
        self.assertEqual(res, {"available": False, "reason": "flow_unavailable"})
        self.assertNotIn(org_key, json.dumps(res))

    def test_daily_cap_and_utc_rollover(self):
        os.environ["WISPR_FLOW_API_KEY"] = "fl-secret-cap-key"
        os.environ["FLOW_TOKEN_DAILY_CAP"] = "2"

        def ok_handler(_request):
            try:
                return httpx.Response(200, json={"access_token": "jwt-cap-ok", "expires_in": 300})
            except TypeError:
                return httpx.Response(200, json_data={"access_token": "jwt-cap-ok", "expires_in": 300})

        transport = httpx.MockTransport(ok_handler)
        r1 = _run(flow_mod.generate_client_token(client_id="dev-a", transport=transport, utc_date="2026-12-10"))
        r2 = _run(flow_mod.generate_client_token(client_id="dev-b", transport=transport, utc_date="2026-12-10"))
        r3 = _run(flow_mod.generate_client_token(client_id="dev-c", transport=transport, utc_date="2026-12-10"))

        self.assertTrue(r1["available"])
        self.assertTrue(r2["available"])
        self.assertEqual(r3, {"available": False, "reason": "cap"})

        # Next UTC day resets the cap across devices
        r4 = _run(flow_mod.generate_client_token(client_id="dev-c", transport=transport, utc_date="2026-12-11"))
        self.assertTrue(r4["available"])

    def test_access_code_constant_time_verification(self):
        self.assertTrue(flow_mod.verify_flow_access_code(None))
        self.assertFalse(flow_mod.is_access_code_required())

        os.environ["FLOW_ACCESS_CODE"] = "venue-secret-2026"
        self.assertTrue(flow_mod.is_access_code_required())
        self.assertFalse(flow_mod.verify_flow_access_code(None))
        self.assertFalse(flow_mod.verify_flow_access_code(""))
        self.assertFalse(flow_mod.verify_flow_access_code("wrong-code"))
        self.assertTrue(flow_mod.verify_flow_access_code("venue-secret-2026"))

    def test_glossary_contains_trade_and_product_terms(self):
        g = flow_mod.get_trade_glossary_terms()
        terms_lower = {t.lower() for t in g["terms"]}
        for expected in ("kodi", "darjan", "zari", "tana bana", "banarasi silk", "saree", "silk weave"):
            self.assertIn(expected, terms_lower)
        self.assertEqual(g["count"], len(g["terms"]))

    def test_browser_flow_asr_protocol_via_node(self):
        import shutil
        import subprocess
        node_bin = shutil.which("node") or ("/opt/homebrew/bin/node" if Path("/opt/homebrew/bin/node").is_file() else None)
        if not node_bin:
            self.skipTest("node not installed in this environment")
        proc = subprocess.run(
            [node_bin, str(ROOT / "tests" / "test_flow_asr.js")],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(proc.returncode, 0, f"node failed:\n{proc.stdout}\n{proc.stderr}")


if __name__ == "__main__":
    unittest.main()
