.DEFAULT_GOAL := test

VENV := .venv
PYTHON := $(VENV)/bin/python
VENV_INSTALL_STAMP := $(VENV)/.requirements-installed
BOOTSTRAP_PYTHON ?= python3
PUBLISH_CHECK_ONLY ?= 1
FORMAT_CHECK_ONLY ?= 0
VERSION_BUMP ?= auto
export PUBLISH_CHECK_ONLY RELEASE_TAG
export PYTHONPYCACHEPREFIX := $(CURDIR)/var/pycache

# Environment setup
.PHONY: venv venv.install venv.ensure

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

# Testing
.PHONY: test test.check test.format test.lint test.python \
        test.python.distribution test.python.automation

test:
	$(MAKE) test.format
	$(MAKE) test.lint
	$(MAKE) test.python

test.check:
	$(MAKE) test FORMAT_CHECK_ONLY=1

# Capture literal selectors before Make exports command-line variables.
override TEST_FILES := $(or $(strip $(value TEST_FILES)),src/)
# Explicit paths keep Ruff from treating @names as response files or - as stdin.
test.format test.lint: export RUFF_PATHS := $(foreach path,$(TEST_FILES),\
    $(if $(filter /% ./%,$(path)),$(path),./$(path)))

test.format: venv.ensure
	set -f; "$(PYTHON)" -m ruff format --no-cache $(if $(filter 1,$(FORMAT_CHECK_ONLY)),--check) -- $$RUFF_PATHS

test.lint: venv.ensure
	set -f; "$(PYTHON)" -m ruff check --no-cache --no-fix --no-fix-only -- $$RUFF_PATHS

# Capture selectors literally before Make evaluates or exports them.
override TEST_TARGETS := $(strip $(value TEST_TARGETS))
ifneq ($(TEST_TARGETS),)
export TEST_TARGETS
test.python: venv.ensure
	set -f; PYTHONPATH=src "$(PYTHON)" -m unittest -v -- $$TEST_TARGETS
else
test.python:
	$(MAKE) test.python.distribution
	$(MAKE) test.python.automation
endif

test.python.distribution: venv.ensure
	PYTHONPATH=src "$(PYTHON)" -m unittest discover -s src/rfc5646/tests -t src

test.python.automation: venv.ensure
	PYTHONPATH=src "$(PYTHON)" -m unittest discover -s src/automation/tests -t src

# Documentation
.PHONY: docs.build

docs.build: venv.ensure
	PYTHONDONTWRITEBYTECODE=1 "$(PYTHON)" -B -m mkdocs build --strict

# Data refresh
.PHONY: refresh refresh.data refresh.corpus refresh.data.submit

refresh:
	$(MAKE) refresh.data
	$(MAKE) refresh.corpus

refresh.data: venv.ensure
	PYTHONPATH=src "$(PYTHON)" -B -m rfc5646.bin.refresh_data $(DATA_ARGS)

refresh.corpus: venv.ensure
	PYTHONPATH=src "$(PYTHON)" -B -m rfc5646.bin.refresh_corpus $(CORPUS_ARGS)

refresh.data.submit: venv
	PYTHONPATH=src "$(PYTHON)" -B -m automation.pull_request submit-data-refresh

# Pull requests
.PHONY: pr.merge.prepare pr.merge

pr.merge.prepare: venv
	PYTHONPATH=src "$(PYTHON)" -B -m automation.pull_request prepare-merge

pr.merge: venv
	PYTHONPATH=src "$(PYTHON)" -B -m automation.pull_request merge-pull-request

# Releases
.PHONY: release.version.next release.preflight \
        release.candidate.prepare release.candidate.submit release.candidate.validate \
        release.pypi.publish release.prs.submit

release.version.next: venv
	@PYTHONPATH=src "$(PYTHON)" -B -m automation.release next-version $(VERSION_BUMP) $(VERSION_ARGS)

release.preflight: venv
	PYTHONPATH=src "$(PYTHON)" -B -m automation.pull_request check-release-eligibility

release.candidate.prepare: venv.ensure
	PYTHONPATH=src "$(PYTHON)" -B -m automation.release prepare-candidate $(VERSION_BUMP) $(VERSION_ARGS)

release.candidate.submit: venv.ensure
	PYTHONPATH=src "$(PYTHON)" -B -m automation.pull_request submit-candidate

release.candidate.validate: venv.ensure
	PYTHONPATH=src "$(PYTHON)" -B -m automation.release validate-revision "$(RELEASE_REVISION)"

release.pypi.publish: venv.ensure
	PYTHONPATH=src "$(PYTHON)" -B -m automation.release publish-pypi

release.prs.submit: venv
	PYTHONPATH=src "$(PYTHON)" -B -m automation.pull_request submit-release-prs
