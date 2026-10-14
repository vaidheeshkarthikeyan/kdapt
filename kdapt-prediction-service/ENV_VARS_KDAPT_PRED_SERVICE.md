# KDAPT Prediction Service Environment Variables

This document outlines proposed new environment variables for the KDAPT Prediction Service (with suggested defaults, usage locations, and priority), along with the existing variables currently referenced in the service codebase.

## Proposed New Variables

These variables are not currently implemented in the application but are recommended for configurability, security, and operability. The 'Used In' column indicates where they would be wired in. The 'Priority' column suggests rollout priority (High/Medium/Low).

| Variable                          | Default         | Description                                                  | Used In                               | Priority |
| --------------------------------- | --------------- | ------------------------------------------------------------ | ------------------------------------- | -------- |
| `PREDICTION_ALLOWED_ORIGINS`      | `*`             | CORS allowed origins (comma-separated) for HTTP API          | `src/server` (FastAPI app middleware) | High     |
| `PREDICTION_REQUEST_TIMEOUT`      | `300`           | Global request timeout in seconds for long-running forecasts | `src/server`, `src/services/*`        | Medium   |
| `PREDICTION_MAX_CONCURRENT_JOBS`  | `10`            | Max concurrent forecast jobs to prevent overload             | `src/server`, job queue/executor      | Medium   |
| `PREDICTION_MODEL_CACHE_DIR`      | `./model_cache` | Directory for caching models/artifacts                       | `src/services/models/*`               | Low      |
| `PREDICTION_ENABLE_SARIMA`        | `true`          | Feature toggle to enable/disable SARIMA                      | `src/services/models/sarima_*`        | Low      |
| `PREDICTION_ENABLE_LSTM`          | `true`          | Feature toggle to enable/disable LSTM                        | `src/services/models/lstm_*`          | Low      |
| `PREDICTION_ENABLE_PROPHET`       | `true`          | Feature toggle to enable/disable Prophet                     | `src/services/models/prophet_*`       | Low      |
| `PREDICTION_ENABLE_XGBOOST`       | `true`          | Feature toggle to enable/disable XGBoost                     | `src/services/models/xgboost_*`       | Low      |
| `PREDICTION_DEFAULT_FREQUENCY`    | `MS`            | Default forecast frequency when not provided                 | `src/services/prediction_service.py`  | Medium   |
| `PREDICTION_DEFAULT_PERIODS`      | `3`             | Default periods to forecast when not provided                | `src/services/prediction_service.py`  | Medium   |
| `PREDICTION_LOG_JSON`             | `false`         | Output logs in JSON format for ingestion                     | logging config (`src/server`)         | Low      |
| `PREDICTION_HEALTHCHECK_INTERVAL` | `30`            | Seconds between background health checks                     | `src/server`                          | Low      |
| `PREDICTION_ENABLE_TELEMETRY`     | `false`         | Enable anonymous telemetry for usage metrics                 | `src/server`                          | Low      |

## Existing Variables

These variables are already referenced in the current codebase and/or startup scripts.

| Variable                          | Default                                                 | Description                                       | Used In                                                     |
| --------------------------------- | ------------------------------------------------------- | ------------------------------------------------- | ----------------------------------------------------------- |
| `PREDICTION_VERSION`              | `1.0.0`                                                 | Service version string                            | `STANDALONE_SETUP.md`, runtime config                       |
| `PREDICTION_DEBUG`                | `false`                                                 | Enable debug mode                                 | `STANDALONE_SETUP.md`, `src/server`                         |
| `PREDICTION_LOG_LEVEL`            | `INFO`                                                  | Log level (DEBUG, INFO, WARNING, ERROR)           | `start.sh`, `STANDALONE_SETUP.md`, `src/server`             |
| `PREDICTION_GRPC_HOST`            | `0.0.0.0`                                               | gRPC server host                                  | `start.sh`, `STANDALONE_SETUP.md`, `src/server`             |
| `PREDICTION_GRPC_PORT`            | `50051`                                                 | gRPC server port                                  | `start.sh`, `STANDALONE_SETUP.md`, `src/server`             |
| `PREDICTION_FASTAPI_HOST`         | `0.0.0.0`                                               | HTTP server host                                  | `start.sh`, `STANDALONE_SETUP.md`, `src/server`             |
| `PREDICTION_FASTAPI_PORT`         | `8000`                                                  | HTTP server port                                  | `start.sh`, `STANDALONE_SETUP.md`, `src/server`             |
| `PREDICTION_DATABASE_URL`         | -                                                       | Database connection URL (postgresql/mysql/sqlite) | `STANDALONE_SETUP.md`, `src/services/database.py`           |
| `PREDICTION_DATABASE_TYPE`        | `sqlite`                                                | Database type: `postgresql`, `mysql`, or `sqlite` | `STANDALONE_SETUP.md`, `src/services/database.py`           |
| `PREDICTION_DEFAULT_MODELS`       | `["SARIMA","LSTM","Prophet","XGBoost","MovingAverage"]` | Default active models                             | `STANDALONE_SETUP.md`, `src/services/prediction_service.py` |
| `PREDICTION_ENSEMBLE_ENABLED`     | `true`                                                  | Enable ensemble predictions                       | `STANDALONE_SETUP.md`, `src/services/prediction_service.py` |
| `PREDICTION_MAX_FORECAST_PERIODS` | `12`                                                    | Upper bound for forecast horizon                  | `STANDALONE_SETUP.md`, `src/services/prediction_service.py` |

Notes:

- `start.sh` sets sensible defaults and exports host/port/log level before launching `python -m src.server`.
- The service supports both gRPC and HTTP (FastAPI) modes; ports default to 50051 (gRPC) and 8000 (HTTP).
- Refer to `STANDALONE_SETUP.md` for Docker and bare-metal examples using `.env`.
