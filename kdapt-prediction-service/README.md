# KDAPT Prediction Service

A comprehensive gRPC-based microservice for machine learning forecasting and predictions, designed to work seamlessly with the KDAPT AI ecosystem.

## Overview

The KDAPT Prediction Service provides advanced time series forecasting capabilities using multiple ML models including SARIMA, LSTM, Prophet, XGBoost, and ensemble methods. It offers both gRPC and HTTP APIs for maximum flexibility and can analyze natural language queries to automatically generate forecasts.

## Features

- **Multiple ML Models**: SARIMA, LSTM, Prophet, XGBoost, Moving Average, and Ensemble
- **Natural Language Processing**: Analyze plain English queries to extract forecasting parameters
- **Real-time Streaming**: gRPC streaming for real-time prediction updates
- **Database Integration**: Connect to PostgreSQL, MySQL, SQLite, and other databases
- **Docker Support**: Containerized deployment with Docker Compose integration
- **GraphQL Integration**: Seamless integration with KDAPT UI through GraphQL APIs
- **Comprehensive APIs**: Both gRPC and HTTP endpoints for maximum compatibility

## Architecture

```
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│   KDAPT UI      │    │  Prediction      │    │   Database      │
│   (GraphQL)     │◄───┤  Service         │◄───┤   (PostgreSQL)  │
│                 │    │  (gRPC + HTTP)   │    │                 │
└─────────────────┘    └──────────────────┘    └─────────────────┘
                               │
                       ┌───────▼───────┐
                       │  ML Models    │
                       │ - SARIMA      │
                       │ - LSTM        │
                       │ - Prophet     │
                       │ - XGBoost     │
                       │ - Ensemble    │
                       └───────────────┘
```

## Quick Start

### Docker Deployment (Recommended)

1. **Using Docker Compose** (from the main project directory):

   ```bash
   cd docker
   docker-compose up kdapt-prediction-service
   ```

2. **Access the service**:
   - gRPC: `localhost:50051`
   - HTTP API: `http://localhost:8000`
   - Health Check: `http://localhost:8000/health`

### Manual Setup

1. **Prerequisites**:

   ```bash
   python 3.11+
   pip install -r requirements.txt
   ```

2. **Environment Configuration**:

   ```bash
   cp .env.example .env
   # Edit .env with your database connection and other settings
   ```

3. **Run the service**:

   ```bash
   # gRPC mode
   python -m src.server --mode grpc --port 50051

   # HTTP mode (for testing)
   python -m src.server --mode http --port 8000
   ```

## API Reference

### HTTP Endpoints

#### Health Check

```http
GET /health
```

#### Get Available Models

```http
GET /models
```

#### Analyze Query

```http
POST /analyze
Content-Type: application/json

{
  "query": "Predict sales for next 3 months",
  "database_schema": "{...}" // optional
}
```

#### Generate Forecast

```http
POST /forecast
Content-Type: application/json

{
  "query": "Predict sales for customer ABC for next 3 months",
  "periods": 3,
  "frequency": "MS",
  "models": ["SARIMA", "Prophet", "XGBoost"]
}
```

#### Generate Forecast from Data

```http
POST /forecast-from-data
Content-Type: application/json

{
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
```

### GraphQL Integration

The service integrates with KDAPT UI through GraphQL resolvers:

```graphql
# Query available models
query {
  availableModels {
    name
    description
    supportedFrequencies
    parameters
  }
}

# Generate forecast
mutation {
  generateForecast(data: { query: "Predict sales for next 3 months", periods: 3, frequency: "MS" }) {
    requestId
    predictions {
      modelName
      values
      dates
      confidenceScore
    }
    ensemble {
      modelName
      values
      dates
    }
    status
  }
}
```

## Configuration

### Environment Variables

| Variable                    | Default                                    | Description                |
| --------------------------- | ------------------------------------------ | -------------------------- |
| `PREDICTION_GRPC_HOST`      | `0.0.0.0`                                  | gRPC server host           |
| `PREDICTION_GRPC_PORT`      | `50051`                                    | gRPC server port           |
| `PREDICTION_FASTAPI_HOST`   | `0.0.0.0`                                  | HTTP server host           |
| `PREDICTION_FASTAPI_PORT`   | `8000`                                     | HTTP server port           |
| `PREDICTION_DATABASE_URL`   | -                                          | Database connection string |
| `PREDICTION_DATABASE_TYPE`  | `postgresql`                               | Database type              |
| `PREDICTION_DEFAULT_MODELS` | `["SARIMA", "LSTM", "Prophet", "XGBoost"]` | Default models to use      |
| `PREDICTION_LOG_LEVEL`      | `INFO`                                     | Logging level              |
| `PREDICTION_MAX_WORKERS`    | `4`                                        | Maximum worker threads     |

### Model Configuration

#### SARIMA

