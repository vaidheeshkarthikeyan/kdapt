# KDAPT Prediction Service - Standalone Setup Guide

This guide provides detailed instructions for setting up and running the KDAPT Prediction Service as an independent service, separate from the main KDAPT ecosystem.

## Prerequisites

- **Python 3.11+** (Required)
- **Docker** (Optional, but recommended)
- **Database** (PostgreSQL, MySQL, or SQLite)

## Setup Methods

### Method 1: Docker Deployment (Recommended)

#### 1. Build the Docker Image

```bash
cd kdapt-prediction-service
make build
# Or manually:
# DOCKER_BUILDKIT=1 docker build -t kdapt-prediction-service .
```

#### 2. Create Environment Configuration

```bash
# Copy the example environment file
cp .env.example .env

# Edit the configuration file
nano .env
```

**Example .env configuration:**

```env
# Service Configuration
PREDICTION_VERSION=1.0.0
PREDICTION_DEBUG=false
PREDICTION_LOG_LEVEL=INFO

# Server Settings
PREDICTION_GRPC_HOST=0.0.0.0
PREDICTION_GRPC_PORT=50051
PREDICTION_FASTAPI_HOST=0.0.0.0
PREDICTION_FASTAPI_PORT=8000

# Database Configuration (choose one)
# PostgreSQL
PREDICTION_DATABASE_URL=postgresql://username:password@localhost:5432/kdapt_db
PREDICTION_DATABASE_TYPE=postgresql

# MySQL
# PREDICTION_DATABASE_URL=mysql://username:password@localhost:3306/kdapt_db
# PREDICTION_DATABASE_TYPE=mysql

# SQLite (for testing)
# PREDICTION_DATABASE_URL=sqlite:///./data/kdapt.db
# PREDICTION_DATABASE_TYPE=sqlite

# ML Model Configuration
PREDICTION_DEFAULT_MODELS=["SARIMA", "LSTM", "Prophet", "XGBoost", "MovingAverage"]
PREDICTION_ENSEMBLE_ENABLED=true
PREDICTION_MAX_FORECAST_PERIODS=12
PREDICTION_DEFAULT_FREQUENCY=MS

# Performance Settings
PREDICTION_MAX_WORKERS=4
PREDICTION_REQUEST_TIMEOUT=300
PREDICTION_MAX_CONCURRENT_REQUESTS=10

# Caching
PREDICTION_CACHE_ENABLED=true
PREDICTION_CACHE_TTL=3600
```

#### 3. Run the Service

**Option A: gRPC Mode (Default)**

```bash
docker run -d \
  --name kdapt-prediction \
  -p 50051:50051 \
  --env-file .env \
  kdapt-prediction-service
```

**Option B: HTTP Mode (For Testing)**

```bash
docker run -d \
  --name kdapt-prediction-http \
  -p 8000:8000 \
  --env-file .env \
  kdapt-prediction-service \
  python -m src.server --mode http --port 8000
```

**Option C: Dual Mode (Both gRPC and HTTP)**

```bash
docker run -d \
  --name kdapt-prediction-dual \
  -p 50051:50051 \
  -p 8000:8000 \
  --env-file .env \
  kdapt-prediction-service \
  python -m src.server --mode grpc --port 50051 &
  python -m src.server --mode http --port 8000
```

#### 4. Verify Service

```bash
# Check container status
docker ps | grep kdapt-prediction

# Check logs
docker logs kdapt-prediction

# Test HTTP endpoint (if running)
curl http://localhost:8000/health

# Test gRPC endpoint (requires grpcurl)
grpcurl -plaintext localhost:50051 list
```

---

### Method 2: Local Python Installation

#### 1. Clone and Navigate

```bash
cd kdapt-prediction-service
```

#### 2. Create Virtual Environment

```bash
# Create virtual environment
python3 -m venv venv

# Activate virtual environment
# On Linux/Mac:
source venv/bin/activate
# On Windows:
# venv\Scripts\activate
```

#### 3. Install Dependencies

```bash
# Install all dependencies
pip install -r requirements.txt

# Or use make command
make install
```

#### 4. Create Configuration

