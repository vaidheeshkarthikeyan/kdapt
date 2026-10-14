# Makefile for KDAPT Prediction Service

.PHONY: help install test build run run-grpc run-http clean docker-build docker-run

# Default target
help:
	@echo "KDAPT Prediction Service - Available Commands:"
	@echo ""
	@echo "=== Development ==="
	@echo "  install              Install Python dependencies"
	@echo "  test                 Run tests"
	@echo "  run                  Run service in HTTP mode on port 8001 (default)"
	@echo "  run-grpc             Run service in gRPC mode on port 50051"
	@echo "  run-http             Run service in HTTP mode on port 8001"
	@echo "  run-dual             Run both HTTP and gRPC modes simultaneously"
	@echo "  run-debug            Run HTTP service with debug logging"
	@echo "  run-debug-grpc       Run gRPC service with debug logging"
	@echo ""
	@echo "=== Docker Operations ==="
	@echo "  build                Build Docker image with cache"
	@echo "  build-fast           Build with progress output"
	@echo "  build-no-cache       Build without cache"
	@echo "  docker-run           Run container with both ports"
	@echo "  docker-run-detached  Run container in background"
	@echo "  docker-run-http      Run HTTP service container only"
	@echo "  docker-run-grpc      Run gRPC service container only"
	@echo "  docker-run-dual      Run both HTTP and gRPC containers"
	@echo "  docker-stop          Stop main container"
	@echo "  docker-stop-all      Stop all prediction service containers"
	@echo ""
	@echo "=== Health & Monitoring ==="
	@echo "  health               Check HTTP service health"
	@echo "  health-http          Check HTTP service specifically"
	@echo "  health-grpc          Check gRPC service specifically"
	@echo "  status               Show service status summary"
	@echo "  status-detailed      Show detailed service status"
	@echo "  logs                 View service logs"
	@echo ""
	@echo "=== Code Quality ==="
	@echo "  lint                 Run code linting"
	@echo "  format               Format code"
	@echo "  type-check           Run type checking"
	@echo "  clean                Clean up temporary files"

# Install dependencies
install:
	pip install -r requirements.txt

# Run tests
test:
	pytest tests/ -v

test-coverage:
	pytest --cov=src tests/ --cov-report=html

# Run service in different modes
run:
	./start.sh --mode http --port 8001

run-grpc:
	./start.sh --mode grpc --port 50051

run-http:
	./start.sh --mode http --port 8001

run-dual:
	@echo "Starting dual-mode prediction service (HTTP + gRPC)..."
	@./start.sh --mode http --port 8001 & \
	sleep 2 && \
	./start.sh --mode grpc --port 50051 & \
	wait

run-debug:
	PREDICTION_DEBUG=true PREDICTION_LOG_LEVEL=DEBUG ./start.sh --mode http --port 8001

run-debug-grpc:
	PREDICTION_DEBUG=true PREDICTION_LOG_LEVEL=DEBUG ./start.sh --mode grpc --port 50051

# Docker operations
build:
	DOCKER_BUILDKIT=1 docker build -t kdapt-prediction-service .

build-fast:
	DOCKER_BUILDKIT=1 docker build --progress=plain -t kdapt-prediction-service .

build-no-cache:
	DOCKER_BUILDKIT=1 docker build --no-cache -t kdapt-prediction-service .

docker-run:
	docker run -p 8001:8001 -p 50051:50051 kdapt-prediction-service

docker-run-detached:
	docker run -d -p 8001:8001 -p 50051:50051 --name kdapt-prediction kdapt-prediction-service

docker-run-http:
	docker run -p 8001:8001 --name kdapt-prediction-http kdapt-prediction-service python -m src.server --mode http --port 8001

docker-run-http-detached:
	docker run -d -p 8001:8001 --name kdapt-prediction-http kdapt-prediction-service python -m src.server --mode http --port 8001

docker-run-grpc:
	docker run -p 50051:50051 --name kdapt-prediction-grpc kdapt-prediction-service python -m src.server --mode grpc --port 50051

docker-run-grpc-detached:
	docker run -d -p 50051:50051 --name kdapt-prediction-grpc kdapt-prediction-service python -m src.server --mode grpc --port 50051

docker-run-dual:
	@echo "Starting dual-mode Docker containers..."
	@docker run -d -p 8001:8001 --name kdapt-prediction-http kdapt-prediction-service python -m src.server --mode http --port 8001
	@sleep 2
	@docker run -d -p 50051:50051 --name kdapt-prediction-grpc kdapt-prediction-service python -m src.server --mode grpc --port 50051
	@echo "Both HTTP (8001) and gRPC (50051) services started"

docker-stop:
	docker stop kdapt-prediction || true
	docker rm kdapt-prediction || true

docker-stop-http:
	docker stop kdapt-prediction-http || true
	docker rm kdapt-prediction-http || true

docker-stop-grpc:
	docker stop kdapt-prediction-grpc || true
	docker rm kdapt-prediction-grpc || true

docker-stop-all:
	@echo "Stopping all prediction service containers..."
	@docker stop kdapt-prediction kdapt-prediction-http kdapt-prediction-grpc 2>/dev/null || true
	@docker rm kdapt-prediction kdapt-prediction-http kdapt-prediction-grpc 2>/dev/null || true
	@echo "All prediction service containers stopped"

# Development tools
lint:
	flake8 src/ tests/
	black --check src/ tests/

format:
	black src/ tests/

type-check:
	mypy src/

# Clean up
clean:
	find . -type f -name "*.pyc" -delete
	find . -type d -name "__pycache__" -delete
	find . -type d -name "*.egg-info" -exec rm -rf {} +
	rm -rf .pytest_cache/
	rm -rf htmlcov/
	rm -rf dist/
	rm -rf build/

# Generate protobuf files (if protoc is available)
proto:
	python -m grpc_tools.protoc -I./proto --python_out=./src --grpc_python_out=./src ./proto/prediction.proto

# Development setup
dev-setup: install
	pip install pytest pytest-asyncio pytest-cov black flake8 mypy
	cp .env.example .env
	@echo "Development environment setup complete!"
	@echo "Edit .env file with your configuration"

# Quick health check
health:
	curl -f http://localhost:8001/health || echo "HTTP service not running on port 8001"

health-http:
	curl -f http://localhost:8001/health || echo "HTTP service not running on port 8001"

health-grpc:
	@echo "Checking gRPC service on port 50051..."
	@nc -z localhost 50051 && echo "gRPC service is running" || echo "gRPC service not running on port 50051"

# View logs
logs:
	tail -f logs/prediction-service.log

# Show service status
status:
	@echo "Checking service status..."
	@echo "HTTP Service (port 8001):"
	@curl -s http://localhost:8001/health | python -m json.tool 2>/dev/null || echo "  ✗ Not responding"
	@echo "gRPC Service (port 50051):"
	@nc -z localhost 50051 && echo "  ✓ Running" || echo "  ✗ Not running"

status-detailed:
	@echo "=== KDAPT Prediction Service Status ==="
	@echo "HTTP Service (port 8001):"
	@curl -s http://localhost:8001/health | python -m json.tool 2>/dev/null && echo "  ✓ HTTP service healthy" || echo "  ✗ HTTP service not responding"
	@echo ""
	@echo "gRPC Service (port 50051):"
	@nc -z localhost 50051 && echo "  ✓ gRPC service running" || echo "  ✗ gRPC service not running"
	@echo ""
	@echo "Docker Containers:"
	@docker ps --filter "name=kdapt-prediction" --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}" 2>/dev/null || echo "  No Docker containers running"