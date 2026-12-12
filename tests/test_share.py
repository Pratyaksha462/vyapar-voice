"""L3: single-thread share links.

A buyer makes a 2-hour, HMAC-signed link for the LIVE artisan's thread; the artisan opens it on any device and can
read that one brief and submit one quote, nothing else. Covers tampered / expired / wrong-thread tokens, the scope
limits, rate limits, the ownership rules for the draft, no leakage between devices, and that the same-browser path is
untouched.
"""

import base64
import json
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import types
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

try:
    import httpx  # noqa: F401
except ImportError:
    sys.modules["httpx"] = types.ModuleType("httpx")

from app import share  # noqa: E402
from app.share import ShareTokenError, make_token, secret_from_env, verify_token  # noqa: E402

try:
    from fastapi.testclient import TestClient
    import app.main as main_mod

    HAS_FASTAPI = True
except ImportError:
    HAS_FASTAPI = False

SECRET = b"unit-test-secret-0123456789abcdef"
NOW = 1_800_000_000
BRIEF = "20 Madhubani paintings A3 size, budget 1500 rupees each, 15 jan tak"
QUOTE_TEXT = "madhubani painting 20 pieces 1300 rupees each 10 days"
FORBIDDEN_KEYS = {"quote", "order", "orders", "device_id", "entities", "threads", "history", "declared_ids", "brief_id", "draft_id"}


def b64(raw):
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def keys_anywhere(node):
    if isinstance(node, dict):
        for k, v in node.items():
            yield k
            yield from keys_anywhere(v)
    elif isinstance(node, list):
        for v in node:
            yield from keys_anywhere(v)


class TestToken(unittest.TestCase):
    def test_round_trip_two_hours_and_a_short_url_safe_token(self):
        token, exp = make_token(SECRET, 42, NOW, nonce=b"\x00\x00\x00\x07")
        self.assertEqual(exp, NOW + 7200)
        self.assertEqual(share.TTL_SECONDS, 7200)
        self.assertEqual(verify_token(SECRET, token, NOW), (42, NOW + 7200))
        self.assertEqual(verify_token(SECRET, token, NOW, thread_id=42), (42, NOW + 7200))
        self.assertRegex(token, r"^[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$")
        self.assertLessEqual(len(token), 45)                           # short enough for a small QR code
        a, _ = make_token(SECRET, 42, NOW)
        b, _ = make_token(SECRET, 42, NOW)
        self.assertNotEqual(a, b)                                       # a fresh nonce every time

    def test_expiry_is_exact(self):
        token, exp = make_token(SECRET, 5, NOW)
        verify_token(SECRET, token, exp - 1)
        for moment in (exp, exp + 1, exp + 86400):
            with self.assertRaises(ShareTokenError) as ctx:
                verify_token(SECRET, token, moment)
            self.assertEqual(ctx.exception.reason, "expired")

    def test_no_single_character_edit_verifies(self):
        token, _ = make_token(SECRET, 42, NOW)
        for i in range(len(token)):
            for replacement in "AB-_xz09.":
                edited = token[:i] + replacement + token[i + 1:]
                if edited == token:
                    continue
                with self.assertRaises(ShareTokenError, msg=f"position {i} -> {replacement!r}"):
                    verify_token(SECRET, edited, NOW)

    def test_a_forged_payload_with_the_old_signature_fails(self):
        token, exp = make_token(SECRET, 42, NOW, nonce=b"\x00\x00\x00\x01")
        _, tag = token.split(".")
        for forged in (struct.pack(">BIII", 1, 43, exp, 1), struct.pack(">BIII", 1, 42, exp + 99999, 1), struct.pack(">BIII", 1, 42, exp, 2)):
            with self.assertRaises(ShareTokenError) as ctx:
                verify_token(SECRET, f"{b64(forged)}.{tag}", NOW)
            self.assertEqual(ctx.exception.reason, "bad_signature")

    def test_a_token_signed_with_another_secret_fails(self):
        token, _ = make_token(b"some-other-secret-value-0123456789", 42, NOW)
        with self.assertRaises(ShareTokenError) as ctx:
            verify_token(SECRET, token, NOW)
        self.assertEqual(ctx.exception.reason, "bad_signature")

    def test_a_token_is_for_one_thread(self):
        token, _ = make_token(SECRET, 42, NOW)
        with self.assertRaises(ShareTokenError) as ctx:
            verify_token(SECRET, token, NOW, thread_id=43)
        self.assertEqual(ctx.exception.reason, "wrong_thread")

    def test_malformed_input_is_refused_not_crashed_on(self):
        token, _ = make_token(SECRET, 42, NOW)
        for junk in ("", ".", "abc", "a.b.c", "....", token + "x", token.replace(".", ":"), "x" * 500, " " + token, token.upper(), None, 123, b"x.y"):
            with self.assertRaises(ShareTokenError, msg=repr(junk)):
                verify_token(SECRET, junk, NOW)

    def test_the_version_is_part_of_what_is_signed(self):
        payload = struct.pack(">BIII", 2, 42, NOW + 100, 1)
        tag = share._tag(SECRET, payload)
        with self.assertRaises(ShareTokenError) as ctx:
            verify_token(SECRET, f"{b64(payload)}.{b64(tag)}", NOW)
        self.assertEqual(ctx.exception.reason, "malformed")

    def test_bad_inputs_to_make_token(self):
        for bad_id in (0, -1, 2 ** 32):
            with self.assertRaises(ValueError):
                make_token(SECRET, bad_id, NOW)
        with self.assertRaises(ValueError):
            make_token(b"", 1, NOW)

    def test_constant_time_comparison_and_env_secret(self):
        self.assertIn("hmac.compare_digest", Path(share.__file__).read_text(encoding="utf-8"))
        with mock.patch.dict(os.environ, {"SHARE_SECRET": "  from-env  "}):
            self.assertEqual(secret_from_env(), b"from-env")
        with mock.patch.dict(os.environ, {"SHARE_SECRET": "   "}):
            self.assertIsNone(secret_from_env())
        with mock.patch.dict(os.environ):
            os.environ.pop("SHARE_SECRET", None)
            self.assertIsNone(secret_from_env())


