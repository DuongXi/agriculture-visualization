.PHONY: help build up down restart logs clean status test lint health rebuild

COMPOSE = docker compose -f deploy/docker-compose.yaml

.PHONY: deploy-config deploy-core deploy-verify rice-demo rice-team deploy-down deploy-logs

deploy-config: ## Validate the modular Docker deployment
	bash scripts/stack.sh config --quiet

deploy-core: ## Start the modular rice warehouse stack
	bash scripts/stack.sh up -d --build --wait --wait-timeout 300

deploy-verify: ## Run end-to-end acceptance checks and stream restart/replay
	bash scripts/verify_pipeline.sh

rice-demo: ## Verify the Airflow to PostgreSQL report workflow on synthetic inputs
	bash scripts/stack.sh run --rm --no-deps pipeline-check python -m e2e.medallion demo

rice-team: ## Verify the two team weather downloads through MinIO Silver
	bash scripts/stack.sh run --rm --no-deps pipeline-check python -m e2e.medallion team

deploy-down: ## Stop the modular deployment while retaining data volumes
	bash scripts/stack.sh --profile '*' down

deploy-logs: ## Follow modular deployment logs
	bash scripts/stack.sh logs -f

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

.PHONY: warehouse

warehouse: ## Serve the local agricultural warehouse dashboard on port 8000
	python src/main.py

# ===========================
# Docker Lifecycle
# ===========================
build: ## Build all Docker images
	$(COMPOSE) build

up: ## Start all services (full stack, ~18GB RAM)
	$(COMPOSE) up -d

up-lite: ## Start the legacy stack with reduced resource limits
	$(COMPOSE) -f deploy/docker-compose.lite.yaml up -d

down: ## Stop all services
	$(COMPOSE) down

restart: ## Restart all services
	$(COMPOSE) down && $(COMPOSE) up -d

clean: ## Stop services and remove all volumes
	$(COMPOSE) down -v --remove-orphans

rebuild: ## Rebuild and restart all services from scratch
	$(COMPOSE) down && $(COMPOSE) build --no-cache && $(COMPOSE) up -d

# ===========================
# Observability
# ===========================
status: ## Show status of all services
	$(COMPOSE) ps

health: ## Check health of all services
	@echo "=== Service Health ===" && $(COMPOSE) ps --format "table {{.Name}}\t{{.Status}}"

logs: ## Tail logs for all services
	$(COMPOSE) logs -f

logs-%: ## Tail logs for a specific service (e.g., make logs-kafka)
	$(COMPOSE) logs -f $*

shell-%: ## Open a shell in a container (e.g., make shell-airflow-webserver)
	$(COMPOSE) exec $* /bin/bash 2>/dev/null || $(COMPOSE) exec $* /bin/sh

# ===========================
# Testing & Quality
# ===========================
test: ## Run Python tests
	python -m pytest src/tests/ -v --tb=short

lint: ## Lint Python code with flake8
	python -m flake8 src/airflow/ src/etl/ src/ingestion/ src/kafka/ src/quality/ src/main.py src/spark/ src/storage/ src/e2e/ src/postgres/ \
		--max-line-length=120 --ignore=E501,W503,E203 --count --statistics

format: ## Format Python and frontend code
	@echo "=== Formatting Python (black + isort) ==="
	black --line-length 120 src/
	isort --profile black --line-length 120 src/
	@echo "=== Formatting HTML/CSS/JS/JSON (prettier) ==="
	prettier --write "frontend/index.html" "frontend/packages/*.css" "frontend/packages/*.js" 2>/dev/null || echo "  prettier not installed (npm install -g prettier)"
	@echo "=== All formatting complete ==="

format-check: ## Check formatting without modifying files
	black --check --line-length 120 src/
	isort --check-only --profile black --line-length 120 src/

validate: ## Validate docker-compose config
	$(COMPOSE) config --quiet && echo "docker-compose.yaml: VALID"

# ===========================
# Pipeline Operations
# ===========================
kafka-topics: ## List Kafka topics
	$(COMPOSE) exec kafka kafka-topics --bootstrap-server localhost:29092 --list

spark-batch: ## Run Spark batch ETL job
	$(COMPOSE) exec spark-master spark-submit --master spark://spark-master:7077 /opt/spark_jobs/spark_batch_job.py

spark-stream: ## Run Spark streaming job
	$(COMPOSE) exec spark-master spark-submit --master spark://spark-master:7077 /opt/spark_jobs/spark_streaming_job.py

trigger-batch: ## Trigger batch ingestion DAG in Airflow
	$(COMPOSE) exec airflow-webserver airflow dags trigger batch_ingestion_dag

trigger-warehouse: ## Trigger warehouse transform DAG in Airflow
	$(COMPOSE) exec airflow-webserver airflow dags trigger warehouse_transform_dag

list-dags: ## List all Airflow DAGs
	$(COMPOSE) exec airflow-webserver airflow dags list

# ===========================
# Service UIs
# ===========================
airflow-ui: ## Show Airflow UI URL
	@echo "Airflow UI:    http://localhost:8080"

grafana-ui: ## Show Grafana UI URL
	@echo "Grafana UI:    http://localhost:3000"

minio-ui: ## Show MinIO Console URL
	@echo "MinIO Console: http://localhost:9001"

spark-ui: ## Show Spark Master UI URL
	@echo "Spark UI:      http://localhost:8081"

urls: ## Show all service URLs
	@echo "=== Service URLs ==="
	@echo "Airflow UI:    http://localhost:8080"
	@echo "Grafana UI:    http://localhost:3000"
	@echo "MinIO Console: http://localhost:9001"
	@echo "Spark UI:      http://localhost:8081"
	@echo "Prometheus:    http://localhost:9090"
	@echo "Kafka:         localhost:9092"

# ===========================
# Deployment (Multi-Provider)
# ===========================
deploy-local: ## Deploy with Docker Compose (full stack)
	./scripts/deploy.sh local

deploy-lite: ## Deploy with Docker Compose (lite, ~8GB RAM)
	./scripts/deploy.sh local-lite

deploy-k8s: ## Deploy to any Kubernetes cluster via Helm
	./scripts/deploy.sh k8s

deploy-aws: ## Deploy to AWS EKS (Terraform + Helm)
	./scripts/deploy.sh aws

deploy-gcp: ## Deploy to GCP GKE via Helm
	./scripts/deploy.sh gcp

deploy-azure: ## Deploy to Azure AKS via Helm
	./scripts/deploy.sh azure

deploy-onprem: ## Deploy to on-prem Kubernetes (k3s, kubeadm, etc.)
	./scripts/deploy.sh k8s helm/e2e-pipeline/values-onprem.yaml

deploy-status: ## Show deployment status
	./scripts/deploy.sh status

deploy-teardown: ## Remove deployment
	./scripts/deploy.sh teardown
