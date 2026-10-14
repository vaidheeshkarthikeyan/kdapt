# 🐳 Docker Setup for KDAPT Prediction UI

## Quick Start

### 1. Start the Prediction UI Service

```bash
cd docker
docker-compose -f docker-compose.dev.yaml up kdapt-prediction-ui
```

### 2. Access the Application

- **UI**: http://localhost:3002
- **API Docs**: http://localhost:3002/docs
- **Health Check**: http://localhost:3002/health

### 3. Port Configuration

- **3002**: KDAPT Prediction UI (configurable via `KDAPT_UI_PORT` in .env)
- **3000**: Wren UI (existing)
- **3001**: KDAPT Login (existing)

## Available Services

### Full Ecosystem

```bash
# Start everything including KDAPT Prediction UI
docker-compose -f docker-compose.dev.yaml up

# Or start specific services
docker-compose -f docker-compose.dev.yaml up postgres-kdapt kdapt-prediction-ui
```

### Just the Prediction UI

```bash
# Minimal setup - just prediction service + database
docker-compose -f docker-compose.dev.yaml up postgres-kdapt kdapt-prediction-ui
```

## Service Details

### kdapt-prediction-ui

- **Purpose**: Full-stack prediction analytics platform
- **Includes**: React UI + FastAPI backend + ML models
- **Port**: 3002 (host) → 8001 (container)
- **Dependencies**: postgres-kdapt
- **Build**: Multi-stage (Node.js build → Python runtime)

### kdapt-prediction-service (existing)

- **Purpose**: API-only prediction service
- **Port**: 8001 (host) → 8001 (container)
- **Use**: For integration with other services

## Environment Variables

```bash
# In docker/.env
KDAPT_UI_PORT=3002                    # Change if port conflicts
PREDICTION_LOG_LEVEL=INFO             # DEBUG, INFO, WARNING, ERROR
PREDICTION_DEBUG=false                # Set to true for development
```

## Troubleshooting

### UI Not Loading

1. Check if React build exists: `ls kdapt-prediction-service/ui/build/`
2. Rebuild if missing: `cd kdapt-prediction-service/ui && npm run build`
3. Check container logs: `docker logs wrenai-kdapt-prediction-ui-1`

### Port Conflicts

```bash
# Change port in docker/.env
KDAPT_UI_PORT=3003  # Or any available port

# Then restart
docker-compose -f docker-compose.dev.yaml down kdapt-prediction-ui
docker-compose -f docker-compose.dev.yaml up kdapt-prediction-ui
```

### Database Connection Issues

```bash
# Check postgres is running
docker-compose -f docker-compose.dev.yaml ps postgres-kdapt

# Check database exists
docker-compose -f docker-compose.dev.yaml exec postgres-kdapt psql -U wrenai -d kdapt -c "SELECT 1"
```

## Development Workflow

### 1. UI Development

```bash
# For active UI development, use local dev server
cd kdapt-prediction-service/ui
npm start  # Runs on http://localhost:3000 with hot reload

# Backend API will proxy to container on :3002
```

### 2. Building and Testing

```bash
# Build UI
cd kdapt-prediction-service/ui
npm run build

# Rebuild container
docker-compose -f docker-compose.dev.yaml build kdapt-prediction-ui

# Test
docker-compose -f docker-compose.dev.yaml up kdapt-prediction-ui
```

## File Upload Testing

### Sample Data

Create `test_data.csv`:

```csv
date,sales,customers,revenue
2024-01-01,1000,45,15000
2024-02-01,1200,52,18000
2024-03-01,1100,48,16500
2024-04-01,1300,58,19500
2024-05-01,1400,61,21000
2024-06-01,1250,55,18750
```

### Test Flow

1. Upload file via UI at http://localhost:3002
2. Check data analysis and insights
3. Navigate through preview screens
4. Verify API responses at http://localhost:3002/docs
