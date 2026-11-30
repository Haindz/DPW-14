# Dockerfile for CampusFlow Webhook Receiver Service
FROM python:3.11-slim

WORKDIR /app

# Install curl for container healthcheck
RUN apt-get update && \
    apt-get install -y --no-install-recommends curl && \
    rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Create non-root user
RUN useradd -m -u 1000 appuser

# Copy application source code
COPY --chown=appuser:appuser . /app

# Switch to non-root user
USER appuser

EXPOSE 5000

# Run uvicorn server on port 5000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "5000"]
