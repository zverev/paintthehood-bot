.PHONY: postgres-run postgres-stop postgres-logs postgres-url check-postgres

POSTGRES_CONTAINER ?= paintthehood-postgres
POSTGRES_IMAGE ?= postgres:16
POSTGRES_USER ?= postgres
POSTGRES_PASSWORD ?= postgres
POSTGRES_DB ?= paintthehood
POSTGRES_VOLUME ?= paintthehood_pgdata

postgres-run:
	echo "Creating container $(POSTGRES_CONTAINER)"; \
	docker run -d \
		--name $(POSTGRES_CONTAINER) \
		-e POSTGRES_USER=$(POSTGRES_USER) \
		-e POSTGRES_PASSWORD=$(POSTGRES_PASSWORD) \
		-e POSTGRES_DB=$(POSTGRES_DB) \
		-p 5433:5432 \
		-v $(POSTGRES_VOLUME):/var/lib/postgresql/data \
		$(POSTGRES_IMAGE); \

postgres-stop:
	docker stop $(POSTGRES_CONTAINER)

postgres-logs:
	docker logs -f $(POSTGRES_CONTAINER)

postgres-url:
	@echo "PG_URL=postgresql+psycopg2://$(POSTGRES_USER):$(POSTGRES_PASSWORD)@localhost:$(POSTGRES_HOST_PORT)/$(POSTGRES_DB)"

check-postgres:
	uv run --env-file .env python check_postgres.py
