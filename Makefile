.PHONY: help install install-cli test lint format run-python run-go docker docker-down docker-logs clean

PYTHON_DIR := backend/python
GO_DIR := backend/go
CLI_DIR := cli

BLUE := \033[0;34m
GREEN := \033[0;32m
YELLOW := \033[0;33m
RED := \033[0;31m
NC := \033[0m

help: ## Show available commands
	@echo "$(BLUE)NetworkOps AI - Available Commands$(NC)"
	@echo ""
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "  $(GREEN)%-20s$(NC) %s\n", $$1, $$2}'

install: ## Install Python backend dependencies
	@echo "$(BLUE)Installing Python backend dependencies...$(NC)"
	pip install -r $(PYTHON_DIR)/requirements.txt

install-cli: ## Install CLI dependencies
	@echo "$(BLUE)Installing CLI dependencies...$(NC)"
	pip install -r $(CLI_DIR)/requirements.txt

test: ## Run Python unit tests
	@echo "$(BLUE)Running Python unit tests...$(NC)"
	pytest $(PYTHON_DIR)/tests/ -v --tb=short

test-cov: ## Run Python unit tests with coverage
	@echo "$(BLUE)Running Python unit tests with coverage...$(NC)"
	pytest $(PYTHON_DIR)/tests/ -v --cov=app --cov-report=term-missing

lint: ## Run ruff linter on Python code
	@echo "$(BLUE)Running ruff linter...$(NC)"
	ruff check $(PYTHON_DIR)/ $(CLI_DIR)/

format: ## Format Python code with ruff
	@echo "$(BLUE)Formatting Python code...$(NC)"
	ruff format $(PYTHON_DIR)/ $(CLI_DIR)/

run-python: ## Start Python backend server
	@echo "$(GREEN)Starting Python backend on port 8000...$(NC)"
	cd $(PYTHON_DIR) && python main.py

run-go: ## Start Go collector server
	@echo "$(GREEN)Starting Go collector...$(NC)"
	cd $(GO_DIR) && go run ./cmd/server/main.go

docker: ## Build and start Docker containers
	@echo "$(BLUE)Building and starting Docker containers...$(NC)"
	docker compose up --build -d
	@echo "$(GREEN)Containers started. Use 'make docker-logs' to view logs.$(NC)"

docker-down: ## Stop Docker containers
	@echo "$(YELLOW)Stopping Docker containers...$(NC)"
	docker compose down

docker-logs: ## Show Docker container logs
	docker compose logs -f

clean: ## Clean build artifacts
	@echo "$(YELLOW)Cleaning build artifacts...$(NC)"
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .pytest_cache -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true
	rm -rf $(PYTHON_DIR)/.pytest_cache
	@echo "$(GREEN)Clean complete.$(NC)"
