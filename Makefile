.PHONY: venv install dev run test lint typecheck check clean uninstall purge

PY ?= python3
VENV := venv
BIN := $(VENV)/bin

venv:
	$(PY) -m venv $(VENV)
	$(BIN)/python -m pip install --upgrade pip
	$(BIN)/python -m pip install .
	@echo "✓ venv ready — run: source $(VENV)/bin/activate && python3 main.py"

install: venv

dev: venv
	$(BIN)/python -m pip install -e ".[dev]"

run:
	$(BIN)/python main.py

test:
	$(BIN)/python -m pytest

lint:
	$(BIN)/python -m ruff check main.py taptype tests

typecheck:
	$(BIN)/python -m mypy main.py taptype

check:
	$(BIN)/python -m py_compile main.py taptype/*.py
	$(BIN)/python -m pytest

clean:
	rm -rf __pycache__ taptype/__pycache__ .pytest_cache .ruff_cache .mypy_cache
	rm -rf build dist packaging-out *.egg-info .coverage htmlcov coverage.xml
	rm -f assets/click.wav /tmp/taptype_click.wav
	find . -not -path "./$(VENV)/*" -name "*.pyc" -delete

uninstall:
	rm -rf $(VENV)
	rm -rf ~/.cache/taptype
	@echo "✓ venv and ~/.cache/taptype removed"

purge: clean uninstall
	rm -rf ~/.config/taptype
	@echo "✓ venv, build artifacts, ~/.cache/taptype, and ~/.config/taptype removed"