@unittest.skipUnless(HAS_FASTAPI, "fastapi/testclient not installed")
class ApiCase(unittest.TestCase):
    def setUp(self):
        self._env = mock.patch.dict(os.environ, {"VYAPAR_TODAY": "2026-12-11"})
        self._env.start()
        for name in ("SHARE_SECRET", "PUBLIC_BASE_URL", "OPENAI_API_KEY", "LLM_API_KEY", "ASR_API_KEY"):
            os.environ.pop(name, None)
        self.tmp = tempfile.TemporaryDirectory()
        main_mod.DB_PATH = Path(self.tmp.name) / "test.db"
        main_mod._rate_buckets.clear()
        main_mod._share_secret_cache.clear()
        main_mod.init_db()
        self.client = TestClient(main_mod.app)
        self.buyer = {"X-Device-Id": "buyer-dev-1"}
        self.art = {"X-Device-Id": "artisan-dev-X"}
        self.art2 = {"X-Device-Id": "artisan-dev-Y"}
        self.bid = self.call("POST", "/api/brief", self.buyer, text=BRIEF)["brief_id"]
        threads = self.call("POST", f"/api/briefs/{self.bid}/send", self.buyer, artisan_ids=["sample-03", "sample-01"], live_artisan_id="sample-03")["threads"]
        by = {t["artisan"]["id"]: t["id"] for t in threads}
        self.live, self.sim = by["sample-03"], by["sample-01"]

    def tearDown(self):
        main_mod._rate_buckets.clear()
        main_mod._share_secret_cache.clear()
        self._env.stop()
        self.tmp.cleanup()

    def call(self, method, path, headers=None, expect=200, **body):
        r = self.client.request(method, path, headers=headers or {}, json=body or None)
        self.assertEqual(r.status_code, expect, f"{method} {path}: {r.text}")
        return r.json()

    def share(self, thread_id=None, headers=None, expect=200):
        return self.call("POST", f"/api/threads/{thread_id or self.live}/share", headers or self.buyer, expect=expect)

    @staticmethod
    def token_of(link):
        return parse_qs(urlparse(link["url"]).query)["share"][0]

    def read(self, token, thread_id=None, headers=None, expect=200):
        h = {"X-Share-Token": token, **(headers if headers is not None else self.art)} if token is not None else dict(headers or self.art)
        return self.call("GET", f"/api/shared/threads/{thread_id or self.live}", h, expect=expect)

    def quote(self, token, draft_id, thread_id=None, headers=None, expect=200):
        h = {**(headers if headers is not None else self.art)}
        if token is not None:
            h["X-Share-Token"] = token
        return self.call("POST", f"/api/shared/threads/{thread_id or self.live}/quote", h, expect=expect, draft_id=draft_id)

    def draft(self, headers, text=QUOTE_TEXT, confirm=True):
        d = self.call("POST", "/api/draft", headers, transcript=text, lang="hi")
        if confirm:
            self.call("POST", "/api/confirm", headers, draft_id=d["draft_id"])
        return d["draft_id"]


