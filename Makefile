.DEFAULT_GOAL := test

VENV := .venv
PYTHON := $(VENV)/bin/python
VENV_INSTALL_STAMP := $(VENV)/.requirements-installed
BOOTSTRAP_PYTHON ?= python3
PUBLISH_CHECK_ONLY ?= 1
FORMAT_CHECK_ONLY ?= 0
export PUBLISH_CHECK_ONLY RELEASE_TAG
.PHONY: venv venv.install venv.ensure refresh refresh.data refresh.data.submit refresh.corpus test test.lint test.format test.python docs.build release.pypi.publish

venv:
	@if [ ! -x "$(PYTHON)" ]; then \
		rm -f "$(VENV_INSTALL_STAMP)"; \
		$(BOOTSTRAP_PYTHON) -m venv "$(VENV)"; \
	fi

venv.install: venv
	@rm -f "$(VENV_INSTALL_STAMP)"
	"$(PYTHON)" -m pip install -r requirements-dev.txt
	@touch "$(VENV_INSTALL_STAMP)"

venv.ensure: venv requirements-dev.txt requirements.txt pyproject.toml
	@if [ ! -f "$(VENV_INSTALL_STAMP)" ] || \
		[ requirements-dev.txt -nt "$(VENV_INSTALL_STAMP)" ] || \
		[ requirements.txt -nt "$(VENV_INSTALL_STAMP)" ] || \
		[ pyproject.toml -nt "$(VENV_INSTALL_STAMP)" ]; then \
		$(MAKE) venv.install; \
	fi

refresh:
	$(MAKE) refresh.data
	$(MAKE) refresh.corpus

refresh.data: venv.ensure
	PYTHONPATH=src "$(PYTHON)" -B -m rfc5646.bin.refresh_data $(DATA_ARGS)

refresh.data.submit: venv
	"$(PYTHON)" -B src/pull_request.py submit-data-refresh

refresh.corpus: venv.ensure
	PYTHONPATH=src "$(PYTHON)" -B -m rfc5646.bin.refresh_corpus $(CORPUS_ARGS)

test:
	$(MAKE) test.format
	$(MAKE) test.lint
	$(MAKE) test.python
	$(MAKE) test.automation

test.lint: venv.ensure
	"$(PYTHON)" -m ruff check --no-cache src/

test.format: venv.ensure
	"$(PYTHON)" -m ruff format --no-cache $(if $(filter 1,$(FORMAT_CHECK_ONLY)),--check) src/

test.python: venv.ensure
	PYTHONPATH=src "$(PYTHON)" -B -m unittest discover -s src/rfc5646/tests -t src

docs.build: venv.ensure
	PYTHONDONTWRITEBYTECODE=1 "$(PYTHON)" -B -m mkdocs build --strict

release.pypi.publish: venv.ensure
	"$(PYTHON)" -B src/release.py publish-pypi

VERSION_BUMP ?= auto
.PHONY: release.version.next release.candidate.prepare release.candidate.submit release.candidate.validate test.automation

release.version.next: venv
	@"$(PYTHON)" -B src/release.py next-version $(VERSION_BUMP) $(VERSION_ARGS)

release.candidate.prepare: venv.ensure
	"$(PYTHON)" -B src/release.py prepare-candidate $(VERSION_BUMP) $(VERSION_ARGS)

release.candidate.submit: venv.ensure
	"$(PYTHON)" -B src/pull_request.py submit-candidate

release.candidate.validate: venv.ensure
	"$(PYTHON)" -B src/release.py validate-revision "$(RELEASE_REVISION)"

test.automation: venv.ensure
	PYTHONPATH=src "$(PYTHON)" -B -m unittest discover -s src/tests

.PHONY: release.reconcile release.preflight
release.preflight: venv
	"$(PYTHON)" -B src/pull_request.py check-release-eligibility

release.reconcile: venv
	"$(PYTHON)" -B src/pull_request.py reconcile-releases
