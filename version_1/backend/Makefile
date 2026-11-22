# Equivalente en bash de los scripts de PowerShell. Requiere el entorno virtual activo.
.PHONY: install check run migrate

install:
	pip install -e ".[dev]"

check:
	ruff format --check .
	ruff check .
	mypy app tests scripts alembic
	pytest

run:
	uvicorn app.main:app --reload --port 8000

migrate:
	alembic upgrade head