class TestCreatingALink(ApiCase):
    def test_only_the_owner_can_share_only_the_live_thread_for_two_hours(self):
        with mock.patch.object(main_mod, "_now_epoch", return_value=NOW):
            link = self.share()
        self.assertEqual(link["expires_at"], datetime.fromtimestamp(NOW + 7200, tz=timezone.utc).isoformat().replace("+00:00", "Z"))
        self.assertEqual((link["expires_in_seconds"], link["thread_id"], link["scope"]), (7200, self.live, ["read_brief", "submit_quote"]))
        self.assertTrue(link["url"].startswith(f"http://testserver/?thread={self.live}&share="))
        self.assertEqual(set(link), {"url", "expires_at", "expires_in_seconds", "thread_id", "scope"})
        self.assertEqual(verify_token(main_mod._share_secret(), self.token_of(link), NOW, self.live), (self.live, NOW + 7200))
        self.share(self.sim, expect=409)                                      # sample artisans do not answer
        self.share(self.live, self.art, expect=404)                           # another device cannot make a link
        self.share(99999, expect=404)
        self.call("POST", f"/api/threads/{self.live}/share", {}, expect=400)  # no device id

    def test_a_decided_thread_cannot_be_shared(self):
        self.call("POST", f"/api/threads/{self.live}/decline", self.buyer)
        self.share(expect=409)

    def test_public_base_url_is_used_when_set(self):
        with mock.patch.dict(os.environ, {"PUBLIC_BASE_URL": "https://vyapar-voice.onrender.com/"}):
            self.assertTrue(self.share()["url"].startswith(f"https://vyapar-voice.onrender.com/?thread={self.live}&share="))

    def test_a_link_for_an_unreachable_host_still_has_a_short_token(self):
        self.assertLessEqual(len(self.token_of(self.share())), 45)


class TestTheSecret(ApiCase):
    def test_share_secret_from_the_environment_is_used_and_changing_it_revokes_links(self):
        with mock.patch.dict(os.environ, {"SHARE_SECRET": "first-secret"}):
            link = self.share()
            self.assertEqual(verify_token(b"first-secret", self.token_of(link), int(__import__("time").time()), self.live)[0], self.live)
            self.read(self.token_of(link))
        with mock.patch.dict(os.environ, {"SHARE_SECRET": "second-secret"}):
            self.read(self.token_of(link), expect=403)                       # rotated: every old link is dead
        with sqlite_conn() as conn:
            self.assertEqual(conn.execute("SELECT COUNT(*) FROM app_secrets").fetchone()[0], 0)   # nothing was persisted

    def test_without_an_environment_secret_a_random_one_is_persisted(self):
        first = main_mod._share_secret()
        self.assertEqual(len(first), 64)                                      # 32 random bytes, hex
        main_mod._share_secret_cache.clear()                                  # a restart
        self.assertEqual(main_mod._share_secret(), first)
        with sqlite_conn() as conn:
            self.assertEqual(conn.execute("SELECT value FROM app_secrets WHERE name = 'share_secret'").fetchone()[0].encode(), first)
        link = self.share()
        main_mod._share_secret_cache.clear()
        self.read(self.token_of(link))                                        # links survive the restart

    def test_another_deployment_has_another_secret(self):
        first = main_mod._share_secret()
        link = self.share()
        with tempfile.TemporaryDirectory() as other:
            main_mod.DB_PATH = Path(other) / "other.db"
            main_mod._share_secret_cache.clear()
            main_mod.init_db()
            self.assertNotEqual(main_mod._share_secret(), first)
            with self.assertRaises(ShareTokenError):
                verify_token(main_mod._share_secret(), self.token_of(link), NOW)


