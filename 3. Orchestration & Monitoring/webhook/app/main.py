"""FastAPI Webhook Receiver Service for CampusFlow Incident Alerting."""

import logging
from fastapi import FastAPI, status
from fastapi.responses import JSONResponse
from .models import AlertPayload, AlertResponse, AlertListResponse, HealthResponse
from .store import store

# Setup structured logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] [webhook-receiver] %(message)s"
)
logger = logging.getLogger("webhook-receiver")

app = FastAPI(
    title="CampusFlow Webhook Receiver",
    description="Incident alerting notification receiver for CampusFlow Data Platform",
    version="1.0.0"
)


@app.get("/health", response_model=HealthResponse, status_code=status.HTTP_200_OK, tags=["Monitoring"])
def get_health() -> HealthResponse:
    """Health check endpoint for Docker and monitoring infrastructure."""
    return HealthResponse(status="healthy", service="webhook-receiver")


@app.post("/alert", response_model=AlertResponse, status_code=status.HTTP_201_CREATED, tags=["Alerting"])
def receive_alert(payload: AlertPayload) -> AlertResponse:
    """
    Receive and validate an incident alert JSON payload.
    Logs the alert and records it to in-memory history.
    """
    logger.warning(
        "Incident alert received: alert_id=%s severity=%s dag_id=%s task_id=%s error=%s",
        payload.alert_id,
        payload.severity,
        payload.dag_id,
        payload.task_id,
        payload.error_message
    )
    store.add(payload)
    return AlertResponse(
        status="received",
        alert_id=payload.alert_id,
        message="Alert recorded successfully"
    )


@app.get("/alerts", response_model=AlertListResponse, status_code=status.HTTP_200_OK, tags=["Alerting"])
def get_alerts() -> AlertListResponse:
    """
    Retrieve all recorded alerts and total count.
    """
    all_alerts = store.get_all()
    return AlertListResponse(
        total=len(all_alerts),
        alerts=all_alerts
    )
