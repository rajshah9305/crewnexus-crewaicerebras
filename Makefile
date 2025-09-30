# CrewNexus Makefile
# Provides convenient commands for development and deployment

.PHONY: help install dev build test clean docker-build docker-up docker-down migrate seed lint format

# Default target
help:
	@echo "Available commands:"
	@echo "  install      - Install dependencies for both backend and frontend"
	@echo "  dev          - Start development servers"
	@echo "  build        - Build production images"
	@echo "  test         - Run tests"
	@echo "  clean        - Clean build artifacts and containers"
	@echo "  docker-build - Build Docker images"
	@echo "  docker-up    - Start Docker containers"
	@echo "  docker-down  - Stop Docker containers"
	@echo "  migrate      - Run database migrations"
	@echo "  seed         - Seed database with sample data"
	@echo "  lint         - Run code linting"
	@echo "  format       - Format code"

# Environment setup
install:
	@echo "Installing backend dependencies..."
	cd backend && pip install -r requirements.txt
	@echo "Installing frontend dependencies..."
	cd frontend && npm install

# Development
dev:
	@echo "Starting development environment..."
	$(MAKE) dev-backend &
	$(MAKE) dev-frontend &
	@echo "Development servers started!"
	@echo "Backend: http://localhost:8000"
	@echo "Frontend: http://localhost:3000"
	@echo "API Docs: http://localhost:8000/docs"

dev-backend:
	cd backend && uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

dev-frontend:
	cd frontend && npm run dev

# Production build
build:
	@echo "Building production images..."
	docker-compose build

test:
	@echo "Running backend tests..."
	cd backend && pytest
	@echo "Running frontend tests..."
	cd frontend && npm test

# Cleanup
clean:
	@echo "Cleaning build artifacts..."
	cd frontend && rm -rf .next out
	cd backend && find . -type f -name "*.pyc" -delete
	cd backend && find . -type d -name "__pycache__" -delete
	@echo "Stopping and removing containers..."
	docker-compose down -v --remove-orphans
	docker system prune -f

# Docker operations
docker-build:
	@echo "Building Docker images..."
	docker-compose build

docker-up:
	@echo "Starting Docker containers..."
	docker-compose up -d
	@echo "Services started!"
	@echo "Frontend: http://localhost:3000"
	@echo "Backend: http://localhost:8000"
	@echo "Grafana: http://localhost:3001"
	@echo "Prometheus: http://localhost:9090"

docker-down:
	@echo "Stopping Docker containers..."
	docker-compose down

docker-logs:
	@echo "Viewing logs..."
	docker-compose logs -f

docker-shell-backend:
	docker exec -it crewnexus-backend /bin/bash

docker-shell-frontend:
	docker exec -it crewnexus-frontend /bin/sh

docker-shell-postgres:
	docker exec -it crewnexus-postgres psql -U postgres -d crewnexus

docker-shell-redis:
	docker exec -it crewnexus-redis redis-cli

# Database operations
migrate:
	@echo "Running database migrations..."
	cd backend && alembic upgrade head

migrate-create:
	@echo "Creating new migration..."
	cd backend && alembic revision --autogenerate -m "$(message)"

seed:
	@echo "Seeding database with sample data..."
	cd backend && python scripts/seed_database.py

reset-db:
	@echo "Resetting database..."
	cd backend && alembic downgrade base && alembic upgrade head
	$(MAKE) seed

# Code quality
lint:
	@echo "Running backend linting..."
	cd backend && black --check .
	cd backend && isort --check-only .
	cd backend && mypy .
	@echo "Running frontend linting..."
	cd frontend && npm run lint

format:
	@echo "Formatting backend code..."
	cd backend && black .
	cd backend && isort .
	@echo "Formatting frontend code..."
	cd frontend && npm run format

type-check:
	@echo "Running TypeScript type checking..."
	cd frontend && npm run type-check

# Development utilities
setup:
	@echo "Setting up development environment..."
	cp .env.example .env
	$(MAKE) install
	$(MAKE) migrate
	$(MAKE) seed

logs:
	@echo "Viewing application logs..."
	tail -f backend/logs/*.log frontend/.next/logs/*.log 2>/dev/null || echo "Log files not found"

backup:
	@echo "Creating database backup..."
	docker exec crewnexus-postgres pg_dump -U postgres crewnexus > backup_$(shell date +%Y%m%d_%H%M%S).sql

restore:
	@echo "Restoring database from backup..."
	docker exec -i crewnexus-postgres psql -U postgres -d crewnexus < $(file)

# Monitoring
monitor:
	@echo "Starting monitoring stack..."
	docker-compose up -d prometheus grafana
	@echo "Prometheus: http://localhost:9090"
	@echo "Grafana: http://localhost:3001 (admin/admin)"

# Performance testing
load-test:
	@echo "Running load tests..."
	cd backend && locust -f tests/load_test.py --host=http://localhost:8000

# Security
security-scan:
	@echo "Running security scan..."
	cd backend && bandit -r app/
	cd backend && safety check

# Documentation
docs:
	@echo "Generating API documentation..."
	cd backend && python -m app.main --generate-docs
	@echo "Documentation generated in docs/ directory"

# CI/CD helpers
ci-test:
	@echo "Running CI tests..."
	$(MAKE) lint
	$(MAKE) type-check
	$(MAKE) test

ci-build:
	@echo "Building for CI..."
	$(MAKE) build
	docker-compose -f docker-compose.yml -f docker-compose.ci.yml up -d
	$(MAKE) ci-test

# Deployment helpers
deploy-staging:
	@echo "Deploying to staging..."
	docker-compose -f docker-compose.yml -f docker-compose.staging.yml up -d

deploy-production:
	@echo "Deploying to production..."
	docker-compose -f docker-compose.yml -f docker-compose.prod.yml up -d

# Maintenance
update-deps:
	@echo "Updating dependencies..."
	cd backend && pip-compile requirements.in
	cd backend && pip-compile requirements-dev.in
	cd frontend && npm update

check-updates:
	@echo "Checking for updates..."
	cd backend && pip list --outdated
	cd frontend && npm outdated

# System information
info:
	@echo "System Information:"
	@echo "==================="
	@echo "Docker version: $(shell docker --version)"
	@echo "Docker Compose version: $(shell docker-compose --version)"
	@echo "Python version: $(shell python --version)"
	@echo "Node.js version: $(shell node --version)"
	@echo "NPM version: $(shell npm --version)"
	@echo "Available memory: $(shell free -h | grep Mem | awk '{print $$2}')"
	@echo "Available disk: $(shell df -h . | tail -1 | awk '{print $$4}')"

# Quick start
quickstart:
	@echo "Starting CrewNexus quickly..."
	$(MAKE) setup
	$(MAKE) docker-up
	@echo "CrewNexus is ready!"
	@echo "Visit: http://localhost:3000"