def sqlite_conn():
    import sqlite3

    return sqlite3.connect(main_mod.DB_PATH)


class TestWhatTheTokenGrants(ApiCase):
    def setUp(self):
        super().setUp()
        self.token = self.token_of(self.share())

    def test_it_reads_one_brief_summary_and_nothing_else(self):
        self.call("POST", f"/api/threads/{self.live}/question", self.buyer, text="Can you do it in Kohbar style?")
        data = self.read(self.token)
        self.assertEqual(set(data), {"thread_id", "status", "mode", "label", "expires_at", "scope", "artisan", "brief", "messages"})
        self.assertEqual(set(data["brief"]), {"text", "lang", "brief", "buyer_message_en", "budget_summary"})
        self.assertEqual((data["thread_id"], data["status"], data["mode"], data["label"]), (self.live, "sent", "live", "LIVE"))
        self.assertEqual(data["brief"]["text"], BRIEF)
        self.assertEqual(data["brief"]["brief"]["quantity"]["value"], 20)
        self.assertEqual(data["brief"]["budget_summary"]["per_piece"], 1500.0)
        self.assertEqual(data["artisan"], {"name": "Anju"})
        self.assertEqual([m["text"] for m in data["messages"]], ["Can you do it in Kohbar style?"])
        self.assertEqual(set(data["messages"][0]), {"kind", "text", "at"})
        self.assertFalse(set(keys_anywhere(data)) & FORBIDDEN_KEYS, set(keys_anywhere(data)) & FORBIDDEN_KEYS)
        dump = json.dumps(data, ensure_ascii=False)
        for secret in ("buyer-dev-1", "artisan-dev-X", "Meera", "sample-01", "sample-03", "order", "token"):
            self.assertNotIn(secret, dump)

    def test_a_second_reader_never_sees_the_first_artisans_price(self):
        draft = self.draft(self.art)
        self.quote(self.token, draft)
        later = self.read(self.token, headers=self.art2)
        self.assertEqual(later["status"], "quoted")
        dump = json.dumps(later, ensure_ascii=False)
        for leaked in ("1300", "1,300", "26000", "26,000", "receipt", "fingerprint"):
            self.assertNotIn(leaked, dump)
        self.assertNotIn("quote", set(keys_anywhere(later)))

    def test_it_opens_no_other_door(self):
        draft = self.draft(self.buyer, QUOTE_TEXT)                              # a confirmed draft on the BUYER's device
        pending = self.draft(self.buyer, confirm=False)                         # and one the buyer has not confirmed
        door = {**self.art, "X-Share-Token": self.token}
        for method, path, body in (
            ("GET", f"/api/threads/{self.live}", None),
            ("GET", f"/api/briefs/{self.bid}", None),
            ("GET", f"/api/briefs/{self.bid}/threads", None),
            ("GET", f"/api/match?brief_id={self.bid}", None),
            ("POST", f"/api/threads/{self.live}/accept", None),
            ("POST", f"/api/threads/{self.live}/decline", None),
            ("POST", f"/api/threads/{self.live}/question", {"text": "hello?"}),
            ("POST", f"/api/threads/{self.live}/share", None),
            ("POST", f"/api/threads/{self.live}/quote", {"draft_id": draft}),
            ("POST", f"/api/briefs/{self.bid}/send", {"artisan_ids": ["sample-02"]}),
            ("POST", "/api/orders", {"draft_id": draft}),
        ):
            r = self.client.request(method, path, headers=door, json=body)
            self.assertIn(r.status_code, (404, 409), (method, path, r.status_code, r.text))
            self.assertNotIn(r.status_code, (200, 201), (method, path))
        self.assertEqual(self.call("GET", "/api/history", door), {"items": []})   # the artisan's own history: nothing of the buyer's
        # /api/confirm answers 200 for a draft that is not yours but does NOTHING to it: the buyer's draft stays unconfirmed
        self.client.post("/api/confirm", headers=door, json={"draft_id": pending})
        with sqlite_conn() as conn:
            self.assertEqual(conn.execute("SELECT confirmed FROM drafts WHERE id = ?", (pending,)).fetchone()[0], 0)
        # and the buyer's own data is untouched by all of that
        self.assertEqual(self.call("GET", f"/api/threads/{self.live}", self.buyer)["status"], "sent")
        self.assertEqual(self.call("POST", "/api/sourcing/reset", door)["threads"], 0)    # reset only ever clears the CALLER's own
        self.assertEqual(self.call("GET", f"/api/threads/{self.live}", self.buyer)["status"], "sent")

    def test_the_token_is_for_one_thread(self):
        other_brief = self.call("POST", "/api/brief", self.buyer, text=BRIEF)["brief_id"]
        other = self.call("POST", f"/api/briefs/{other_brief}/send", self.buyer, artisan_ids=["sample-03"], live_artisan_id="sample-03")["threads"][0]["id"]
        draft = self.draft(self.art)
        self.read(self.token, thread_id=other, expect=403)
        self.quote(self.token, draft, thread_id=other, expect=403)
        self.read(self.token, thread_id=self.sim, expect=403)
        self.read(self.token)                                                     # and it still works for its own thread

    def test_a_tampered_missing_or_garbage_token_is_refused_without_detail(self):
        flipped = self.token[:-3] + ("AAA" if not self.token.endswith("AAA") else "BBB")
        for bad in (flipped, "garbage", "", "a.b", self.token + "x", self.token[::-1], "Bearer " + self.token):
            r = self.client.get(f"/api/shared/threads/{self.live}", headers={**self.art, "X-Share-Token": bad})
            self.assertEqual(r.status_code, 403, bad)
            self.assertEqual(r.json()["detail"], "This share link is not valid")
        self.assertEqual(self.client.get(f"/api/shared/threads/{self.live}", headers=self.art).status_code, 403)   # no token at all
        self.assertEqual(self.client.get(f"/api/shared/threads/{self.live}?share={self.token}", headers=self.art).status_code, 403)  # a query-string token is not accepted

    def test_an_expired_token_is_410_on_both_endpoints_and_valid_until_the_last_second(self):
        draft = self.draft(self.art)
        exp = verify_token(main_mod._share_secret(), self.token, 0, self.live)[1]
        with mock.patch.object(main_mod, "_now_epoch", return_value=exp - 1):
            self.assertEqual(self.read(self.token)["thread_id"], self.live)
        with mock.patch.object(main_mod, "_now_epoch", return_value=exp):
            self.assertEqual(self.read(self.token, expect=410)["detail"], "This share link has expired. Ask the buyer for a new one.")
            self.quote(self.token, draft, expect=410)
        with mock.patch.object(main_mod, "_now_epoch", return_value=exp + 3600):
            self.read(self.token, expect=410)

    def test_a_link_to_a_thread_that_was_cleared_is_gone(self):
        self.call("POST", "/api/sourcing/reset", self.buyer)
        self.read(self.token, expect=404)