```bash
# Create .env file with your configuration
cat > .env << EOF
# Service Configuration
PREDICTION_VERSION=1.0.0
PREDICTION_DEBUG=false
PREDICTION_LOG_LEVEL=INFO

# Server Settings
PREDICTION_GRPC_HOST=0.0.0.0
PREDICTION_GRPC_PORT=50051
PREDICTION_FASTAPI_HOST=0.0.0.0
PREDICTION_FASTAPI_PORT=8000

# Database Configuration
PREDICTION_DATABASE_URL=sqlite:///./data/kdapt.db
PREDICTION_DATABASE_TYPE=sqlite

# ML Model Configuration
PREDICTION_DEFAULT_MODELS=["SARIMA", "LSTM", "Prophet", "XGBoost", "MovingAverage"]
PREDICTION_ENSEMBLE_ENABLED=true
PREDICTION_MAX_FORECAST_PERIODS=12
PREDICTION_DEFAULT_FREQUENCY=MS

# Performance Settings
PREDICTION_MAX_WORKERS=4
PREDICTION_REQUEST_TIMEOUT=300
PREDICTION_MAX_CONCURRENT_REQUESTS=10
EOF
```

#### 5. Run the Service

**Option A: Using the Start Script**

```bash
# gRPC mode
./start.sh --mode grpc --port 50051

# HTTP mode
./start.sh --mode http --port 8000

# Debug mode
./start.sh --mode http --port 8000 --log-level DEBUG
```

**Option B: Using Make Commands**

```bash
# gRPC mode
make run-grpc

# HTTP mode
make run-http

# Debug mode
make run-debug
```

**Option C: Direct Python Execution**

```bash
# gRPC mode
python -m src.server --mode grpc --host 0.0.0.0 --port 50051

# HTTP mode
python -m src.server --mode http --host 0.0.0.0 --port 8000
```

---

## Database Setup

### PostgreSQL Setup

```bash
# Install PostgreSQL (Ubuntu/Debian)
sudo apt-get install postgresql postgresql-contrib

# Create database and user
sudo -u postgres psql
CREATE DATABASE kdapt_db;
CREATE USER kdapt_user WITH PASSWORD 'your_password';
GRANT ALL PRIVILEGES ON DATABASE kdapt_db TO kdapt_user;
\q

# Update .env with connection string
PREDICTION_DATABASE_URL=postgresql://kdapt_user:your_password@localhost:5432/kdapt_db
```

### MySQL Setup

```bash
# Install MySQL (Ubuntu/Debian)
sudo apt-get install mysql-server

# Create database and user
sudo mysql
CREATE DATABASE kdapt_db;
CREATE USER 'kdapt_user'@'localhost' IDENTIFIED BY 'your_password';
GRANT ALL PRIVILEGES ON kdapt_db.* TO 'kdapt_user'@'localhost';
FLUSH PRIVILEGES;
EXIT;

# Update .env with connection string
PREDICTION_DATABASE_URL=mysql://kdapt_user:your_password@localhost:3306/kdapt_db
```

### SQLite Setup (For Testing)

```bash
# Create data directory
mkdir -p data

# SQLite will create the database automatically
# Update .env with connection string
PREDICTION_DATABASE_URL=sqlite:///./data/kdapt.db
```

---

## Service Verification

### 1. Health Check

```bash
# For HTTP mode
curl http://localhost:8000/health

# Expected response:
{
  "status": "healthy",
  "version": "1.0.0",
  "timestamp": "2024-01-01T12:00:00Z",
  "database": "connected",
  "models": ["SARIMA", "LSTM", "Prophet", "XGBoost", "MovingAverage"]
}
```

### 2. Available Models

```bash
curl http://localhost:8000/models

# Expected response:
{
  "models": [
    {
      "name": "SARIMA",
      "description": "Seasonal AutoRegressive Integrated Moving Average",
      "supported_frequencies": ["D", "W", "M", "Q", "Y"]
    },
    ...
  ]
}
```

### 3. Test Prediction

```bash
curl -X POST http://localhost:8000/forecast-from-data \
  -H "Content-Type: application/json" \
  -d '{
    "data": {
      "points": [
        {"date": "2024-01-01", "value": 100.0},
        {"date": "2024-02-01", "value": 120.0},
        {"date": "2024-03-01", "value": 110.0}
      ],
      "date_column": "date",
      "target_column": "value"
    },
    "periods": 3,
    "frequency": "MS"
  }'
```

### 4. gRPC Testing (Requires grpcurl)

