PYTHON ?= python3
GATE_FLAGS = --max-wrong-total 0.02 --max-silent-guess 0.02

.PHONY: demo test test-py test-node eval eval-cases health

demo:
	DEMO_MODE=true docker compose up --build

# Everything CI runs: Python unit tests, Node suites and the dataset gate.
test: test-py test-node eval

test-py:
	$(PYTHON) -m unittest discover -s tests -v

test-node:
	node tests/test_flow_asr.js
	node tests/test_call_flow.js

# Dataset gate: exits 1 if the wrong-total or silent-guess rate on dataset/negotiation_gold.jsonl
# rises above 2%. (PYTHON=/path/to/venv/bin/python make eval  if system python lacks the deps)
eval:
	$(PYTHON) dataset/eval_engine.py dataset/negotiation_gold.jsonl $(GATE_FLAGS)

# Hand-labelled negotiation cases (informational report, never fails the build)
eval-cases:
	$(PYTHON) evals/run_eval.py

health:
	curl -s http://localhost:8000/api/health
