# Multi-stage Docker build for KDAPT Prediction Service
FROM python:3.12-slim as builder

# Set working directory
WORKDIR /app

# Install system dependencies for building
RUN apt-get update && apt-get install -y \
    build-essential \
    gcc \
    g++ \
    gfortran \
    libopenblas-dev \
    liblapack-dev \
    pkg-config \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for better caching
COPY requirements.txt .

# Install Python dependencies with cache mount
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install --upgrade pip && \
    pip install -r requirements.txt

# Production stage
FROM python:3.12-slim as production

# Set working directory
WORKDIR /app

# Install runtime dependencies including postgresql-client for migrations
RUN apt-get update && apt-get install -y \
    libopenblas0 \
    liblapack3 \
    libgomp1 \
    curl \
    postgresql-client \
    && rm -rf /var/lib/apt/lists/*

# Copy Python packages from builder
COPY --from=builder /usr/local/lib/python3.12/site-packages /usr/local/lib/python3.12/site-packages
COPY --from=builder /usr/local/bin /usr/local/bin

# Create non-root user, logs directory, and change ownership
RUN useradd --create-home --shell /bin/bash kdapt && \
    mkdir -p /app/logs && \
    chown -R kdapt:kdapt /app

USER kdapt

# Copy application code, migrations, and entrypoint
COPY --chown=kdapt:kdapt src/ ./src/
COPY --chown=kdapt:kdapt proto/ ./proto/
COPY --chown=kdapt:kdapt migrations/ ./migrations/
COPY --chown=kdapt:kdapt entrypoint.sh ./entrypoint.sh
COPY --chown=kdapt:kdapt requirements.txt .

# Make entrypoint executable
USER root
RUN chmod +x /app/entrypoint.sh
USER kdapt

# Set environment variables
ENV PYTHONPATH=/app
ENV PREDICTION_LOG_LEVEL=INFO
ENV PREDICTION_DEBUG=false

# Expose ports
EXPOSE 50051 8001

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8001/health || exit 1

# Use entrypoint script to handle migrations and service startup
CMD ["/app/entrypoint.sh"]