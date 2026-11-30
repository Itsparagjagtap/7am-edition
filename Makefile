# 7AM Edition — free, exam-aware Indian news digest
#   make setup   create .venv, install pipeline + web deps, download the embedding model, create .env
#   make all     run the pipeline once, then build + start the web app at http://localhost:3000
# Windows without make: use  .\make.ps1 <target>  (same targets)

ifeq ($(OS),Windows_NT)
  PYTHON ?= py -3.12
  VENV_PY := .venv\Scripts\python.exe
else
  PYTHON ?= python3
  VENV_PY := .venv/bin/python
endif

.PHONY: help setup venv deps model env web-deps run offline check cluster web dev all schedule test clean

help:
	@echo "make setup     - install everything (Python venv, npm packages, embedding model, .env)"
	@echo "make all       - run the pipeline once, then build + start the web app on :3000"
	@echo "make run       - one pipeline run (collect -> cluster -> summarise -> export)"
	@echo "make offline   - one pipeline run with LLM_PROVIDER=none"
	@echo "make check     - source health report -> source_report.csv"
	@echo "make web       - build + start the web app (production) on :3000"
	@echo "make dev       - web app in dev mode on :3000"
	@echo "make schedule  - run once a day at 07:00 Asia/Kolkata (optional)"
	@echo "make test      - pytest"

setup: venv deps env model web-deps

venv:
	$(PYTHON) -m venv .venv

deps:
	$(VENV_PY) -m pip install --upgrade pip
	$(VENV_PY) -m pip install -r requirements.txt

env:
	$(VENV_PY) -c "import os,shutil; os.path.exists('.env') or shutil.copy('.env.example','.env')"

model:
	$(VENV_PY) -m pipeline.dedupe_cluster

web-deps:
	cd web && npm install

run:
	$(VENV_PY) -m pipeline.run

offline:
	$(VENV_PY) -m pipeline.run --offline

check:
	$(VENV_PY) -m pipeline.check_sources

cluster:
	$(VENV_PY) -m pipeline.run --skip-collect --until cluster --samples 8

web:
	cd web && npm run build && npm run start

dev:
	cd web && npm run dev

all: run web

schedule:
	$(VENV_PY) -m pipeline.scheduler

test:
	$(VENV_PY) -m pytest -q pipeline/tests

clean:
	$(VENV_PY) -c "import shutil; [shutil.rmtree(p, ignore_errors=True) for p in ('web/.next', '.pytest_cache')]"
