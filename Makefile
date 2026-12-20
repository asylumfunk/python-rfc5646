.DEFAULT_GOAL := test

VENV := .venv
PYTHON := $(VENV)/bin/python
BOOTSTRAP_PYTHON ?= python3
PUBLISH_CHECK_ONLY ?= 1
FORMAT_CHECK_ONLY ?= 0
export PUBLISH_CHECK_ONLY RELEASE_TAG
.PHONY: venv venv.install refresh refresh.data refresh.data.pr refresh.corpus test test.lint test.format test.python docs.build release.pypi

venv:
	@if [ ! -x "$(PYTHON)" ]; then $(BOOTSTRAP_PYTHON) -m venv "$(VENV)"; fi

venv.install: venv
	"$(PYTHON)" -m pip install -r requirements-dev.txt

refresh:
	$(MAKE) refresh.data
	$(MAKE) refresh.corpus

refresh.data: venv.install
	PYTHONPATH=src "$(PYTHON)" -B -m rfc5646.bin.refresh_data $(DATA_ARGS)

refresh.data.pr: venv
	"$(PYTHON)" -B src/pull_request.py refresh.data

refresh.corpus: venv.install
	PYTHONPATH=src "$(PYTHON)" -B -m rfc5646.bin.refresh_corpus $(CORPUS_ARGS)

test:
	$(MAKE) test.format
	$(MAKE) test.lint
	$(MAKE) test.python
	$(MAKE) test.build

test.lint: venv.install
	"$(PYTHON)" -m ruff check --no-cache src/

test.format: venv.install
	"$(PYTHON)" -m ruff format --no-cache $(if $(filter 1,$(FORMAT_CHECK_ONLY)),--check) src/

test.python: venv.install
	PYTHONPATH=src "$(PYTHON)" -B -m unittest discover -s src/rfc5646/tests -t src

docs.build: venv.install
	PYTHONDONTWRITEBYTECODE=1 "$(PYTHON)" -B -m mkdocs build --strict

release.pypi: venv.install
	"$(PYTHON)" -B src/release.py publish

VERSION_BUMP ?= auto
.PHONY: release.number release.candidate release.candidate.pr test.build

release.number: venv
	@"$(PYTHON)" -B src/release.py bump $(VERSION_BUMP) $(VERSION_ARGS)

release.candidate: venv.install
	"$(PYTHON)" -B src/release.py make $(VERSION_BUMP) $(VERSION_ARGS)

release.candidate.pr: venv
	"$(PYTHON)" -B src/pull_request.py release.candidate

test.build: venv.install
	PYTHONPATH=src "$(PYTHON)" -B -m unittest discover -s src/tests

.PHONY: release.reconcile
release.reconcile: venv
	"$(PYTHON)" -B src/pull_request.py release.reconcile
