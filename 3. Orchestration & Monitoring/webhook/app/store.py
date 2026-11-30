"""In-memory alert history store with thread safety."""

import threading
from typing import List
from .models import AlertPayload


class AlertStore:
    """Thread-safe in-memory store for alert history."""

    def __init__(self) -> None:
        self._alerts: List[AlertPayload] = []
        self._lock = threading.Lock()

    def add(self, alert: AlertPayload) -> None:
        """Add a validated alert to the store."""
        with self._lock:
            self._alerts.append(alert)

    def get_all(self) -> List[AlertPayload]:
        """Retrieve a copy of all alerts in the store."""
        with self._lock:
            return list(self._alerts)

    def clear(self) -> None:
        """Clear all alerts (primarily used in testing)."""
        with self._lock:
            self._alerts.clear()

    @property
    def total(self) -> int:
        """Get the total count of alerts."""
        with self._lock:
            return len(self._alerts)


# Singleton store instance for application lifecycle
store = AlertStore()
