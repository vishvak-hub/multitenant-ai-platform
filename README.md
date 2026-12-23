# Multi-Tenant AI Operations Platform

## Run
1. Copy .env.example to .env and fill in the values.
2. docker compose up -d --build
3. API docs: http://localhost:8000/docs, approvals UI: http://localhost:8000/ui

## Test
pip install -r requirements-dev.txt
alembic upgrade head
python -m scripts.seed
pytest

## Layout
src (app), tests, migrations, scripts, eval, config, prompts, docs

## Known limits
Connectors and email sending are mocked. See docs/04_risks.md.
