"""Data contracts and schemas for CampusFlow Webhook Alerting."""

from datetime import datetime
from pydantic import BaseModel, Field, HttpUrl, field_validator


class AlertPayload(BaseModel):
    """Canonical Alert Payload Contract for CampusFlow."""
    alert_id: str = Field(..., min_length=1, description="Unique identifier for the alert")
    timestamp: datetime = Field(..., description="ISO-8601 timestamp of alert generation")
    severity: str = Field(..., min_length=1, description="Alert severity level (CRITICAL, ERROR, WARNING, INFO)")
    dag_id: str = Field(..., min_length=1, description="DAG identifier associated with the incident")
    task_id: str = Field(..., min_length=1, description="Task identifier associated with the incident")
    execution_date: datetime = Field(..., description="ISO-8601 execution date of the DAG run")
    error_message: str = Field(..., min_length=1, description="Detailed error description or exception message")
    log_url: HttpUrl = Field(..., description="Valid URL pointing to the task execution log")

    @field_validator("severity")
    @classmethod
    def validate_severity(cls, v: str) -> str:
        val = v.strip().upper()
        if not val:
            raise ValueError("severity cannot be empty or whitespace")
        return val

    @field_validator("alert_id", "dag_id", "task_id", "error_message")
    @classmethod
    def validate_non_empty(cls, v: str) -> str:
        val = v.strip()
        if not val:
            raise ValueError("Field cannot be empty or whitespace")
        return val


class AlertResponse(BaseModel):
    """Response returned upon successful alert submission."""
    status: str = "received"
    alert_id: str
    message: str = "Alert recorded successfully"


class AlertListResponse(BaseModel):
    """Response returned when fetching all received alerts."""
    total: int
    alerts: list[AlertPayload]


class HealthResponse(BaseModel):
    """Response returned for health status check."""
    status: str = "healthy"
    service: str = "webhook-receiver"
