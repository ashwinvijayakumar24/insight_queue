.PHONY: setup up down logs test migrate shell-api shell-worker clean help

# Default target
help:
	@echo "InsightQueue - Available Make Targets:"
	@echo "  make setup          - Initialize environment and install dependencies"
	@echo "  make up             - Start all services with docker-compose"
	@echo "  make down           - Stop all services"
	@echo "  make logs           - View logs from all services"
	@echo "  make logs-api       - View API service logs"
	@echo "  make logs-worker    - View worker service logs"
	@echo "  make test           - Run pytest"
	@echo "  make migrate        - Run Alembic migrations"
	@echo "  make shell-api      - Open shell in API container"
	@echo "  make shell-worker   - Open shell in worker container"
	@echo "  make clean          - Clean up containers, volumes, and cache"
	@echo "  make rebuild        - Rebuild and restart all services"

# Initialize environment and install dependencies
setup:
	@echo "Setting up InsightQueue..."
	cp .env.example .env
	python -m venv venv
	. venv/bin/activate && pip install -r requirements-dev.txt
	@echo "Setup complete! Activate venv with: source venv/bin/activate"

# Start all services
up:
	docker-compose up -d
	@echo "Services starting... Use 'make logs' to view logs"

# Stop all services
down:
	docker-compose down

# View logs from all services
logs:
	docker-compose logs -f

# View API logs only
logs-api:
	docker-compose logs -f api

# View worker logs only
logs-worker:
	docker-compose logs -f worker

# Run tests
test:
	pytest tests/ -v --cov=api --cov=worker --cov=shared --cov-report=term-missing

# Run Alembic migrations
migrate:
	docker-compose exec api alembic upgrade head

# Create a new migration
migration:
	@read -p "Enter migration message: " msg; \
	docker-compose exec api alembic revision --autogenerate -m "$$msg"

# Open shell in API container
shell-api:
	docker-compose exec api /bin/bash

# Open shell in worker container
shell-worker:
	docker-compose exec worker /bin/bash

# Open PostgreSQL shell
shell-db:
	docker-compose exec postgres psql -U postgres -d insightqueue

# Open Redis CLI
shell-redis:
	docker-compose exec redis redis-cli

# Clean up everything
clean:
	docker-compose down -v
	find . -type d -name "__pycache__" -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
	find . -type d -name ".pytest_cache" -exec rm -rf {} +
	@echo "Cleanup complete!"

# Rebuild and restart services
rebuild:
	docker-compose down
	docker-compose build --no-cache
	docker-compose up -d
	@echo "Services rebuilt and restarted!"

# Scale workers
scale-workers:
	@read -p "Enter number of workers: " count; \
	docker-compose up -d --scale worker=$$count

# Check service health
health:
	@echo "Checking service health..."
	@curl -s http://localhost:8000/health || echo "API not responding"
	@docker-compose ps
