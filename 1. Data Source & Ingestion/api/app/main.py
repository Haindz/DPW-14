"""
FastAPI Application for CampusFlow Mock REST API.
Provides canteen transaction endpoints and failure simulation capabilities.
"""
import asyncio
from datetime import datetime, timezone
from typing import List, Optional

from fastapi import FastAPI, HTTPException, Query, status
from fastapi.responses import JSONResponse

from api.app.generator import generate_transactions
from api.app.models import (
    CanteenTransaction,
    FailureSimulationResponse,
    GenerateTransactionRequest,
    GenerateTransactionResponse,
    HealthResponse,
    TransactionResponseWrapper,
)

app = FastAPI(
    title="CampusFlow Mock REST API",
    description="Simulated Canteen Transaction Service for CampusFlow Data Ingestion Platform",
    version="1.0.0",
)


class SimulationState:
    """Manages failure injection state across API requests."""
    def __init__(self):
        self.mode: Optional[str] = None
        self.timeout_seconds: float = 2.0

    def set_mode(self, mode: str):
        if mode == "reset":
            self.mode = None
        else:
            self.mode = mode

    def is_active(self) -> bool:
        return self.mode is not None


simulation_state = SimulationState()

# In-memory transaction repository initialized with 50 synthetic records
_TRANSACTIONS_STORE: List[CanteenTransaction] = generate_transactions(count=50, date_str="2026-11-21")


@app.get("/health", response_model=HealthResponse, tags=["Health"])
async def health_check():
    """
    Examines API health status.
    Expected response: {"status": "UP", "timestamp": "...", "service": "canteen-mock-api"}
    """
    return HealthResponse(
        status="UP",
        timestamp=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        service="canteen-mock-api",
    )


@app.get("/api/v1/transactions", tags=["Transactions"])
async def get_transactions(
    limit: Optional[int] = Query(None, ge=1, le=1000, description="Limit returned transactions"),
    date: Optional[str] = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$", description="Filter by date (YYYY-MM-DD)"),
    stall_id: Optional[str] = Query(None, pattern=r"^STALL-\d{2}$", description="Filter by canteen stall ID"),
):
    """
    Retrieve canteen transactions with optional filtering and pagination.
    Supports failure simulation modes: 500, timeout, invalid_schema.
    """
    # 1. Failure simulation handling
    if simulation_state.mode == "500":
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Internal Server Error: Simulated 500 Failure Mode Active",
        )

    if simulation_state.mode == "timeout":
        # Simulates controlled network delay without infinite hanging
        await asyncio.sleep(simulation_state.timeout_seconds)

    if simulation_state.mode == "invalid_schema":
        # Intentionally produce corrupt payload violating canonical schema
        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content={
                "status": "success",
                "simulated_corrupt_payload": True,
                "generated_at": "CORRUPTED_TIMESTAMP",
                "total_records": 1,
                "data": [
                    {
                        "transaction_id": "INVALID_TXN_ID",
                        "timestamp": "NOT_ISO_DATE",
                        "student_id": "INVALID_STUDENT_ID",
                        "student_name": "X",
                        "campus_major": "Unknown Major",
                        "canteen_stall_id": "STALL-999",
                        "canteen_stall_name": "",
                        "item_name": "",
                        "item_category": "INVALID_CATEGORY",
                        "quantity": -5,
                        "unit_price": -100.0,
                        "total_amount": 99999999.0,
                        "payment_method": "CRYPTOCURRENCY",
                        "payment_status": "UNKNOWN_STATUS",
                        "source_channel": "UNAUTHORIZED_SOURCE",
                    }
                ],
            },
        )

    # 2. Normal transaction query handling
    filtered = _TRANSACTIONS_STORE

    if date:
        filtered = [txn for txn in filtered if txn.timestamp.startswith(date)]

    if stall_id:
        filtered = [txn for txn in filtered if txn.canteen_stall_id == stall_id]

    if limit is not None:
        filtered = filtered[:limit]

    return TransactionResponseWrapper(
        status="success",
        generated_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        total_records=len(filtered),
        data=filtered,
    )


@app.post(
    "/api/v1/transactions/generate",
    response_model=GenerateTransactionResponse,
    tags=["Transactions"],
)
async def generate_new_transactions(
    payload: Optional[GenerateTransactionRequest] = None,
    count: Optional[int] = Query(None, ge=1, le=1000, description="Transaction count (query param fallback)"),
    date: Optional[str] = Query(None, pattern=r"^\d{4}-\d{2}-\d{2}$", description="Transaction date fallback"),
):
    """
    Trigger generation of new synthetic canteen transactions and append to in-memory store.
    Accepts parameters from request body or query parameters (defaults to count=50, date=2026-11-21).
    """
    target_count = count if count is not None else (payload.count if payload else 50)
    target_date = date if date is not None else (payload.date if payload and payload.date else "2026-11-21")

    new_txns = generate_transactions(count=target_count, date_str=target_date)
    _TRANSACTIONS_STORE.extend(new_txns)

    return GenerateTransactionResponse(
        status="success",
        generated_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        records_generated=len(new_txns),
        data=new_txns,
    )


@app.post(
    "/api/v1/simulate/failure",
    response_model=FailureSimulationResponse,
    tags=["Simulation"],
)
async def simulate_failure(
    mode: str = Query(
        ...,
        description="Failure simulation mode: '500', 'timeout', 'invalid_schema', or 'reset'",
    )
):
    """
    Configure failure injection for testing pipeline resilience.
    Allowed modes: 500, timeout, invalid_schema, reset.
    """
    allowed_modes = {"500", "timeout", "invalid_schema", "reset"}
    if mode not in allowed_modes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid simulation mode '{mode}'. Allowed modes are: {sorted(list(allowed_modes))}",
        )

    simulation_state.set_mode(mode)

    if mode == "reset":
        msg = "Failure simulation deactivated. API operating normally."
    else:
        msg = f"Failure simulation active with mode '{mode}'."

    return FailureSimulationResponse(
        status="success",
        mode=mode,
        message=msg,
    )
