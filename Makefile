PYTHON ?= python3
GATE_FLAGS = --max-wrong-total 0.02 --max-silent-guess 0.02

.PHONY: demo test test-py test-node eval eval-heldout eval-buyer eval-llm eval-cases health read add-case import-chat

demo:
	DEMO_MODE=true docker compose up --build

# Everything CI runs: Python unit tests, Node suites and the dataset gate.
test: test-py test-node eval eval-heldout eval-buyer

test-py:
	$(PYTHON) -m unittest discover -s tests -v

test-node:
	node tests/test_call_flow.js
	node tests/test_qr.js
	node tests/test_story.js

# Dataset gate: exits 1 if the wrong-total or silent-guess rate on dataset/negotiation_gold.jsonl
# rises above 2%. (PYTHON=/path/to/venv/bin/python make eval  if system python lacks the deps)
eval:
	$(PYTHON) dataset/eval_engine.py dataset/negotiation_gold.jsonl $(GATE_FLAGS)

# Held-out rows (dataset/heldout.jsonl): the same metrics, reported separately from the synthetic set. Rows are
# validated first (schema, no copies of the synthetic set, author did not tune the parser). Empty file: prints "no rows".
# Informational (no gate); only an invalid row fails it.
eval-heldout:
	$(PYTHON) dataset/eval_engine.py dataset/heldout.jsonl --heldout

# Buyer-message cases (dataset/buyer_cases.jsonl): terse messages such as "150 for 3" and what a person says they mean.
# A regression set written by the team that tuned the reader: it must all pass, and it is NOT an accuracy number.
eval-buyer:
	$(PYTHON) dataset/eval_buyer.py check

# A/B: rules only vs rules + LLM assist, on dataset/negotiation_gold.jsonl + dataset/failures.jsonl + dataset/heldout.jsonl (docs/LLM_ASSIST.md).
# Prints wrong_total, silent_guess, over_ask, the coverage of phrasing the rules did not know and the model's latency p50 / p95; exits 1 if
# the assist INCREASES wrong_total. Needs a configured model (LLM_API_KEY ...): without one it prints SKIPPED and exits 0. It spends model
# calls (--max-calls, default 200), so it is deliberately NOT part of `make test`.   make eval-llm   or   make eval-llm ARGS="--confirm correct"
eval-llm:
	$(PYTHON) dataset/eval_llm.py $(ARGS)

# See how a buyer message is read:   make read MSG="150 for 3"
read:
	$(PYTHON) dataset/eval_buyer.py show "$(MSG)"

# Add one buyer message to the dataset (it shows our reading and asks if it is right):   make add-case   or   make add-case MSG="150 for 3"
add-case:
	$(PYTHON) dataset/eval_buyer.py add $(if $(MSG),"$(MSG)",)

# Paste a whole conversation into a file and review every Buyer line:   make import-chat FILE=chat.txt
import-chat:
	$(PYTHON) dataset/eval_buyer.py import-chat $(FILE)

# Hand-labelled negotiation cases (informational report, never fails the build)
eval-cases:
	$(PYTHON) evals/run_eval.py

health:
	curl -s http://localhost:8000/api/health
