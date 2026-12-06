# Lightweight official Python image (saves RAM & disk space)
FROM python:3.12-slim

# Prevent .pyc files and force unbuffered stdout so JSON logs stream immediately
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Install dependencies first to leverage Docker layer caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY app/ ./app/

# Security best practice: run as a non-root user inside the container
RUN useradd --create-home --shell /bin/bash appuser
USER appuser

EXPOSE 8000

# Bind to 0.0.0.0 so Kubernetes/container network traffic can reach Uvicorn
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
