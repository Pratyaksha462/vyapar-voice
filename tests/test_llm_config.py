"""U0: provider plumbing and key hygiene.

* LLM_API_KEY / LLM_BASE_URL / LLM_MODEL are preferred, the OPENAI_* names still work (nothing breaks for an existing .env).
* The ASR path uses ONLY ASR_API_KEY / ASR_BASE_URL / ASR_MODEL. A text-model (for example Gemini) configuration never
  reaches the speech endpoint, whatever is or is not set for it.
* /api/health says whether an LLM is configured and on which HOST, and never anything of the key.
* scripts/llm_ping.py checks the endpoint, the model and JSON mode, and never prints the key.
"""

import asyncio
import base64
import importlib.util
import json
import os
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

try:
    import httpx  # noqa: F401
except ImportError:
    sys.modules["httpx"] = types.ModuleType("httpx")

from app import engine, llm_config  # noqa: E402

try:
    from fastapi.testclient import TestClient
    import app.main as main_mod

    HAS_FASTAPI = True
except ImportError:
    HAS_FASTAPI = False

GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta/openai"
GEMINI_KEY = "AIzaSy-FAKE-GEMINI-KEY-FOR-TESTS"
OLD_OPENAI_KEY = "sk-FAKE-OLD-OPENAI-KEY"
ASR_KEY = "asr-FAKE-SPEECH-KEY"
ENV_NAMES = ("LLM_API_KEY", "LLM_BASE_URL", "LLM_MODEL", "OPENAI_API_KEY", "OPENAI_BASE_URL", "OPENAI_MODEL",
             "ASR_API_KEY", "ASR_BASE_URL", "ASR_MODEL", "LLM_ASSIST", "LLM_REWORD", "LLM_ASSIST_EXAMPLES")


class EnvCase(unittest.TestCase):
    def setUp(self):
        self._saved = {k: os.environ.get(k) for k in ENV_NAMES}
        for k in ENV_NAMES:
            os.environ.pop(k, None)

    def tearDown(self):
        for k, v in self._saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def gemini(self):
        os.environ.update({"LLM_API_KEY": GEMINI_KEY, "LLM_BASE_URL": GEMINI_BASE, "LLM_MODEL": "gemini-2.0-flash"})

    def use_temp_database(self):
        """The app creates its SQLite file on start: keep it away from the real data folder."""
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        old = main_mod.DB_PATH
        self.addCleanup(setattr, main_mod, "DB_PATH", old)
        main_mod.DB_PATH = Path(tmp.name) / "test.db"
        main_mod._rate_buckets.clear()


