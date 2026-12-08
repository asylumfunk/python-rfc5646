.DEFAULT_GOAL := test

VENV := .venv
PYTHON := $(VENV)/bin/python
BOOTSTRAP_PYTHON ?= python3
LOCAL_SECRET_KEY = "$${DJANGO_SECRET_KEY:-$$("$(PYTHON)" -B -c 'from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())')}"
DATA_FILE := var/django-db.json
DATABASE_BACKUP := var/django-db.sqlite3

.PHONY: venv venv.install run data.migrations data.migrate data.export data.import test test.lint test.format test.python test.standalone

venv:
	@if [ ! -x "$(PYTHON)" ]; then $(BOOTSTRAP_PYTHON) -m venv "$(VENV)"; fi

venv.install: venv
	"$(PYTHON)" -m pip install -r requirements-dev.txt

run:
	@mkdir -p var
	DJANGO_DEBUG="$${DJANGO_DEBUG:-1}" \
	DJANGO_SECRET_KEY=$(LOCAL_SECRET_KEY) \
	"$(PYTHON)" -B src/manage.py runserver

data.migrations:
	DJANGO_SECRET_KEY=$(LOCAL_SECRET_KEY) "$(PYTHON)" -B src/manage.py makemigrations

data.migrate:
	@mkdir -p var
	DJANGO_SECRET_KEY=$(LOCAL_SECRET_KEY) "$(PYTHON)" -B src/manage.py migrate

data.export:
	@mkdir -p "$(dir $(DATA_FILE))"
	@set -e; \
	fixture=$$(mktemp "$(DATA_FILE).XXXXXX"); \
	trap 'rm -f "$$fixture"' EXIT; \
	DJANGO_SECRET_KEY=$(LOCAL_SECRET_KEY) "$(PYTHON)" -B src/manage.py dumpdata \
		--all --natural-foreign --natural-primary --indent 2 --output "$$fixture"; \
	mv -f "$$fixture" "$(DATA_FILE)"

data.import:
	@set -e; \
	database="$${DJANGO_DATABASE_PATH-var/rfc5646.sqlite3}"; \
	if [ -f "$$database" ]; then \
		if [ "$$database" -ef "$(DATABASE_BACKUP)" ]; then \
			echo 'The development database and its backup must be different files.' >&2; \
			exit 1; \
		fi; \
		mkdir -p "$(dir $(DATABASE_BACKUP))"; \
		backup=$$(mktemp "$(DATABASE_BACKUP).XXXXXX"); \
		trap 'rm -f "$$backup"' EXIT; \
		cp -- "$$database" "$$backup"; \
		mv -f -- "$$backup" "$(DATABASE_BACKUP)"; \
	fi
	DJANGO_SECRET_KEY=$(LOCAL_SECRET_KEY) "$(PYTHON)" -B src/manage.py loaddata "$(DATA_FILE)"

test:
	$(MAKE) test.format
	$(MAKE) test.lint
	$(MAKE) test.python

test.lint:
	"$(PYTHON)" -m ruff check --no-cache src/

test.format:
	"$(PYTHON)" -m ruff format --no-cache src/

test.standalone:
	PYTHONPATH=src "$(PYTHON)" -B -m unittest discover -s src/rfc5646/tests -t src

test.python: test.standalone
	DJANGO_DATABASE_PATH="$${DJANGO_DATABASE_PATH:-:memory:}" \
	DJANGO_SECRET_KEY=$(LOCAL_SECRET_KEY) \
	"$(PYTHON)" -B src/manage.py test rfc5646.tests.django_tags
