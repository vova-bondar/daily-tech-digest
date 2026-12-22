IMAGE := daily-tech-digest

.PHONY: install lint format test run dry-run weekly site docker-build docker-run

install:
	pip install -e ".[dev]"

lint:
	ruff check .
	ruff format --check .

format:
	ruff check --fix .
	ruff format .

test:
	pytest --cov=digest --cov-report=term-missing:skip-covered

run:
	digest run

dry-run:
	digest run --dry-run

weekly:
	digest weekly

site:
	python -m digest.site digests site

docker-build:
	docker build -t $(IMAGE) .

docker-run:
	docker run --rm --env-file .env -v "$(CURDIR)/data:/app/data" -v "$(CURDIR)/digests:/app/digests" $(IMAGE)