class TestPreferredNamesAndFallbacks(EnvCase):
    def test_nothing_set_means_no_llm_and_the_defaults(self):
        self.assertFalse(llm_config.llm_configured())
        self.assertEqual((llm_config.llm_api_key(), llm_config.llm_host()), ("", None))
        self.assertEqual((llm_config.llm_base_url(), llm_config.llm_model()), ("https://api.openai.com/v1", "gpt-4o-mini"))

    def test_the_llm_names_win_over_the_openai_names(self):
        os.environ.update({"OPENAI_API_KEY": OLD_OPENAI_KEY, "OPENAI_BASE_URL": "https://old.example/v1/", "OPENAI_MODEL": "old-model"})
        self.gemini()
        self.assertEqual(llm_config.llm_api_key(), GEMINI_KEY)
        self.assertEqual(llm_config.llm_base_url(), GEMINI_BASE)
        self.assertEqual(llm_config.llm_model(), "gemini-2.0-flash")

    def test_the_old_openai_names_still_work_on_their_own(self):
        os.environ.update({"OPENAI_API_KEY": OLD_OPENAI_KEY, "OPENAI_BASE_URL": "https://old.example/v1/", "OPENAI_MODEL": "old-model"})
        self.assertTrue(llm_config.llm_configured())
        self.assertEqual((llm_config.llm_api_key(), llm_config.llm_base_url(), llm_config.llm_model()),
                         (OLD_OPENAI_KEY, "https://old.example/v1", "old-model"))        # a trailing slash is removed

    def test_each_name_falls_back_on_its_own(self):
        os.environ.update({"LLM_API_KEY": GEMINI_KEY, "OPENAI_BASE_URL": "https://old.example/v1", "OPENAI_MODEL": "old-model"})
        self.assertEqual((llm_config.llm_api_key(), llm_config.llm_base_url(), llm_config.llm_model()),
                         (GEMINI_KEY, "https://old.example/v1", "old-model"))

    def test_blank_values_count_as_not_set(self):
        os.environ.update({"LLM_API_KEY": "   ", "OPENAI_API_KEY": ""})
        self.assertFalse(llm_config.llm_configured())

    def test_the_host_is_only_the_host(self):
        self.gemini()
        self.assertEqual(llm_config.llm_host(), "generativelanguage.googleapis.com")
        os.environ["LLM_BASE_URL"] = "http://localhost:11434/v1"
        self.assertEqual(llm_config.llm_host(), "localhost")

    def test_flags_are_off_unless_set_and_need_an_llm(self):
        os.environ["LLM_ASSIST"] = "1"
        self.assertFalse(llm_config.assist_enabled(), "a flag without a key does nothing")
        self.gemini()
        self.assertTrue(llm_config.assist_enabled())
        self.assertFalse(llm_config.reword_enabled())
        os.environ["LLM_REWORD"] = "on"
        self.assertTrue(llm_config.reword_enabled())
        os.environ["LLM_ASSIST"] = "0"
        self.assertFalse(llm_config.assist_enabled())

    def test_redact_removes_every_configured_key(self):
        self.gemini()
        os.environ["ASR_API_KEY"] = ASR_KEY
        shown = llm_config.redact(f"failed with Bearer {GEMINI_KEY} and {ASR_KEY}")
        self.assertNotIn(GEMINI_KEY, shown)
        self.assertNotIn(ASR_KEY, shown)

    def test_the_engines_llm_calls_use_the_shared_configuration(self):
        self.gemini()
        self.assertEqual((engine._llm_api_key(), engine._openai_base_url()), (GEMINI_KEY, GEMINI_BASE))


class _Resp:
    def __init__(self, payload, status=200):
        self._payload, self.status_code = payload, status
        self.text = json.dumps(payload)

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")

    def json(self):
        return self._payload


class _RecordingAsyncClient:
    """Stands in for httpx.AsyncClient: records every call so a test can say where a key or a URL went."""

    calls = []

    def __init__(self, *args, **kwargs):
        pass

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def post(self, url, headers=None, json=None, data=None, files=None, **kwargs):
        _RecordingAsyncClient.calls.append({"url": url, "headers": dict(headers or {}), "json": json, "data": data})
        if url.endswith("/audio/transcriptions"):
            return _Resp({"text": "pachas piece"})
        return _Resp({"choices": [{"message": {"content": json_dumps({"english_draft": "x", "local_readback": "y"})}}]})


def json_dumps(value):
    return json.dumps(value)


def run(coro):
    return asyncio.new_event_loop().run_until_complete(coro)


