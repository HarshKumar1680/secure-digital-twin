.PHONY: setup test lint format clean demo workflow run

setup:
	pip install -e .[dev]

test:
	pytest tests/ -v

lint:
	ruff check .
	mypy src/ scripts/ tests/

format:
	ruff format .

clean:
	rm -rf .pytest_cache .mypy_cache .ruff_cache
	find . -type d -name __pycache__ -exec rm -rf {} +

demo:
	python -m sgt.dashboard.app

workflow:
	python scripts/final_demo.py

run:
	python -m sgt.main --steps 20