class TestSubmittingAQuote(ApiCase):
    def setUp(self):
        super().setUp()
        self.token = self.token_of(self.share())

    def test_the_artisan_quotes_from_their_own_device_and_the_buyer_sees_it_by_polling(self):
        self.call("PUT", "/api/profile", self.art, shop_name="Artisan Looms", declared_ids={"pm_vishwakarma": True})
        self.call("PUT", "/api/profile", self.buyer, shop_name="Buyer Co", declared_ids={"udyam": True})
        draft = self.draft(self.art)
        r = self.quote(self.token, draft)
        self.assertEqual(set(r), {"thread_id", "status", "revision", "receipt_ref", "verified"})
        self.assertEqual((r["status"], r["revision"], r["verified"]), ("quoted", 1, True))
        polled = {t["id"]: t for t in self.call("GET", f"/api/briefs/{self.bid}/threads", self.buyer)["threads"]}[self.live]
        self.assertEqual((polled["status"], polled["label"]), ("quoted", "LIVE"))
        self.assertEqual(polled["quote"]["via"], "share_link")
        self.assertIn("share link", polled["quote"]["engine"])
        self.assertEqual((polled["normalised"]["per_piece"], polled["normalised"]["total"]), (1300.0, 26000.0))
        self.assertIs(polled["quote"]["verification"]["verified"], True)
        self.assertEqual(polled["artisan"]["declared_ids"], ["PM Vishwakarma (self-declared)"])      # the artisan's ticks, not the buyer's Udyam
        self.assertNotIn("artisan-dev-X", json.dumps(polled))                                          # the artisan's device id never reaches the buyer
        # the buyer's device holds a confirmed copy, the artisan's own draft stays on the artisan's device
        with sqlite_conn() as conn:
            rows = dict(conn.execute("SELECT id, device_id FROM drafts").fetchall())
        self.assertEqual(rows[draft], "artisan-dev-X")
        self.assertEqual(rows[polled["quote"]["draft_id"]], "buyer-dev-1")
        self.assertNotEqual(polled["quote"]["draft_id"], draft)

    def test_accepting_creates_an_order_that_reads_as_a_real_voice_confirmation(self):
        self.call("PUT", "/api/profile", self.buyer, shop_name="Buyer Co", declared_ids={"udyam": True})
        self.quote(self.token, self.draft(self.art))
        accepted = self.call("POST", f"/api/threads/{self.live}/accept", self.buyer)
        order = accepted["order"]
        page = self.client.get(order["order_url"]).text
        self.assertIn("Terms confirmed by the artisan by voice", page)
        self.assertNotIn("SIMULATED", page)
        self.assertNotIn("Artisan IDs", page)                  # the BUYER's ticks must never be shown as the artisan's
        self.assertNotIn("artisan-dev-X", page)
        self.assertTrue(self.call("GET", f"/api/orders/{order['order_id']}/verify")["verified"])
        self.quote(self.token, self.draft(self.art), expect=409)                    # a decided thread takes no more quotes
        self.assertEqual(self.read(self.token)["status"], "accepted")

    def test_a_second_quote_is_a_new_revision(self):
        self.quote(self.token, self.draft(self.art))
        again = self.quote(self.token, self.draft(self.art, "madhubani painting 20 pieces 1250 rupees each 9 days"))
        self.assertEqual(again["revision"], 2)

    def test_the_draft_must_belong_to_the_caller(self):
        theirs = self.draft(self.buyer)                                              # a confirmed draft on another device
        self.quote(self.token, theirs, headers=self.art, expect=404)
        mine = self.draft(self.art)
        self.quote(self.token, mine, headers=self.art2, expect=404)                  # artisan Y cannot send artisan X's draft
        self.quote(self.token, 99999, expect=404)
        self.call("POST", f"/api/shared/threads/{self.live}/quote", {"X-Share-Token": self.token}, expect=400, draft_id=mine)   # no device id

    def test_the_draft_must_pass_the_same_confirm_gate_as_a_same_browser_quote(self):
        self.assertIn("not confirmed", self.quote(self.token, self.draft(self.art, confirm=False), expect=409)["detail"])
        self.assertIn("per piece or total", self.quote(self.token, self.draft(self.art, "madhubani painting 20 pieces 1300 rupees 10 days"), expect=409)["detail"])
        self.assertIn("no price", self.quote(self.token, self.draft(self.art, "madhubani painting 20 pieces 10 days"), expect=409)["detail"])
        self.call("POST", "/api/floors", self.art, product="madhubani painting", amount=2000, currency="INR")
        below = self.call("POST", "/api/draft", self.art, transcript=QUOTE_TEXT, lang="hi")
        self.call("POST", "/api/confirm", self.art, expect=409, draft_id=below["draft_id"])           # the artisan's own floor guard
        self.quote(self.token, below["draft_id"], expect=409)

    def test_the_draft_must_be_about_this_request(self):
        r = self.quote(self.token, self.draft(self.art, "silk saree 20 pieces 1300 rupees each 10 days"), expect=409)
        self.assertIn("not about this request's product", r["detail"])
        # a draft made BEFORE the link existed is not a reply to it
        old = self.draft(self.art)
        with mock.patch.object(main_mod, "_now_epoch", return_value=int(__import__("time").time()) + 3600):
            late_token = self.token_of(self.share())
            self.assertIn("before the share link", self.quote(late_token, old, expect=409)["detail"])

    def test_only_the_live_artisans_thread_takes_a_quote_through_a_link(self):
        forged, _ = make_token(main_mod._share_secret(), self.sim, int(__import__("time").time()))      # a link nobody can legitimately make
        self.quote(forged, self.draft(self.art), thread_id=self.sim, expect=409)

    def test_a_declined_thread_takes_no_quote(self):
        self.call("POST", f"/api/threads/{self.live}/decline", self.buyer)
        self.quote(self.token, self.draft(self.art), expect=409)