```bash
# Install grpcurl
go install github.com/fullstorydev/grpcurl/cmd/grpcurl@latest

# List available services
grpcurl -plaintext localhost:50051 list

# Health check
grpcurl -plaintext localhost:50051 prediction.PredictionService/HealthCheck

# Get available models
grpcurl -plaintext localhost:50051 prediction.PredictionService/GetAvailableModels
```

---

## Running Tests

```bash
# Install test dependencies
pip install pytest pytest-asyncio pytest-cov

# Run all tests
make test

# Run with coverage
make test-coverage

# Run specific test
pytest tests/test_prediction_service.py -v
```

---

## Monitoring and Logging

### 1. View Logs

```bash
# For Docker
docker logs kdapt-prediction

# For local installation
tail -f logs/prediction-service.log

# Using make command
make logs
```

### 2. Service Status

```bash
# Check service status
make status

# Check health endpoint
make health
```

### 3. Prometheus Metrics (If Enabled)

```bash
# View metrics
curl http://localhost:8000/metrics
```

---

## Troubleshooting

### Common Issues

#### 1. Port Already in Use

```bash
# Check what's using the port
lsof -i :50051
lsof -i :8000

# Kill the process or use different port
./start.sh --mode grpc --port 50052
```

#### 2. Database Connection Failed

```bash
# Test database connection
python -c "
from sqlalchemy import create_engine
engine = create_engine('your_database_url')
connection = engine.connect()
print('Database connection successful')
connection.close()
"
```

#### 3. Missing Dependencies

```bash
# Reinstall dependencies
pip install -r requirements.txt --force-reinstall

# Check for missing system dependencies (Linux)
sudo apt-get install build-essential python3-dev
```

#### 4. Permission Denied

```bash
# Make start script executable
chmod +x start.sh

# Check file permissions
ls -la start.sh
```

### Debug Mode

```bash
# Enable debug logging
export PREDICTION_DEBUG=true
export PREDICTION_LOG_LEVEL=DEBUG

# Run in debug mode
./start.sh --mode http --log-level DEBUG
```

---

## Security Considerations

### 1. Production Deployment

- Use environment variables instead of .env files
- Set up proper database authentication
- Use HTTPS/TLS for production
- Implement rate limiting
- Set up monitoring and alerting

### 2. Network Security

```bash
# Bind to localhost only for local development
PREDICTION_GRPC_HOST=127.0.0.1
PREDICTION_FASTAPI_HOST=127.0.0.1

# Use firewall rules to restrict access
sudo ufw allow from 192.168.1.0/24 to any port 50051
```

---

## Integration Examples

### 1. Python Client

```python
import grpc
from src.prediction_pb2 import *
from src.prediction_pb2_grpc import *

# Create gRPC channel
channel = grpc.insecure_channel('localhost:50051')
stub = PredictionServiceStub(channel)

# Health check
response = stub.HealthCheck(HealthCheckRequest())
print(f"Service status: {response.status}")

# Get available models
models = stub.GetAvailableModels(GetAvailableModelsRequest())
for model in models.models:
    print(f"Model: {model.name}")
```

### 2. REST API Client

```python
import requests

# Health check
response = requests.get('http://localhost:8000/health')
print(response.json())

# Generate forecast
forecast_data = {
    "data": {
        "points": [
            {"date": "2024-01-01", "value": 100.0},
            {"date": "2024-02-01", "value": 120.0}
        ],
        "date_column": "date",
        "target_column": "value"
    },
    "periods": 3,
    "frequency": "MS"
}

response = requests.post(
    'http://localhost:8000/forecast-from-data',
    json=forecast_data
)
print(response.json())
```

---

## Performance Tuning

### 1. Resource Allocation

```env
# Increase worker threads for better concurrency
PREDICTION_MAX_WORKERS=8

# Adjust timeout for long-running predictions
PREDICTION_REQUEST_TIMEOUT=600

# Limit concurrent requests to prevent overload
PREDICTION_MAX_CONCURRENT_REQUESTS=20
```

### 2. Model Optimization

```env
# Use fewer models for faster predictions
PREDICTION_DEFAULT_MODELS=["SARIMA", "Prophet"]

# Disable ensemble for speed
PREDICTION_ENSEMBLE_ENABLED=false

# Enable caching for repeated requests
PREDICTION_CACHE_ENABLED=true
PREDICTION_CACHE_TTL=7200
```

---

## Support

For issues and questions:

- Check the logs for detailed error information
- Review this troubleshooting section
- Create an issue in the project repository
- Consult the main README.md for additional information
