# darts-prediction FastAPI container
#
# NOTE: first build takes 5-10 min because prophet and pmdarima compile
# from source. Subsequent builds reuse the pip layer cache.
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

RUN apt-get update && apt-get install -y --no-install-recommends \
        build-essential \
        gcc \
        g++ \
        libgomp1 \
        python3-dev \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt ./
RUN pip install --upgrade pip && \
    pip install -r requirements.txt && \
    pip install "fastapi>=0.110" "uvicorn[standard]>=0.29" "pydantic>=2.6"

COPY predictor ./predictor
COPY server ./server

EXPOSE 8100

CMD ["uvicorn", "server.main:app", "--host", "0.0.0.0", "--port", "8100"]
