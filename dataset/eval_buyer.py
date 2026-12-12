#!/usr/bin/env python3
"""Buyer-message cases: the dataset you grow yourself, and the checker that keeps the reader honest.

WHAT IT IS. When a buyer writes something terse ("150 for 3", "150 ruppes per piece", "reduce by 50"), the buyer reader
must say what the numbers MEAN, or say plainly that it cannot tell. This tool keeps a list of such messages together with
what a person says is the right reading, and checks the reader against all of them.

  python3 dataset/eval_buyer.py check                 # run every case in dataset/buyer_cases.jsonl (must all pass)
  python3 dataset/eval_buyer.py show "150 for 3"      # what do we read? (and what we would ask the buyer)
  python3 dataset/eval_buyer.py add                   # add one message: shows our reading, you say if it is right
  python3 dataset/eval_buyer.py import-chat chat.txt  # paste a whole conversation; every BUYER line is reviewed
  python3 dataset/eval_buyer.py review                # label the messages you saved without reviewing them
  python3 dataset/eval_buyer.py promote               # move pending cases that now pass into the main set

THE TWO FILES.
  dataset/buyer_cases.jsonl          the regression set. `make test` fails if the reader gets any of these wrong.
  dataset/buyer_cases_pending.jsonl  messages the reader gets wrong today (a to-fix queue) or that nobody has labelled
                                     yet. Informational: it never fails the build. When a fix makes a pending case
                                     pass, `promote` moves it to the main set.

A ROW (one JSON object per line):
  {"id": "u-0001", "message": "150 for 3", "lang": "hi", "tags": ["bare-numbers"], "author": "you",
   "expect": {"quantity": null, "price": null, "basis": "unknown", "unclear": "role"}, "note": "why, if useful"}

  `lang` is the ARTISAN's language (the one the summary is written in; any of hi mr hr gu ta te bn kn ml). `expect`
  lists only what you care about; every key you list is checked, the rest are ignored:
    quantity   "3 pieces" | null         price     "₹150" | "$150" | null
    basis      "unit" | "total" | "unknown"     (is the price per piece, for the whole order, or not said)
    unclear    "none" | "role" | "basis"        ("role": cannot tell price from quantity; "basis": per piece or total?)
    discount   "amount:50" | "percent:10" | null       ceiling   "150" | null (a most-the-buyer-will-pay figure)
    intent     "inquiry" | "haggling" | "accept" | "question" | "sample_request" | "unreadable"

HONESTY NOTE. These cases were written by the team that tuned the reader, so passing them shows the reader handles
these phrasings, NOT how it does on real buyers. It is a regression set (a dev set), never a held-out score: no number
from it may be quoted as accuracy. The held-out set is dataset/heldout.jsonl (see dataset/README.md).
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
[os.environ.pop(_k, None) for _k in ("OPENAI_API_KEY", "LLM_API_KEY", "ASR_API_KEY")]  # always score the deterministic zero-key reader
from app.engine import _local_translate_buyer_message  # noqa: E402
from app.languages import SUPPORTED_LANGS  # noqa: E402

CASES = ROOT / "dataset" / "buyer_cases.jsonl"
PENDING = ROOT / "dataset" / "buyer_cases_pending.jsonl"

EXPECT_KEYS = ("quantity", "price", "basis", "unclear", "discount", "ceiling", "intent")
BASIS_VALUES = ("unit", "total", "unknown")
UNCLEAR_VALUES = ("none", "role", "basis")
INTENT_VALUES = ("inquiry", "haggling", "accept", "question", "sample_request", "unreadable")
Row = Dict[str, Any]


# ---------------------------------------------------------------------------
# Our reading of a message, in the comparable form used by `expect`
# ---------------------------------------------------------------------------
def read(message: str, lang: str = "hi") -> Dict[str, Any]:
    result = _local_translate_buyer_message(message, lang)
    entities, numbers = result["buyer_entities"], result["buyer_numbers"]
    discount = numbers["discount"]
    ceiling = numbers["ceiling"]
    return {
        "quantity": entities.get("quantity"),
        "price": entities.get("price"),
        "basis": numbers["scope"] or "unknown",
        "unclear": (numbers["unclear"] or {}).get("reason", "none"),
        "discount": f"{discount['kind']}:{discount['value']}" if discount else None,
        "ceiling": ceiling["value"] if ceiling else None,
        "intent": result["buyer_intent_primary"],
        "_question": result.get("clarify_question_en"),
        "_summary": result["translated_text"],
    }


def describe(reading: Dict[str, Any]) -> List[str]:
    lines = [
        f"quantity : {reading['quantity'] or 'none'}",
        f"price    : {reading['price'] or 'none'}   ({ {'unit': 'per piece', 'total': 'for the whole order', 'unknown': 'per piece or total not said'}[reading['basis']] })",
    ]
    if reading["discount"]:
        lines.append(f"discount : {reading['discount']}")
    if reading["ceiling"]:
        lines.append(f"at most  : {reading['ceiling']}")
    lines.append(f"intent   : {reading['intent']}")
    if reading["unclear"] != "none":
        lines.append(f"UNCLEAR ({reading['unclear']}): we would NOT guess. We tell the artisan, and offer this question for the buyer:")
        lines.append(f"           {reading['_question']}")
    return lines


# ---------------------------------------------------------------------------
# Files
# ---------------------------------------------------------------------------
def load(path: Path) -> Tuple[List[Row], List[str]]:
    rows: List[Row] = []
    problems: List[str] = []
    if not path.exists():
        return rows, problems
    seen = set()
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        where = f"{path.name}:{number}"
        try:
            row = json.loads(line)
        except json.JSONDecodeError as exc:
            problems.append(f"{where}: not valid JSON ({exc.msg})")
            continue
        problems.extend(validate(row, where, pending=(path == PENDING)))
        rid = row.get("id")
        if rid in seen:
            problems.append(f"{where}: duplicate id {rid!r}")
        seen.add(rid)
        rows.append(row)
    return rows, problems


def validate(row: Any, where: str, pending: bool = False) -> List[str]:
    if not isinstance(row, dict):
        return [f"{where}: a row must be a JSON object"]
    out: List[str] = []
    if not isinstance(row.get("id"), str) or not row["id"]:
        out.append(f"{where}: needs a non-empty string `id`")
    if not isinstance(row.get("message"), str) or not row["message"].strip():
        out.append(f"{where}: needs a non-empty `message`")
    if row.get("lang", "hi") not in SUPPORTED_LANGS:
        out.append(f"{where}: `lang` must be one of {', '.join(SUPPORTED_LANGS)}")
    if row.get("tags") is not None and not (isinstance(row["tags"], list) and all(isinstance(t, str) for t in row["tags"])):
        out.append(f"{where}: `tags` must be a list of strings")
    expect = row.get("expect")
    if expect is None and pending and row.get("status") == "unreviewed":
        return out
    if not isinstance(expect, dict) or not expect:
        out.append(f"{where}: needs an `expect` object with at least one key ({', '.join(EXPECT_KEYS)})")
        return out
    for key, value in expect.items():
        if key not in EXPECT_KEYS:
            out.append(f"{where}: unknown expect key {key!r} (allowed: {', '.join(EXPECT_KEYS)})")
        elif key == "basis" and value not in BASIS_VALUES:
            out.append(f"{where}: basis must be one of {BASIS_VALUES}")
        elif key == "unclear" and value not in UNCLEAR_VALUES:
            out.append(f"{where}: unclear must be one of {UNCLEAR_VALUES}")
        elif key == "intent" and value not in INTENT_VALUES:
            out.append(f"{where}: intent must be one of {INTENT_VALUES}")
        elif key == "discount" and value is not None and not re.fullmatch(r"(?:amount|percent):\d+(?:\.\d+)?", str(value)):
            out.append(f"{where}: discount must look like amount:50 or percent:10")
        elif key in ("quantity", "price", "ceiling") and value is not None and not isinstance(value, str):
            out.append(f"{where}: {key} must be a string or null")
    return out


def write(path: Path, rows: List[Row]) -> None:
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")


def append(path: Path, row: Row) -> None:
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def next_id(prefix: str = "u") -> str:
    ids = {r.get("id") for p in (CASES, PENDING) for r in load(p)[0]}
    n = 1
    while f"{prefix}-{n:04d}" in ids:
        n += 1
    return f"{prefix}-{n:04d}"


# ---------------------------------------------------------------------------
# Checking
# ---------------------------------------------------------------------------
def mismatches(row: Row) -> List[Tuple[str, Any, Any]]:
    got = read(row["message"], row.get("lang", "hi"))
    return [(k, v, got[k]) for k, v in (row.get("expect") or {}).items() if got.get(k) != v]


def run(rows: List[Row], show_pass: bool = False) -> Tuple[int, int, Dict[str, List[int]]]:
    passed = 0
    by_tag: Dict[str, List[int]] = collections.defaultdict(lambda: [0, 0])
    for row in rows:
        if not row.get("expect"):
            continue
        bad = mismatches(row)
        ok = not bad
        passed += ok
        for tag in row.get("tags") or ["untagged"]:
            by_tag[tag][0] += ok
            by_tag[tag][1] += 1
        if not ok:
            print(f"FAIL {row['id']}  {row['message']!r}")
            for key, want, got in bad:
                print(f"       {key}: expected {want!r}, got {got!r}")
        elif show_pass:
            print(f"ok   {row['id']}  {row['message']!r}")
    return passed, sum(1 for r in rows if r.get("expect")), by_tag


def cmd_check(args: argparse.Namespace) -> int:
    rows, problems = load(CASES)
    pending, pending_problems = load(PENDING)
    for problem in problems + pending_problems:
        print(f"INVALID  {problem}")
    if problems or pending_problems:
        return 2
    print(f"BUYER CASES ({CASES.name}): {len(rows)} rows. A dev regression set written by the team that tuned the reader: "
          "NOT an accuracy number.")
    passed, total, by_tag = run(rows, show_pass=args.verbose)
    if by_tag and args.verbose:
        print("\nby tag:")
        for tag, (ok, n) in sorted(by_tag.items()):
            print(f"  {tag:24} {ok}/{n}")
    print(f"\n{passed}/{total} pass" + ("" if passed == total else f"  ->  {total - passed} FAILING"))

    unreviewed = [r for r in pending if not r.get("expect")]
    labelled = [r for r in pending if r.get("expect")]
    now_pass = [r for r in labelled if not mismatches(r)]
    if pending:
        print(f"pending ({PENDING.name}): {len(labelled)} labelled, {len(unreviewed)} unreviewed; "
              f"{len(now_pass)} of the labelled now pass" + ("  ->  run `promote`" if now_pass else ""))
        for r in labelled:
            if mismatches(r):
                print(f"   to fix {r['id']}: {r['message']!r}")
    if not rows:
        print("no rows: nothing to check")
        return 1 if args.require_rows else 0
    return 0 if passed == total else 1


def cmd_show(args: argparse.Namespace) -> int:
    for message in args.message:
        reading = read(message, args.lang)
        print(f"\nBuyer wrote: {message!r}")
        for line in describe(reading):
            print("  " + line)
        print(f"  the artisan hears ({args.lang}): {reading['_summary']}")
    return 0


# ---------------------------------------------------------------------------
# Adding cases
# ---------------------------------------------------------------------------
def _ask(question: str, ask: Callable[[str], str]) -> str:
    return ask(question).strip()


def _expect_from_reading(reading: Dict[str, Any]) -> Dict[str, Any]:
    return {k: reading[k] for k in EXPECT_KEYS}


def _expect_from_answers(reading: Dict[str, Any], ask: Callable[[str], str]) -> Dict[str, Any]:
    """The reader got it wrong (or the user wants to say it differently): ask what is right. Blank = nothing expected."""
    expect: Dict[str, Any] = {}
    quantity = _ask("  right quantity, e.g. '3 pieces' (blank = none): ", ask)
    expect["quantity"] = quantity or None
    price = _ask("  right price, e.g. ₹150 or $20 (blank = none): ", ask)
    expect["price"] = price or None
    while True:
        basis = _ask("  price is per piece / for the whole order / not said? [unit/total/unknown] (default unknown): ", ask) or "unknown"
        if basis in BASIS_VALUES:
            expect["basis"] = basis
            break
    while True:
        unclear = _ask("  should the app say it is UNCLEAR and ask the buyer? [none/role/basis] (default none): ", ask) or "none"
        if unclear in UNCLEAR_VALUES:
            expect["unclear"] = unclear
            break
    discount = _ask("  a discount asked for? e.g. amount:50 or percent:10 (blank = none): ", ask)
    expect["discount"] = discount or None
    ceiling = _ask("  a most-they-will-pay figure? e.g. 150 (blank = none): ", ask)
    expect["ceiling"] = ceiling or None
    intent = _ask(f"  main intent? [{'/'.join(INTENT_VALUES)}] (blank = do not check): ", ask)
    if intent in INTENT_VALUES:
        expect["intent"] = intent
    return expect


def add_case(
    message: str, lang: str = "hi", tags: Optional[List[str]] = None, author: str = "user", note: str = "",
    expect: Optional[Dict[str, Any]] = None, accept_reading: bool = False,
    ask: Callable[[str], str] = input, out: Callable[[str], None] = print,
) -> Tuple[Row, str]:
    """Save one message. Returns (row, "main" | "pending"). `expect` None + accept_reading False = ask the person."""
    reading = read(message, lang)
    if expect is None:
        if accept_reading:
            expect = _expect_from_reading(reading)
        else:
            out(f"\nBuyer wrote: {message!r}")
            for line in describe(reading):
                out("  " + line)
            answer = _ask("Is this reading right? [y = yes, n = no, s = skip]: ", ask).lower()
            if answer.startswith("s"):
                raise KeyboardInterrupt
            expect = _expect_from_reading(reading) if answer.startswith("y") else _expect_from_answers(reading, ask)
    row: Row = {"id": next_id(), "message": message, "lang": lang, "tags": tags or ["user-added"], "author": author,
                "expect": expect}
    if note:
        row["note"] = note
    problems = validate(row, "new case")
    if problems:
        raise ValueError("; ".join(problems))
    where = "main" if not mismatches(row) else "pending"
    append(CASES if where == "main" else PENDING, row)
    return row, where


def cmd_add(args: argparse.Namespace) -> int:
    message = args.message or _ask("Buyer message: ", input)
    if not message:
        print("nothing to add")
        return 1
    expect = None
    if args.expect:
        expect = {}
        for item in args.expect:
            key, _, value = item.partition("=")
            expect[key.strip()] = None if value.strip().lower() in ("", "none", "null") and key.strip() in ("quantity", "price", "discount", "ceiling") else value.strip()
    try:
        row, where = add_case(message, args.lang, args.tag.split(",") if args.tag else None, args.author, args.note or "",
                              expect=expect, accept_reading=args.yes)
    except KeyboardInterrupt:
        print("skipped")
        return 0
    print(f"saved {row['id']} to {'the regression set' if where == 'main' else 'the PENDING queue (the reader does not match it yet)'}")
    return 0


_HEADER = re.compile(r"^\W*(?P<who>b?uyer|customer|client|artisan|seller|you|me|maker)\b\s*(?:\((?P<lang>[^)]*)\))?\s*:?\s*(?P<rest>.*)$", re.I)


def parse_chat(text: str) -> List[Tuple[str, str]]:
    """A pasted conversation -> [(who, message)]. A header line ("Buyer (English)") is followed by the message line(s);
    "Buyer: message" on one line works too. A line like "you can do 150?" is a message, not a header."""
    turns: List[Tuple[str, List[str]]] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        header = _HEADER.match(stripped)
        rest = header.group("rest").strip() if header else ""
        has_colon = bool(header) and bool(re.match(r"^\W*\w+\s*(?:\([^)]*\))?\s*:", stripped))
        if header and (not rest or has_colon):
            who = "buyer" if header.group("who").lower() in ("buyer", "uyer", "customer", "client") else "artisan"
            turns.append((who, [rest] if rest else []))
        elif turns:
            turns[-1][1].append(stripped)
    return [(who, " ".join(parts).strip()) for who, parts in turns if " ".join(parts).strip()]


def cmd_import_chat(args: argparse.Namespace) -> int:
    text = sys.stdin.read() if args.file == "-" else Path(args.file).read_text(encoding="utf-8")
    buyer_lines = [m for who, m in parse_chat(text) if who == "buyer"]
    if not buyer_lines:
        print("no buyer lines found. Expected e.g.:\n  Buyer (English)\n  150 for 3\n  Buyer (English)\n  150 rupees per piece")
        return 1
    print(f"{len(buyer_lines)} buyer message(s) found.")
    for message in buyer_lines:
        if args.no_review:
            append(PENDING, {"id": next_id(), "message": message, "lang": args.lang, "tags": ["user-added"], "author": args.author,
                             "status": "unreviewed"})
            print(f"  saved (unreviewed): {message!r}")
            continue
        try:
            row, where = add_case(message, args.lang, None, args.author)
            print(f"  -> {row['id']} saved to {'the regression set' if where == 'main' else 'PENDING (to fix)'}")
        except KeyboardInterrupt:
            print("  skipped")
    return 0


def cmd_review(args: argparse.Namespace) -> int:
    pending, problems = load(PENDING)
    if problems:
        print("\n".join(problems))
        return 2
    keep: List[Row] = []
    for row in pending:
        if row.get("expect"):
            keep.append(row)
            continue
        try:
            reading = read(row["message"], row.get("lang", "hi"))
            print(f"\nBuyer wrote: {row['message']!r}")
            for line in describe(reading):
                print("  " + line)
            answer = _ask("Is this reading right? [y/n/s=skip]: ", input).lower()
            if answer.startswith("s"):
                keep.append(row)
                continue
            row = {k: v for k, v in row.items() if k != "status"}
            row["expect"] = _expect_from_reading(reading) if answer.startswith("y") else _expect_from_answers(reading, input)
        except (KeyboardInterrupt, EOFError):
            keep.append(row)
            break
        if not mismatches(row):
            append(CASES, row)
            print("  -> saved to the regression set")
        else:
            keep.append(row)
            print("  -> kept in PENDING (the reader does not match it yet)")
    write(PENDING, keep)
    return 0


def cmd_promote(args: argparse.Namespace) -> int:
    pending, problems = load(PENDING)
    if problems:
        print("\n".join(problems))
        return 2
    keep, moved = [], []
    for row in pending:
        if row.get("expect") and not mismatches(row):
            append(CASES, row)
            moved.append(row)
        else:
            keep.append(row)
    write(PENDING, keep)
    print(f"promoted {len(moved)} case(s) to the regression set; {len(keep)} still pending")
    for row in moved:
        print(f"   {row['id']}: {row['message']!r}")
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0], formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command")
    p = sub.add_parser("check", help="run the regression set (exit 1 on any failure)")
    p.add_argument("-v", "--verbose", action="store_true")
    p.add_argument("--require-rows", action="store_true")
    p = sub.add_parser("show", help="print how we read one or more messages")
    p.add_argument("message", nargs="+")
    p.add_argument("--lang", default="hi", choices=SUPPORTED_LANGS)
    p = sub.add_parser("add", help="add one case")
    p.add_argument("message", nargs="?")
    p.add_argument("--lang", default="hi", choices=SUPPORTED_LANGS)
    p.add_argument("--tag", help="comma separated tags")
    p.add_argument("--author", default="user")
    p.add_argument("--note")
    p.add_argument("--yes", action="store_true", help="our reading is right: save it as the expectation")
    p.add_argument("--expect", nargs="*", metavar="KEY=VALUE", help="e.g. quantity='3 pieces' price=₹150 basis=unit unclear=none")
    p = sub.add_parser("import-chat", help="review every BUYER message in a pasted conversation (file, or - for stdin)")
    p.add_argument("file")
    p.add_argument("--lang", default="hi", choices=SUPPORTED_LANGS)
    p.add_argument("--author", default="user")
    p.add_argument("--no-review", action="store_true", help="just save the messages as unreviewed; label them later with `review`")
    sub.add_parser("review", help="label the unreviewed pending messages")
    sub.add_parser("promote", help="move pending cases that now pass into the regression set")
    args = parser.parse_args(argv)
    handler = {"check": cmd_check, "show": cmd_show, "add": cmd_add, "import-chat": cmd_import_chat,
               "review": cmd_review, "promote": cmd_promote}.get(args.command or "check")
    if args.command is None:
        args = parser.parse_args(["check"])
    return handler(args)


if __name__ == "__main__":
    raise SystemExit(main())