class TestRateLimits(ApiCase):
    def test_creating_and_using_links_is_rate_limited_per_client(self):
        with mock.patch.dict(main_mod.RATE_LIMITS, {"share": (3, 60)}):
            main_mod._rate_buckets.clear()
            for _ in range(3):
                self.share()
            r = self.client.post(f"/api/threads/{self.live}/share", headers=self.buyer)
            self.assertEqual(r.status_code, 429)
            self.assertIn("Retry-After", r.headers)
            self.assertEqual(self.call("GET", "/api/profile", self.buyer)["shop_name"], "")        # other buckets are untouched

    def test_guessing_tokens_burns_the_same_budget(self):
        with mock.patch.dict(main_mod.RATE_LIMITS, {"share": (3, 60)}):
            main_mod._rate_buckets.clear()
            for _ in range(3):
                self.assertEqual(self.client.get(f"/api/shared/threads/{self.live}", headers={**self.art, "X-Share-Token": "guess"}).status_code, 403)
            self.assertEqual(self.client.get(f"/api/shared/threads/{self.live}", headers={**self.art, "X-Share-Token": "guess"}).status_code, 429)
            self.assertEqual(self.client.post(f"/api/shared/threads/{self.live}/quote", headers={**self.art, "X-Share-Token": "x"}, json={"draft_id": 1}).status_code, 429)

    def test_the_default_limit_is_modest(self):
        self.assertEqual(main_mod.RATE_LIMITS["share"], (30, 60))


