# Python + FastAPI (Uvicorn) for Cloud Run
FROM python:3.10-slim

# Avoid Python buffering logs
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

# Working directory
WORKDIR /app

# System deps (Pillow runtime) + certs
RUN apt-get update && apt-get install -y --no-install-recommends     libjpeg62-turbo zlib1g ca-certificates  && rm -rf /var/lib/apt/lists/*

# Install Python deps first (caching)
COPY backend/requirements.txt /app/backend/requirements.txt
RUN pip install --no-cache-dir -r /app/backend/requirements.txt

# Copy app code (backend + frontend)
COPY backend /app/backend
COPY frontend /app/frontend

# Cloud Run listens on $PORT
ENV PORT=8080
EXPOSE 8080

# Ephemeral storage in Cloud Run (fine for demo)
ENV STORAGE_ROOT=/tmp/storage

# Start FastAPI
CMD ["uvicorn", "backend.main:app", "--host", "0.0.0.0", "--port", "8080"]
