FROM python:3.11-slim

# Prevent Python from writing .pyc and buffer stdout/stderr
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application source so it can be imported as either api.app.* or app.*
COPY app/ ./api/app/
COPY app/ ./app/

# Expose target service port
EXPOSE 8000

# Set PYTHONPATH to /app so both `uvicorn api.app.main:app` and module imports succeed
ENV PYTHONPATH=/app

# Default command to run FastAPI service on port 8000
CMD ["uvicorn", "api.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