class TestNoLeakageBetweenDevices(ApiCase):
    def test_each_device_sees_only_its_own_side(self):
        token = self.token_of(self.share())
        draft = self.draft(self.art)
        self.quote(token, draft)
        art_history = json.dumps(self.call("GET", "/api/history", self.art))
        buyer_history = json.dumps(self.call("GET", "/api/history", self.buyer))
        self.assertIn(draft, [h["id"] for h in self.call("GET", "/api/history", self.art)["items"]])
        self.assertNotIn(draft, [h["id"] for h in self.call("GET", "/api/history", self.buyer)["items"]])    # the original stays with its author
        self.assertNotIn("artisan-dev-X", buyer_history)
        self.assertNotIn("buyer-dev-1", art_history)
        self.call("GET", f"/api/briefs/{self.bid}", self.art, expect=404)
        self.assertNotIn("artisan-dev-X", json.dumps(self.call("GET", f"/api/briefs/{self.bid}/threads", self.buyer)))
        self.assertNotIn("buyer-dev-1", json.dumps(self.read(token)))

    def test_a_link_for_one_buyers_thread_does_nothing_for_another_buyers(self):
        other_buyer = {"X-Device-Id": "buyer-dev-2"}
        bid2 = self.call("POST", "/api/brief", other_buyer, text=BRIEF)["brief_id"]
        t2 = self.call("POST", f"/api/briefs/{bid2}/send", other_buyer, artisan_ids=["sample-03"], live_artisan_id="sample-03")["threads"][0]["id"]
        token = self.token_of(self.share())
        self.read(token, thread_id=t2, expect=403)
        self.call("POST", f"/api/threads/{self.live}/share", other_buyer, expect=404)


class TestSameBrowserPathIsUnchanged(ApiCase):
    def test_the_owner_still_quotes_with_their_own_draft_and_no_token(self):
        draft = self.draft(self.buyer)
        r = self.call("POST", f"/api/threads/{self.live}/quote", self.buyer, draft_id=draft)
        self.assertEqual((r["status"], r["quote"]["draft_id"]), ("quoted", draft))      # no copy: the draft is already theirs
        self.assertNotIn("via", r["quote"])
        self.assertNotIn("artisan_declared_labels", r["quote"])
        self.assertEqual(r["artisan"]["ids_source"], "the live artisan's own My IDs")
        again = self.call("POST", f"/api/threads/{self.live}/quote", {**self.buyer, "X-Share-Token": "ignored"}, draft_id=self.draft(self.buyer))
        self.assertEqual(again["quote"]["revision"], 2)                                  # a stray token header changes nothing

    def test_the_artisan_desk_only_uses_the_shared_endpoints_when_it_was_given_a_token(self):
        js = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
        section = js[js.index("// --- thread mode (K3) ---"): js.index("// --- end thread mode ---")]
        self.assertIn("SHARE_TOKEN ? `/api/shared/threads/${THREAD_ID}` : `/api/threads/${THREAD_ID}`", section)
        self.assertIn("state.thread.shared ? `/api/shared/threads/", section)
        self.assertIn("if (SHARE_TOKEN) headers[\"X-Share-Token\"] = SHARE_TOKEN;", section)


