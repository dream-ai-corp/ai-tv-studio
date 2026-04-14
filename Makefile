.PHONY: dev build down test test-e2e lint format logs shell-backend

## Start all services with hot-reload (builds first if needed)
dev:
	docker compose up --build

## Build all images without starting
build:
	docker compose build

## Stop and remove containers
down:
	docker compose down

## Run backend unit tests inside the backend container
test:
	docker compose run --rm backend pytest tests/ -v

## Run Playwright e2e tests (requires services running)
test-e2e:
	npx playwright test

## Lint backend (ruff) and frontend (eslint)
lint:
	docker compose run --rm backend ruff check app/ tests/
	cd frontend && npm run lint

## Format backend (ruff) and frontend (prettier)
format:
	docker compose run --rm backend ruff format app/ tests/
	cd frontend && npm run format

## Tail logs for all services
logs:
	docker compose logs -f

## Open a shell in the running backend container
shell-backend:
	docker compose exec backend bash
