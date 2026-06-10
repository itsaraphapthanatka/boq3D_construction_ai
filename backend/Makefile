.PHONY: install lint format typecheck test run migrate makemigration docker-build

install:
	python3 -m venv .venv && . .venv/bin/activate && pip install -U pip && pip install -e ".[dev]"

lint:
	. .venv/bin/activate && ruff check src tests

format:
	. .venv/bin/activate && ruff format src tests

typecheck:
	. .venv/bin/activate && mypy src

test:
	. .venv/bin/activate && pytest

run:
	. .venv/bin/activate && uvicorn boq.main:app --reload --app-dir src

migrate:
	. .venv/bin/activate && alembic upgrade head

makemigration:
	. .venv/bin/activate && alembic revision --autogenerate -m "$(m)"

docker-build:
	docker build -t boq-backend:dev .