class TestTheSpeechPathNeverUsesTheTextModelsSettings(EnvCase):
    def setUp(self):
        super().setUp()
        _RecordingAsyncClient.calls = []
        patcher = mock.patch.object(engine.httpx, "AsyncClient", _RecordingAsyncClient, create=True)
        patcher.start()
        self.addCleanup(patcher.stop)

    def transcribe(self):
        return run(engine.transcribe_audio_bytes(b"fake-audio", "audio/webm", "hi"))

    def test_a_gemini_style_llm_configuration_does_not_switch_speech_on_or_reach_it(self):
        self.gemini()
        os.environ["OPENAI_API_KEY"] = OLD_OPENAI_KEY
        out = self.transcribe()
        self.assertTrue(out["needs_key_fallback"] and not out["ok"])
        self.assertEqual(_RecordingAsyncClient.calls, [], "no request of any kind was made to anywhere")

    def test_with_its_own_key_speech_goes_to_the_default_speech_endpoint_never_the_llm_one(self):
        self.gemini()
        os.environ["ASR_API_KEY"] = ASR_KEY                                    # no ASR_BASE_URL on purpose
        out = self.transcribe()
        self.assertTrue(out["ok"])
        (call,) = _RecordingAsyncClient.calls
        self.assertEqual(call["url"], "https://api.openai.com/v1/audio/transcriptions")
        self.assertEqual(call["headers"], {"Authorization": f"Bearer {ASR_KEY}"})
        self.assertNotIn("generativelanguage", call["url"])
        self.assertNotIn(GEMINI_KEY, json.dumps(call, default=str))
        self.assertEqual(call["data"]["model"], "whisper-1")                  # not the text model's name

    def test_speech_uses_its_own_base_url_and_model(self):
        self.gemini()
        os.environ.update({"ASR_API_KEY": ASR_KEY, "ASR_BASE_URL": "https://speech.example/v1/", "ASR_MODEL": "my-whisper"})
        self.transcribe()
        (call,) = _RecordingAsyncClient.calls
        self.assertEqual(call["url"], "https://speech.example/v1/audio/transcriptions")
        self.assertEqual(call["data"]["model"], "my-whisper")

    def test_the_old_openai_key_alone_no_longer_switches_speech_on(self):
        os.environ["OPENAI_API_KEY"] = OLD_OPENAI_KEY
        self.assertTrue(self.transcribe()["needs_key_fallback"])
        self.assertEqual(_RecordingAsyncClient.calls, [])

    def test_the_text_model_calls_go_to_the_llm_endpoint_with_the_llm_key(self):
        self.gemini()
        os.environ["ASR_API_KEY"] = ASR_KEY
        os.environ["ASR_BASE_URL"] = "https://speech.example/v1"
        run(engine._call_openai_llm("pachas piece", [], "hi"))
        (call,) = _RecordingAsyncClient.calls
        self.assertEqual(call["url"], f"{GEMINI_BASE}/chat/completions")
        self.assertEqual(call["headers"], {"Authorization": f"Bearer {GEMINI_KEY}"})
        self.assertEqual(call["json"]["model"], "gemini-2.0-flash")
        self.assertNotIn(ASR_KEY, json.dumps(call, default=str))

    @unittest.skipUnless(HAS_FASTAPI, "fastapi/testclient not installed")
    def test_the_transcribe_route_follows_the_same_rule(self):
        self.use_temp_database()
        self.gemini()
        with TestClient(main_mod.app) as client:
            r = client.post("/api/transcribe", json={"audio_b64": base64.b64encode(b"x" * 64).decode(), "mime_type": "audio/webm", "lang": "hi"})
            self.assertEqual(r.status_code, 200, r.text)
            self.assertTrue(r.json()["needs_key_fallback"])
            self.assertEqual(_RecordingAsyncClient.calls, [], "an LLM-only configuration made no speech request")
            os.environ["ASR_API_KEY"] = ASR_KEY
            r = client.post("/api/transcribe", json={"audio_b64": base64.b64encode(b"x" * 64).decode(), "mime_type": "audio/webm", "lang": "hi"})
            self.assertEqual(r.status_code, 200, r.text)
        (call,) = _RecordingAsyncClient.calls
        self.assertTrue(call["url"].startswith("https://api.openai.com/v1/"), call["url"])
        self.assertEqual(call["headers"], {"Authorization": f"Bearer {ASR_KEY}"})


@unittest.skipUnless(HAS_FASTAPI, "fastapi/testclient not installed")
class TestHealthAndStatusNeverShowTheKey(EnvCase):
    def get(self, path):
        self.use_temp_database()
        with TestClient(main_mod.app) as client:
            r = client.get(path)
        self.assertEqual(r.status_code, 200)
        return r.text, r.json()

    def test_no_llm_configured(self):
        _, health = self.get("/api/health")
        self.assertEqual(health["llm"], {"configured": False, "host": None, "assist": False, "reword": False, "assist_examples": 0})
        self.assertEqual(health["engine_mode"], "rules")

    def test_configured_shows_the_host_only(self):
        self.gemini()
        text, health = self.get("/api/health")
        self.assertEqual(health["llm"], {"configured": True, "host": "generativelanguage.googleapis.com", "assist": False, "reword": False, "assist_examples": 0})
        self.assertEqual(health["engine_mode"], "llm")
        os.environ.update({"LLM_ASSIST": "1", "LLM_REWORD": "1"})
        _, health = self.get("/api/health")
        self.assertEqual((health["llm"]["assist"], health["llm"]["reword"]), (True, True))
        for secret in (GEMINI_KEY, "gemini-2.0-flash", "/v1beta/openai"):
            self.assertNotIn(secret, text, f"health must not reveal {secret!r}")

    def test_the_old_names_report_the_same_way(self):
        os.environ.update({"OPENAI_API_KEY": OLD_OPENAI_KEY, "OPENAI_BASE_URL": "https://old.example/v1"})
        text, health = self.get("/api/health")
        self.assertEqual(health["llm"], {"configured": True, "host": "old.example", "assist": False, "reword": False, "assist_examples": 0})
        self.assertNotIn(OLD_OPENAI_KEY, text)

    def test_status_does_not_call_speech_configured_because_a_text_model_is(self):
        self.gemini()
        text, status = self.get("/api/status")
        self.assertTrue(status["openai_key_set"])
        self.assertFalse(status["asr_key_set"])
        self.assertNotIn(GEMINI_KEY, text)
        os.environ["ASR_API_KEY"] = ASR_KEY
        text, status = self.get("/api/status")
        self.assertTrue(status["asr_key_set"])
        self.assertNotIn(ASR_KEY, text)


