.PHONY: setup test lint format clean demo run evaluate

setup:
	pip install -e .[dev]

test:
	pytest tests/ -v

lint:
	ruff check .
	mypy src/ tests/

format:
	ruff format .

clean:
	rm -rf .pytest_cache .mypy_cache
	find . -type d -name __pycache__ -exec rm -rf {} +

demo:
	python -m sgt.dashboard.app

run:
	python -m sgt.main --steps 20

evaluate:
	python scripts/bench.py
