.PHONY: test lint run
test:
	python -m pytest
lint:
	python -m ruff check src tests
run:
	python -c "import sys; sys.path.insert(0, 'src'); from riskbench.runner.cli import main; main()"
