# KDAPT Prediction Service - API Endpoints Documentation

## Overview

The KDAPT Prediction Service provides a unified HTTP API for time series forecasting, session management, data processing, and intelligent question analysis. This service replaces the previous FastAPI implementation with a streamlined custom HTTP server.

**Base URL**: `http://localhost:8001` (Docker: `http://kdapt-prediction-service:8001`)

## Quick Reference Table

| Method   | Endpoint                       | Purpose                                    |
| -------- | ------------------------------ | ------------------------------------------ |
| GET      | `/health`                      | Service health check and endpoint overview |
| GET      | `/api/sessions`                | List all sessions with pagination          |
| GET      | `/api/sessions/{id}`           | Get session details                        |
| GET      | `/api/sessions/{id}/data`      | Get session data                           |
| POST     | `/api/sessions`                | Create new session                         |
| PUT      | `/api/sessions/{id}`           | Update session                             |
| DELETE   | `/api/sessions/{id}`           | Delete session                             |
| GET/POST | `/api/sessions/test`           | Test session manager                       |
| GET      | `/api/questions`               | Get all questions (original + ready)       |
| GET      | `/api/questions/ready`         | Get prediction-ready questions             |
| GET      | `/api/questions/original`      | Get original Wren-AI questions             |
| GET      | `/api/questions/{id}`          | Get specific question details              |
| POST     | `/api/questions/analyze`       | Trigger question analysis                  |
| POST     | `/api/questions/{id}/predict`  | Create prediction from question            |
| POST     | `/api/upload`                  | Upload CSV/JSON/Excel files                |
| POST     | `/api/upload/validate`         | Validate file before upload                |
| GET      | `/api/data/{session_id}`       | Preview uploaded data                      |
| GET      | `/api/predictions`             | List all predictions with status           |
| GET      | `/api/predictions/{id}`        | Get prediction results                     |
| GET      | `/api/predictions/{id}/status` | Get prediction progress                    |
| POST     | `/api/predictions`             | Create prediction job                      |
| POST     | `/api/predictions/{id}/run`    | Execute prediction                         |
| GET      | `/api/webhooks`                | List registered webhooks                   |
| GET      | `/api/webhooks/{id}`           | Get webhook details                        |
| POST     | `/api/webhooks`                | Register webhook                           |
| DELETE   | `/api/webhooks/{id}`           | Unregister webhook                         |
| GET      | `/api/analysis/{session_id}`   | Get session analysis                       |
| GET      | `/api/intelligence/monitor`    | Monitor Wren questions                     |
| GET      | `/api/intelligence/sync`       | Get sync status                            |
| POST     | `/api/intelligence/sync`       | Trigger sync                               |

## Health & Status

### Health Check

- **GET** `/health`
- **Purpose**: Check service health and get overview of all available endpoints
- **Response**: Service status, database connectivity, session count, and complete endpoint listing

## Sessions Management

Sessions are containers for data uploads, analysis, and prediction workflows.

### List Sessions

- **GET** `/api/sessions`
- **Purpose**: Retrieve paginated list of all sessions with optional filtering
- **Query Parameters**: `limit`, `offset`, `session_type`, `search`

### Get Session Details

- **GET** `/api/sessions/{id}`
- **Purpose**: Get detailed information about a specific session
- **Returns**: Session metadata, timestamps, configuration, and status

### Get Session Data

- **GET** `/api/sessions/{id}/data`
- **Purpose**: Retrieve the actual data stored in a session
- **Returns**: Raw data rows, column information, and data statistics

### Create Session

- **POST** `/api/sessions`
- **Purpose**: Create a new session for data processing or manual workflows
- **Body**: `{"session_name": "string", "session_type": "string", "data_info": {}}`

### Update Session

- **PUT** `/api/sessions/{id}`
- **Purpose**: Update session metadata, configuration, or status
- **Body**: JSON object with fields to update

### Delete Session

- **DELETE** `/api/sessions/{id}`
- **Purpose**: Permanently remove a session and its associated data

### Test Session Manager

- **GET/POST** `/api/sessions/test`
- **Purpose**: Create a test session to verify session management functionality

## Questions & Intelligence

The Questions API handles integration with Wren-AI and intelligent question processing.

### Get All Questions

- **GET** `/api/questions`
- **Purpose**: Retrieve both original Wren questions and processed prediction-ready questions
- **Query Parameters**: `limit`, `search`

### Get Ready Questions

- **GET** `/api/questions/ready`
- **Purpose**: Get questions that have been analyzed and prepared for prediction
- **Returns**: Questions with extracted data context and prediction suggestions

### Get Original Questions

- **GET** `/api/questions/original`
- **Purpose**: Fetch original questions from Wren-AI database
- **Returns**: Raw questions from `asking_task` and `thread_response` tables

### Get Question by ID

- **GET** `/api/questions/{id}`
- **Purpose**: Retrieve detailed information about a specific question
- **Returns**: Question text, SQL, response data, and analysis results

### Analyze Questions

- **POST** `/api/questions/analyze`
- **Purpose**: Trigger background analysis of Wren questions for prediction readiness
- **Returns**: Job ID and status for tracking the analysis process

### Create Prediction from Question

- **POST** `/api/questions/{id}/predict`
- **Purpose**: Generate predictions based on a specific question's data context
- **Body**: Prediction configuration (models, periods, frequency)

