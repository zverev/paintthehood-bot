.PHONY: postgres-run postgres-stop postgres-logs postgres-url check-postgres db-init test bot-run

POSTGRES_CONTAINER ?= paintthehood-postgres
POSTGRES_IMAGE ?= postgres:16
POSTGRES_USER ?= postgres
POSTGRES_PASSWORD ?= postgres
POSTGRES_DB ?= paintthehood
POSTGRES_VOLUME ?= paintthehood_pgdata
POSTGRES_PORT ?= 5433

postgres-run:
	echo "Creating container $(POSTGRES_CONTAINER)"; \
	docker run -d \
		--name $(POSTGRES_CONTAINER) \
		-e POSTGRES_USER=$(POSTGRES_USER) \
		-e POSTGRES_PASSWORD=$(POSTGRES_PASSWORD) \
		-e POSTGRES_DB=$(POSTGRES_DB) \
		-p $(POSTGRES_PORT):5432 \
		-v $(POSTGRES_VOLUME):/var/lib/postgresql/data \
		$(POSTGRES_IMAGE); \

postgres-stop:
	docker stop $(POSTGRES_CONTAINER)

postgres-logs:
	docker logs -f $(POSTGRES_CONTAINER)

postgres-url:
	@echo "PG_URL=postgresql+psycopg2://$(POSTGRES_USER):$(POSTGRES_PASSWORD)@localhost:$(POSTGRES_PORT)/$(POSTGRES_DB)"
	@echo "PG_URL_PSQL=postgresql://$(POSTGRES_USER):$(POSTGRES_PASSWORD)@localhost:$(POSTGRES_PORT)/$(POSTGRES_DB)"

check-postgres:
	uv run --env-file .env python check_postgres.py

db-init:
	@set -a; \
	[ -f .env ] && . ./.env; \
	set +a; \
	if [ -z "$$PG_URL_PSQL" ]; then \
		echo "PG_URL_PSQL is not set. Add it to .env or export it in shell."; \
		exit 1; \
	fi; \
	psql "$$PG_URL_PSQL" -f migrations/001_init.sql

test:
	uv run pytest

bot-run:
	uv run --env-file .env python bot.py
