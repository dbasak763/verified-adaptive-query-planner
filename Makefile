.PHONY: lint test coverage evaluate research-data train-router compare-routers research build run

lint:
	ruff check .

test:
	pytest -q

coverage:
	pytest --cov=vaqp --cov-report=term-missing --cov-fail-under=80 -q

evaluate:
	PYTHONPATH=src python evaluation/run.py --min-routing-accuracy 1 --min-verification-pass-rate 1

research-data:
	PYTHONPATH=src python evaluation/generate_research_data.py

train-router:
	PYTHONPATH=src python scripts/train_router.py

compare-routers:
	PYTHONPATH=src python evaluation/compare_routers.py --require-llm --min-learned-accuracy 0.9

research: research-data train-router compare-routers

build:
	python -m build

run:
	PYTHONPATH=src python -m vaqp.cli query "What is the average faithfulness score by model family?"