class TestFrontEnd(unittest.TestCase):
    def setUp(self):
        self.app_js = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
        self.section = self.app_js[self.app_js.index("// --- thread mode (K3) ---"): self.app_js.index("// --- end thread mode ---")]
        self.sourcing_js = (ROOT / "static" / "sourcing.js").read_text(encoding="utf-8")

    def test_the_token_leaves_the_address_bar_and_only_travels_in_a_header(self):
        self.assertIn("window.history.replaceState", self.section)
        self.assertIn("&shared=1", self.section)
        self.assertNotRegex(self.section, r"fetch\([^)]*share=")                 # never in a request URL
        self.assertNotIn('"*"', self.section)
        self.assertIn("sessionStorage", self.section)
        self.assertNotIn("localStorage.setItem(key", self.section)               # not kept beyond the tab
        for forbidden in ("innerHTML", "insertAdjacentHTML", "document.write", "eval("):
            self.assertNotIn(forbidden, self.section)

    def test_the_pages_send_no_referrer_and_cache_the_qr_script(self):
        for page in ("index.html", "sourcing.html"):
            self.assertIn('<meta name="referrer" content="no-referrer" />', (ROOT / "static" / page).read_text(encoding="utf-8"), page)
        self.assertIn("qr.js", (ROOT / "static" / "sw.js").read_text(encoding="utf-8"))
        self.assertIn("/static/qr.js", (ROOT / "static" / "sourcing.html").read_text(encoding="utf-8"))

    def test_the_qr_is_built_from_dom_nodes_and_the_link_is_also_shown_as_text(self):
        self.assertIn("QR.svgElement(document, QR.encode(data.url)", self.sourcing_js)
        self.assertIn('$("shareUrl").value = data.url', self.sourcing_js)
        qr = (ROOT / "static" / "qr.js").read_text(encoding="utf-8")
        for banned in ("innerHTML", "insertAdjacentHTML", "document.write", "eval(", "new Function", "XMLHttpRequest", "fetch("):
            self.assertNotIn(banned, qr)
        self.assertNotRegex(qr, r"https?://(?!www\.w3\.org/2000/svg)")           # a QR encoder has no business calling out

    @unittest.skipUnless(shutil.which("node"), "node not installed")
    def test_the_qr_encoder_test_is_part_of_the_build_and_passes(self):
        makefile = (ROOT / "Makefile").read_text(encoding="utf-8")
        self.assertIn("node tests/test_qr.js", makefile)
        out = subprocess.run(["node", str(ROOT / "tests" / "test_qr.js")], capture_output=True, text=True, timeout=60)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertIn("all QR encoder assertions passed", out.stdout)

    @unittest.skipUnless(shutil.which("node"), "node not installed")
    def test_the_i18n_tables_have_the_share_strings_in_every_language(self):
        js = self.sourcing_js
        start = js.index("const I18N = {")
        code = js[start: js.index("\n};\n", start) + 4] + "\nconsole.log(JSON.stringify(I18N));"
        out = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=30)
        self.assertEqual(out.returncode, 0, out.stderr)
        table = json.loads(out.stdout)
        for lang in ("en", "hi", "mr", "hr", "gu"):
            for key in ("shareBtn", "shareTitle", "shareHint", "shareExpires", "shareCopy", "shareCopied", "shareError", "shareClose"):
                self.assertTrue(table[lang].get(key, "").strip(), (lang, key))
        for lang in ("hi", "mr", "hr", "gu"):
            self.assertRegex(table[lang]["shareHint"], r"[\u0900-\u097F\u0A80-\u0AFF]")


if __name__ == "__main__":
    unittest.main()
