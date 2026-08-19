.PHONY: up down seed ingest eval test backend-dev frontend-dev backend-install frontend-install

up:
	docker compose up --build

down:
	docker compose down

backend-install:
	cd backend && pip install -r requirements.txt

frontend-install:
	cd frontend && npm install

seed:
	cd backend && python -m app.database.seed

ingest:
	cd backend && python -m app.rag.ingest

eval:
	cd backend && python ../evaluation/evaluators/run_eval.py

test:
	cd backend && python -m pytest tests/ -v

backend-dev:
	cd backend && uvicorn app.main:app --reload

frontend-dev:
	cd frontend && npm run dev
