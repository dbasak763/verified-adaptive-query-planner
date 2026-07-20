.PHONY: test evaluate run

test:
	pytest -q

evaluate:
	PYTHONPATH=src python evaluation/run.py

run:
	PYTHONPATH=src python -m vaqp.cli query "What is the average signal quality by region?"

