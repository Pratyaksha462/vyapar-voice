.PHONY: demo test health

demo:
	DEMO_MODE=true docker compose up --build

test:
	python3 -m unittest discover -s tests -v

health:
	curl -s http://localhost:8000/api/health
