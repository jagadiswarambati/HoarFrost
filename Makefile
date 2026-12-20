.PHONY: install lint type test openapi check build deploy smoke preflight

ifeq ($(OS),Windows_NT)
PY := backend/.venv/Scripts/python.exe
RUFF := backend/.venv/Scripts/ruff.exe
MYPY := backend/.venv/Scripts/mypy.exe
PYTEST := backend/.venv/Scripts/pytest.exe
NPM := npm.cmd
else
PY := backend/.venv/bin/python
RUFF := backend/.venv/bin/ruff
MYPY := backend/.venv/bin/mypy
PYTEST := backend/.venv/bin/pytest
NPM := npm
endif

install:
	uv pip install --python $(PY) -e "backend[dev]"
	$(NPM) --prefix web install

lint:
	$(RUFF) check --config backend/pyproject.toml backend/src backend/tests scripts
	$(RUFF) format --config backend/pyproject.toml --check backend/src backend/tests scripts
	$(NPM) --prefix web run lint

type:
	$(MYPY) --config-file backend/pyproject.toml backend/src/hoarfrost
	$(NPM) --prefix web run typecheck

test:
	$(PYTEST) -c backend/pyproject.toml backend/tests
	$(NPM) --prefix web run test

openapi:
	$(PY) scripts/export_openapi.py
	$(NPM) --prefix web run gen:api

check: lint type test openapi
	$(PY) scripts/verify_rules.py
	git diff --exit-code docs/openapi.json web/src/api/schema.d.ts

build:
	sam validate --lint
	sam build --use-container

deploy:
	sam deploy

smoke:
	$(PY) scripts/smoke.py --skip-live

preflight:
	@echo "preflight.sh is added in L12"
