"""Airflow Task Failure Callback Module for CampusFlow Incident Alerting."""

import logging
import os
import uuid
from datetime import datetime, timezone
from typing import Any, Dict
import requests

logger = logging.getLogger(__name__)

DEFAULT_WEBHOOK_URL = "http://webhook-receiver:5000/alert"
DEFAULT_TIMEOUT = 5


def format_iso_timestamp(dt: Any) -> str:
    """Ensure datetime object or string is formatted as ISO-8601 UTC string."""
    if dt is None:
        return datetime.now(timezone.utc).isoformat()
    if isinstance(dt, datetime):
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.isoformat()
    try:
        parsed = datetime.fromisoformat(str(dt).replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.isoformat()
    except Exception:
        return datetime.now(timezone.utc).isoformat()


def build_alert_payload(context: Dict[str, Any]) -> Dict[str, Any]:
    """
    Build canonical 8-field alert payload from Airflow task context.

    Canonical schema fields:
    - alert_id: Unique string identifier (e.g. ALT-<hex>)
    - timestamp: ISO-8601 UTC timestamp of alert generation
    - severity: "ERROR"
    - dag_id: DAG identifier
    - task_id: Task identifier
    - execution_date: ISO-8601 UTC logical execution date
    - error_message: Error description or exception string
    - log_url: Valid HTTP/HTTPS log URL
    """
    ti = context.get("task_instance") or context.get("ti")
    dag = context.get("dag")

    # Extract dag_id
    dag_id = getattr(ti, "dag_id", None)
    if not dag_id and dag:
        dag_id = getattr(dag, "dag_id", None)
    if not dag_id:
        dag_id = str(context.get("dag_id", "unknown_dag"))

    # Extract task_id
    task_id = getattr(ti, "task_id", None)
    if not task_id:
        task_id = str(context.get("task_id", "unknown_task"))

    # Extract execution_date (Airflow 3 logical_date / data_interval_start / execution_date)
    exec_date_raw = (
        context.get("logical_date")
        or getattr(ti, "logical_date", None)
        or context.get("execution_date")
        or getattr(ti, "execution_date", None)
        or context.get("data_interval_start")
    )
    execution_date = format_iso_timestamp(exec_date_raw)

    # Extract exception / error_message
    exception = context.get("exception")
    if exception is not None:
        error_message = str(exception).strip()
        if not error_message:
            error_message = type(exception).__name__
    else:
        error_message = "Task failed with unhandled error or unknown exception"

    # Extract log_url (must be a valid URL conforming to HttpUrl)
    log_url = getattr(ti, "log_url", None)
    if not log_url or not isinstance(log_url, str) or not log_url.strip():
        log_url = context.get("log_url")
    if not log_url or not str(log_url).strip():
        log_url = f"http://localhost:8080/log?dag_id={dag_id}&task_id={task_id}"

    alert_id = f"ALT-{uuid.uuid4().hex[:8].upper()}"
    timestamp = datetime.now(timezone.utc).isoformat()
    severity = "ERROR"

    return {
        "alert_id": alert_id,
        "timestamp": timestamp,
        "severity": severity,
        "dag_id": str(dag_id).strip(),
        "task_id": str(task_id).strip(),
        "execution_date": execution_date,
        "error_message": str(error_message).strip(),
        "log_url": str(log_url).strip(),
    }


def send_failure_alert(context: Dict[str, Any]) -> None:
    """
    Airflow task failure callback.
    Constructs canonical incident payload and delivers via HTTP POST to Webhook Receiver.
    Safely logs all errors without raising exceptions to protect the task execution pipeline.
    """
    webhook_url = os.environ.get("WEBHOOK_RECEIVER_URL", DEFAULT_WEBHOOK_URL)
    timeout = int(os.environ.get("WEBHOOK_TIMEOUT", DEFAULT_TIMEOUT))

    try:
        payload = build_alert_payload(context)
    except Exception as e:
        logger.error("Failed to construct canonical alert payload from context: %s", e, exc_info=True)
        return

    logger.info(
        "Dispatching failure alert %s for %s.%s to %s",
        payload.get("alert_id"),
        payload.get("dag_id"),
        payload.get("task_id"),
        webhook_url,
    )

    try:
        response = requests.post(
            webhook_url,
            json=payload,
            timeout=timeout,
            headers={"Content-Type": "application/json"}
        )
        if response.status_code in (200, 201):
            logger.info(
                "Failure alert %s delivered successfully (HTTP %s): %s",
                payload.get("alert_id"),
                response.status_code,
                response.text,
            )
        else:
            logger.warning(
                "Webhook Receiver responded with unexpected status %s for alert %s: %s",
                response.status_code,
                payload.get("alert_id"),
                response.text,
            )
    except requests.exceptions.Timeout:
        logger.error(
            "Timed out connecting to Webhook Receiver at %s (timeout=%ss)",
            webhook_url,
            timeout,
        )
    except requests.exceptions.RequestException as e:
        logger.error("Network or HTTP error delivering failure alert to %s: %s", webhook_url, e)
    except Exception as e:
        logger.error("Unexpected error in send_failure_alert: %s", e, exc_info=True)