## Data Upload & Processing

Handle file uploads and data ingestion for analysis and prediction.

### Upload File

- **POST** `/api/upload`
- **Purpose**: Upload CSV, JSON, or Excel files for session-based analysis
- **Content-Type**: `multipart/form-data`
- **Supports**: CSV, JSON, Excel (XLSX/XLS) file formats

### Validate Upload

- **POST** `/api/upload/validate`
- **Purpose**: Pre-validate file format and structure before processing
- **Returns**: Validation status and format compatibility information

### Get Data Preview

- **GET** `/api/data/{session_id}`
- **Purpose**: Preview uploaded data with pagination support
- **Query Parameters**: `limit`, `offset`

## Predictions & Forecasting

Core machine learning prediction capabilities with multiple model support.

### List Predictions

- **GET** `/api/predictions`
- **Purpose**: Get all prediction jobs with real-time status updates
- **Query Parameters**: `limit`, `offset`, `session_id`, `status`

### Get Prediction Results

- **GET** `/api/predictions/{session_id}`
- **Purpose**: Retrieve complete prediction results including model outputs and metrics
- **Returns**: Results from multiple models (SARIMA, Prophet, LSTM, XGBoost) and ensemble

### Get Prediction Status

- **GET** `/api/predictions/{session_id}/status`
- **Purpose**: Check real-time progress and status of a running prediction
- **Returns**: Status, progress percentage, timing information

### Create Prediction Job

- **POST** `/api/predictions`
- **Purpose**: Create a new prediction job with specified configuration
- **Body**: `{"session_id": "string", "target_column": "string", "date_column": "string", "periods": 30, "frequency": "daily", "models": ["sarima", "prophet"]}`

### Run Prediction

- **POST** `/api/predictions/{session_id}/run`
- **Purpose**: Execute a created prediction job with ML models
- **Process**: Loads data, applies ML algorithms, generates ensemble forecasts

## Webhooks & Notifications

Event-driven notifications for prediction lifecycle and system events.

### List Webhooks

- **GET** `/api/webhooks`
- **Purpose**: Get all registered webhooks with delivery statistics
- **Query Parameters**: `limit`, `offset`, `status`

### Get Webhook Details

- **GET** `/api/webhooks/{webhook_id}`
- **Purpose**: Retrieve configuration and delivery history for a specific webhook

### Register Webhook

- **POST** `/api/webhooks`
- **Purpose**: Register a webhook URL for receiving prediction events
- **Body**: `{"url": "string", "events": ["prediction_created", "prediction_completed"], "secret": "string"}`

### Unregister Webhook

- **DELETE** `/api/webhooks/{webhook_id}`
- **Purpose**: Remove a webhook registration and stop event notifications

## Analysis & Insights

Data analysis and insights generation capabilities.

### Get Session Analysis

- **GET** `/api/analysis/{session_id}`
- **Purpose**: Generate comprehensive analysis of session data
- **Returns**: Statistical summaries, data quality metrics, prediction recommendations

## Intelligence & Monitoring

Advanced monitoring and synchronization with Wren-AI systems.

### Monitor Wren Questions

- **GET** `/api/intelligence/monitor`
- **Purpose**: Monitor for new questions from Wren-AI in real-time
- **Returns**: New question count and monitoring status

### Get Sync Status

- **GET** `/api/intelligence/sync`
- **Purpose**: Check synchronization status between KDAPT and Wren-AI
- **Returns**: Last sync timestamp, sync status, and statistics

### Trigger Manual Sync

- **POST** `/api/intelligence/sync`
- **Purpose**: Manually trigger synchronization with Wren-AI database
- **Returns**: Sync job ID and status

## Supported Data Formats

- **CSV**: Comma-separated values with header row
- **JSON**: Array of objects or single object
- **Excel**: XLSX and XLS formats (first sheet only)

## Supported ML Models

- **SARIMA**: Seasonal Auto-Regressive Integrated Moving Average
- **Prophet**: Facebook's time series forecasting tool
- **LSTM**: Long Short-Term Memory neural networks
- **XGBoost**: Extreme Gradient Boosting for time series
- **Ensemble**: Combined predictions from multiple models

## Webhook Events

- `prediction_created`: New prediction job created
- `prediction_started`: Prediction execution began
- `prediction_completed`: Prediction finished successfully
- `prediction_failed`: Prediction failed with error
- `session_created`: New session created
- `upload_completed`: File upload processed
- `analysis_completed`: Question analysis finished

## Response Format

All endpoints return JSON responses with consistent structure:

```json
{
  "success": true,
  "data": {},
  "message": "Operation completed successfully",
  "timestamp": "2025-11-17T09:31:27.000Z"
}
```

Error responses include:

```json
{
  "success": false,
  "error": "Error message",
  "status_code": 400
}
```

## Authentication

Currently, the service operates without authentication in development mode. Production deployments should implement JWT or API key authentication.

## Rate Limiting

No rate limiting is currently implemented. Consider adding rate limiting for production use.

---

**Server Architecture**: Custom HTTP server using Python's built-in `HTTPServer`
**Database**: PostgreSQL with async connection pooling
**ML Backend**: TensorFlow, scikit-learn, Prophet, XGBoost, statsmodels
**File Processing**: pandas, openpyxl for Excel support
