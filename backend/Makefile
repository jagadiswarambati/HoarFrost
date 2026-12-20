ifeq ($(OS),Windows_NT)
PY := python
else
PY := python3
endif

build-ApiFunction:
	$(PY) build_lambda.py "$(ARTIFACTS_DIR)"
