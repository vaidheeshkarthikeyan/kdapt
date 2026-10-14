#!/bin/bash

# KDAPT Prediction Service Startup Script

set -e

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Default values
MODE="http"
PORT=""
HOST="0.0.0.0"
LOG_LEVEL="INFO"

# Function to print colored output
print_status() {
    echo -e "${GREEN}[INFO]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Function to show usage
show_usage() {
    echo "Usage: $0 [OPTIONS]"
    echo ""
    echo "Options:"
    echo "  -m, --mode MODE     Server mode: 'grpc' or 'http' (default: http)"
    echo "  -p, --port PORT     Server port (default: 50051 for gRPC, 8000 for HTTP)"
    echo "  -h, --host HOST     Server host (default: 0.0.0.0)"
    echo "  -l, --log-level     Log level (default: INFO)"
    echo "  --help              Show this help message"
    echo ""
    echo "Examples:"
    echo "  $0 --mode grpc --port 50051"
    echo "  $0 --mode http --port 8000"
    echo "  $0 --mode http --log-level DEBUG"
}

# Parse command line arguments
while [[ $# -gt 0 ]]; do
    case $1 in
        -m|--mode)
            MODE="$2"
            shift 2
            ;;
        -p|--port)
            PORT="$2"
            shift 2
            ;;
        -h|--host)
            HOST="$2"
            shift 2
            ;;
        -l|--log-level)
            LOG_LEVEL="$2"
            shift 2
            ;;
        --help)
            show_usage
            exit 0
            ;;
        *)
            print_error "Unknown option: $1"
            show_usage
            exit 1
            ;;
    esac
done

# Validate mode
if [[ "$MODE" != "grpc" && "$MODE" != "http" ]]; then
    print_error "Invalid mode: $MODE. Must be 'grpc' or 'http'"
    exit 1
fi

# Set default port based on mode
if [[ -z "$PORT" ]]; then
    if [[ "$MODE" == "grpc" ]]; then
        PORT="50051"
    else
        PORT="8000"
    fi
fi

print_status "Starting KDAPT Prediction Service..."
print_status "Mode: $MODE"
print_status "Host: $HOST"
print_status "Port: $PORT"
print_status "Log Level: $LOG_LEVEL"

# Check if Python is available
if ! command -v python3 &> /dev/null; then
    print_error "Python 3 is not installed or not in PATH"
    exit 1
fi

# Check if required dependencies are installed
print_status "Checking dependencies..."
python3 -c "import fastapi, uvicorn, pandas, numpy, scikit_learn" 2>/dev/null || {
    print_error "Required dependencies are not installed"
    print_status "Please run: pip install -r requirements.txt"
    exit 1
}

# Set environment variables
export PREDICTION_GRPC_HOST="$HOST"
export PREDICTION_FASTAPI_HOST="$HOST"
export PREDICTION_LOG_LEVEL="$LOG_LEVEL"

if [[ "$MODE" == "grpc" ]]; then
    export PREDICTION_GRPC_PORT="$PORT"
else
    export PREDICTION_FASTAPI_PORT="$PORT"
fi

# Check if .env file exists and load it
if [[ -f ".env" ]]; then
    print_status "Loading configuration from .env file..."
    export $(grep -v '^#' .env | xargs)
else
    print_warning ".env file not found. Using default configuration."
fi

# Create logs directory if it doesn't exist
mkdir -p logs

# Start the service
print_status "Starting KDAPT Prediction Service in $MODE mode on $HOST:$PORT..."
python3 -m src.server --mode "$MODE" --host "$HOST" --port "$PORT"