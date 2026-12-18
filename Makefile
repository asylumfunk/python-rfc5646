.DEFAULT_GOAL := test

VENV := .venv
PYTHON := $(VENV)/bin/python
BOOTSTRAP_PYTHON ?= python3
PUBLISH_CHECK_ONLY ?= 1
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

refresh.data.pr:
	sh bin/refresh_data_pr.sh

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
	"$(PYTHON)" -m ruff format --no-cache src/

test.python: venv.install
	PYTHONPATH=src "$(PYTHON)" -B -m unittest discover -s src/rfc5646/tests -t src

docs.build: venv.install
	PYTHONDONTWRITEBYTECODE=1 "$(PYTHON)" -B -m mkdocs build --strict

release.pypi: venv.install
	"$(PYTHON)" -B src/release.py publish

VERSION_BUMP ?= auto
.PHONY: release release.number release.candidate release.candidate.pr test.build
release: venv.install
	"$(PYTHON)" -B src/release.py make $(VERSION_BUMP) $(VERSION_ARGS)

release.number: venv
	@"$(PYTHON)" -B src/release.py bump $(VERSION_BUMP) $(VERSION_ARGS)

release.candidate: venv
	PYTHON="$(PYTHON)" VERSION_BUMP="$(VERSION_BUMP)" sh bin/version_pr.sh prepare

release.candidate.pr:
	sh bin/version_pr.sh publish

test.build: venv.install
	PYTHONPATH=src "$(PYTHON)" -B -m unittest discover -s src/tests