- **Parameters**: `order=(1,1,1)`, `seasonal_order=(1,1,1,12)`
- **Best for**: Seasonal time series with trends
- **Supported frequencies**: Daily, Weekly, Monthly, Quarterly, Yearly

#### LSTM

- **Parameters**: `lookback_window=3`, `epochs=100`
- **Best for**: Complex non-linear patterns
- **Supported frequencies**: Daily, Weekly, Monthly

#### Prophet

- **Parameters**: `yearly_seasonality=True`
- **Best for**: Business time series with holidays/events
- **Supported frequencies**: Daily, Weekly, Monthly

#### XGBoost

- **Parameters**: `n_lags=3`, `n_estimators=100`
- **Best for**: Feature-rich datasets
- **Supported frequencies**: Daily, Weekly, Monthly

#### Moving Average

- **Parameters**: `window=3`, `method=ewma`
- **Best for**: Simple baseline forecasts
- **Supported frequencies**: All

## Natural Language Query Examples

The service can understand various natural language queries:

```
"Predict sales for next 3 months"
"Forecast revenue for customer ABC for next quarter"
"Estimate inventory levels for product XYZ for next 6 weeks"
"What will be the sales trend for top 5 customers next year?"
```

## Database Integration

### Supported Databases

- PostgreSQL
- MySQL
- SQLite
- DuckDB (partial support)

### Connection Examples

```python
# PostgreSQL
PREDICTION_DATABASE_URL=postgresql://user:password@host:port/database

# MySQL
PREDICTION_DATABASE_URL=mysql://user:password@host:port/database

# SQLite
PREDICTION_DATABASE_URL=sqlite:///path/to/database.db
```

## Development

### Project Structure

```
kdapt-prediction-service/
├── src/
│   ├── models/          # ML forecasting models
│   ├── services/        # Business logic services
│   ├── server.py        # Main server implementation
│   ├── config.py        # Configuration management
│   └── logger.py        # Logging setup
├── proto/               # Protocol buffer definitions
├── tests/               # Unit and integration tests
├── docker/              # Docker configuration
├── requirements.txt     # Python dependencies
└── README.md           # This file
```

### Running Tests

```bash
# Install test dependencies
pip install pytest pytest-asyncio

# Run tests
pytest tests/

# Run with coverage
pytest --cov=src tests/
```

### Adding New Models

1. Create a new forecaster class inheriting from `BaseForecaster`
2. Implement `fit()` and `predict()` methods
3. Add the model to the `create_forecasters()` function
4. Update model information in the `GetAvailableModels` endpoint

## Monitoring and Logging

### Health Monitoring

The service provides comprehensive health checks:

```bash
curl http://localhost:8000/health
```

Response includes:

- Service status
- Database connectivity
- Active requests count
- System metrics

### Logging

Structured logging with configurable levels:

```python
# Log levels: DEBUG, INFO, WARNING, ERROR, CRITICAL
PREDICTION_LOG_LEVEL=INFO

# Log format (using loguru)
PREDICTION_LOG_FORMAT="{time} | {level} | {module} | {message}"
```

## Performance Considerations

### Optimization Tips

1. **Model Selection**: Choose appropriate models based on data characteristics
2. **Batch Processing**: Use batch APIs for multiple forecasts
3. **Caching**: Enable caching for repeated requests
4. **Resource Limits**: Configure worker limits based on available resources

### Scaling

- **Horizontal Scaling**: Deploy multiple service instances behind a load balancer
- **Database Optimization**: Use connection pooling and query optimization
- **Model Caching**: Cache trained models to avoid retraining

## Troubleshooting

### Common Issues

1. **Connection Refused**

   ```
   Error: Connection refused to prediction service
   Solution: Check if service is running and ports are accessible
   ```

2. **Model Training Failures**

   ```
   Error: LSTM model fitting failed
   Solution: Check data quality and size requirements
   ```

3. **Database Connection Issues**
   ```
   Error: Database connection failed
   Solution: Verify connection string and database accessibility
   ```

### Debug Mode

Enable debug mode for detailed logging:

```bash
PREDICTION_DEBUG=true
PREDICTION_LOG_LEVEL=DEBUG
```

## Integration with KDAPT UI

The prediction service integrates seamlessly with KDAPT UI:

1. **Automatic Discovery**: Service is automatically discovered through Docker Compose
2. **GraphQL APIs**: All functionality exposed through GraphQL resolvers
3. **Real-time Updates**: Streaming predictions for responsive UI
4. **Error Handling**: Comprehensive error reporting and handling

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests for new functionality
5. Submit a pull request

## License

This project is part of the KDAPT AI ecosystem and follows the same licensing terms.

## Support

For issues and questions:

- Create an issue in the main KDAPT AI repository
- Check the troubleshooting section above
- Review logs for detailed error information

## Build Status

✅ **CI/CD Integration**: This service is configured for automated builds and deployments.