def load_ping():
    spec = importlib.util.spec_from_file_location("llm_ping", ROOT / "scripts" / "llm_ping.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class _FakeSyncClient:
    def __init__(self, models_status=200, chat_content='{"ok": true}', chat_status=200, boom=None):
        self.models_status, self.chat_content, self.chat_status, self.boom = models_status, chat_content, chat_status, boom
        self.calls = []

    def get(self, url, headers=None):
        self.calls.append(("GET", url, dict(headers or {})))
        if self.models_status != 200:
            return _Resp({}, self.models_status)
        return _Resp({"data": [{"id": "models/gemini-2.0-flash"}, {"id": "other"}]})

    def post(self, url, headers=None, json=None):
        self.calls.append(("POST", url, dict(headers or {}), json))
        if self.boom:
            raise self.boom
        return _Resp({"choices": [{"message": {"content": self.chat_content}}]}, self.chat_status)

    def close(self):
        pass


class TestThePingScript(EnvCase):
    def run_ping(self, client, argv=()):
        ping = load_ping()
        lines = []
        code = ping.ping(list(argv), client_factory=lambda timeout: client, out=lines.append)
        return code, "\n".join(lines)

    def test_without_a_configured_llm_it_says_so_and_exits_2(self):
        code, text = self.run_ping(_FakeSyncClient())
        self.assertEqual(code, 2)
        self.assertIn("No LLM configured", text)

    def test_a_good_endpoint_prints_host_model_latency_and_json_mode_and_never_the_key(self):
        self.gemini()
        client = _FakeSyncClient()
        code, text = self.run_ping(client, ["--repeat", "3"])
        self.assertEqual(code, 0, text)
        for expected in ("generativelanguage.googleapis.com", "gemini-2.0-flash", "'gemini-2.0-flash' is listed", "3/3 answered", "median", "json mode: OK", "all good"):
            self.assertIn(expected, text)
        self.assertNotIn(GEMINI_KEY, text)
        chat = [c for c in client.calls if c[0] == "POST"]
        self.assertEqual(len(chat), 3)
        self.assertEqual(chat[0][1], f"{GEMINI_BASE}/chat/completions")
        self.assertEqual(chat[0][3]["response_format"], {"type": "json_object"})
        self.assertEqual(chat[0][2], {"Authorization": f"Bearer {GEMINI_KEY}"})

    def test_a_server_without_a_model_list_is_not_an_error(self):
        self.gemini()
        code, text = self.run_ping(_FakeSyncClient(models_status=404))
        self.assertEqual(code, 0, text)
        self.assertIn("only informational", text)

    def test_json_mode_not_honoured_is_reported(self):
        self.gemini()
        code, text = self.run_ping(_FakeSyncClient(chat_content="Sure! here you go"))
        self.assertEqual(code, 1)
        self.assertIn("FAILED", text)

    def test_http_errors_and_timeouts_are_reported_without_the_key(self):
        self.gemini()
        code, text = self.run_ping(_FakeSyncClient(chat_status=401))
        self.assertEqual(code, 1)
        self.assertIn("HTTP 401", text)
        code, text = self.run_ping(_FakeSyncClient(boom=RuntimeError(f"timed out talking with key {GEMINI_KEY}")))
        self.assertEqual(code, 1)
        self.assertNotIn(GEMINI_KEY, text)


if __name__ == "__main__":
    unittest.main()
