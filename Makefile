.PHONY: help postgres-run postgres-stop postgres-logs postgres-url check-postgres db-init test bot-run bot-image-build bot-run-docker bot-stop-docker bot-logs-docker bot-rm-docker

POSTGRES_CONTAINER ?= paintthehood-postgres
POSTGRES_IMAGE ?= postgres:16
POSTGRES_USER ?= postgres
POSTGRES_PASSWORD ?= postgres
POSTGRES_DB ?= paintthehood
POSTGRES_VOLUME ?= paintthehood_pgdata
POSTGRES_PORT ?= 5433
BOT_IMAGE ?= paintthehood-bot:latest
BOT_CONTAINER ?= paintthehood-bot-app
BOT_PORT ?= 3000
BOT_RUN_EXTRA_ARGS ?=

help: ## Show command list and quick usage
	@echo "Usage: make <command>"
	@echo ""
	@echo "Commands:"
	@awk 'BEGIN {FS = ":.*## "}; /^[a-zA-Z0-9_.-]+:.*## / {printf "  %-18s %s\n", $$1, $$2}' $(MAKEFILE_LIST)
	@echo ""
	@echo "Examples:"
	@echo "  make postgres-run"
	@echo "  make db-init"
	@echo "  make bot-run"
	@echo "  make bot-image-build && make bot-run-docker"

postgres-run: ## Start PostgreSQL container (maps configured POSTGRES_PORT to 5432)
	echo "Creating container $(POSTGRES_CONTAINER)"; \
	docker run -d \
		--name $(POSTGRES_CONTAINER) \
		-e POSTGRES_USER=$(POSTGRES_USER) \
		-e POSTGRES_PASSWORD=$(POSTGRES_PASSWORD) \
		-e POSTGRES_DB=$(POSTGRES_DB) \
		-p $(POSTGRES_PORT):5432 \
		-v $(POSTGRES_VOLUME):/var/lib/postgresql/data \
		$(POSTGRES_IMAGE); \

postgres-stop: ## Stop PostgreSQL container
	docker stop $(POSTGRES_CONTAINER)

postgres-logs: ## Tail PostgreSQL container logs
	docker logs -f $(POSTGRES_CONTAINER)

postgres-url: ## Print PG_URL and PG_URL_PSQL values for .env
	@echo "PG_URL=postgresql+psycopg2://$(POSTGRES_USER):$(POSTGRES_PASSWORD)@localhost:$(POSTGRES_PORT)/$(POSTGRES_DB)"
	@echo "PG_URL_PSQL=postgresql://$(POSTGRES_USER):$(POSTGRES_PASSWORD)@localhost:$(POSTGRES_PORT)/$(POSTGRES_DB)"

check-postgres: ## Check DB connectivity and sync tables via SQLAlchemy models
	uv run --env-file .env python check_postgres.py

db-init: ## Run SQL migration file migrations/001_init.sql using PG_URL_PSQL
	@set -a; \
	[ -f .env ] && . ./.env; \
	set +a; \
	if [ -z "$$PG_URL_PSQL" ]; then \
		echo "PG_URL_PSQL is not set. Add it to .env or export it in shell."; \
		exit 1; \
	fi; \
	psql "$$PG_URL_PSQL" -f migrations/001_init.sql

test: ## Run test suite
	uv run pytest

bot-run: ## Run bot locally from source with .env
	uv run --env-file .env python bot.py

bot-image-build: ## Build Docker image for bot
	docker build -t $(BOT_IMAGE) .

bot-run-docker: ## Run bot in Docker (uses .env and maps configured BOT_PORT)
	docker run -d \
		--name $(BOT_CONTAINER) \
		--env-file .env \
		-p $(BOT_PORT):$(BOT_PORT) \
		$(BOT_RUN_EXTRA_ARGS) \
		$(BOT_IMAGE)

bot-stop-docker: ## Stop bot Docker container
	docker stop $(BOT_CONTAINER)

bot-logs-docker: ## Tail bot Docker container logs
	docker logs -f $(BOT_CONTAINER)

bot-rm-docker: ## Force remove bot Docker container
	docker rm -f $(BOT_CONTAINER)
