.PHONY: lint test coverage evaluate build run

lint:
	ruff check .

test:
	pytest -q

coverage:
	pytest --cov=vaqp --cov-report=term-missing --cov-fail-under=80 -q

evaluate:
	PYTHONPATH=src python evaluation/run.py --min-routing-accuracy 1 --min-verification-pass-rate 1

build:
	python -m build

run:
	PYTHONPATH=src python -m vaqp.cli query "What is the average faithfulness score by model family?"
