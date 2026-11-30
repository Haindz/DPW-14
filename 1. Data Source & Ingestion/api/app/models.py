"""
Canonical Data Models for CampusFlow Canteen Transactions.
Strictly adheres to 01-DATA-DICTIONARY-AND-SCHEMAS.md contract.
"""
from datetime import datetime
from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, Field, field_validator


class ItemCategoryEnum(str, Enum):
    FOOD = "FOOD"
    BEVERAGE = "BEVERAGE"
    SNACK = "SNACK"


class PaymentMethodEnum(str, Enum):
    QRIS = "QRIS"
    KTM_PAY = "KTM_PAY"
    CASH = "CASH"
    BANK_TRANSFER = "BANK_TRANSFER"


class PaymentStatusEnum(str, Enum):
    SUCCESS = "SUCCESS"
    PENDING = "PENDING"
    FAILED = "FAILED"


class SourceChannelEnum(str, Enum):
    REST_API = "REST_API"
    CSV_BATCH = "CSV_BATCH"
    KAFKA_STREAM = "KAFKA_STREAM"


class CampusMajorEnum(str, Enum):
    SAINS_DATA_TERAPAN = "Sains Data Terapan"
    TEKNIK_INFORMATIKA = "Teknik Informatika"
    TEKNIK_TELEKOMUNIKASI = "Teknik Telekomunikasi"
    TEKNIK_ELEKTRO = "Teknik Elektro"
    TEKNIK_KOMPUTER = "Teknik Komputer"


class CanteenTransaction(BaseModel):
    transaction_id: str = Field(
        ...,
        min_length=10,
        max_length=50,
        pattern=r"^(TXN-\d{8}-[A-Za-z0-9]{5}|[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})$",
        description="Unique transaction ID with pattern TXN-YYYYMMDD-XXXXX or UUID v4"
    )
    timestamp: str = Field(
        ...,
        pattern=r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$",
        description="ISO-8601 UTC timestamp (YYYY-MM-DDTHH:MM:SSZ)"
    )
    student_id: str = Field(
        ...,
        pattern=r"^STD-\d{4}-\d{3}$",
        description="Student ID pattern STD-YYYY-NNN"
    )
    student_name: str = Field(
        ...,
        min_length=2,
        max_length=100,
        description="Student full name"
    )
    campus_major: CampusMajorEnum = Field(
        ...,
        description="Student major matching canonical major enum"
    )
    canteen_stall_id: str = Field(
        ...,
        pattern=r"^STALL-\d{2}$",
        description="Canteen stall ID pattern STALL-NN"
    )
    canteen_stall_name: str = Field(
        ...,
        min_length=2,
        max_length=100,
        description="Canteen stall name"
    )
    item_name: str = Field(
        ...,
        min_length=2,
        max_length=100,
        description="Menu item name"
    )
    item_category: ItemCategoryEnum = Field(
        ...,
        description="Category: FOOD, BEVERAGE, SNACK"
    )
    quantity: int = Field(
        ...,
        ge=1,
        le=50,
        description="Item quantity (1 - 50)"
    )
    unit_price: float = Field(
        ...,
        ge=1000.0,
        le=200000.0,
        description="Unit price in IDR (1000.0 - 200000.0)"
    )
    total_amount: float = Field(
        ...,
        ge=1000.0,
        description="Total amount: quantity * unit_price"
    )
    payment_method: PaymentMethodEnum = Field(
        ...,
        description="Payment method: QRIS, KTM_PAY, CASH, BANK_TRANSFER"
    )
    payment_status: PaymentStatusEnum = Field(
        ...,
        description="Payment status: SUCCESS, PENDING, FAILED"
    )
    source_channel: SourceChannelEnum = Field(
        default=SourceChannelEnum.REST_API,
        description="Ingestion channel: REST_API"
    )

    @field_validator("total_amount")
    @classmethod
    def validate_total_amount(cls, v: float, info) -> float:
        data = info.data
        if "quantity" in data and "unit_price" in data:
            expected = round(data["quantity"] * data["unit_price"], 2)
            if abs(v - expected) > 0.01:
                raise ValueError(
                    f"total_amount {v} does not match quantity * unit_price ({expected})"
                )
        return v


class TransactionResponseWrapper(BaseModel):
    status: str = "success"
    generated_at: str
    total_records: int
    data: List[CanteenTransaction]


class GenerateTransactionRequest(BaseModel):
    count: int = Field(50, ge=1, le=1000, description="Number of transactions to generate")
    date: Optional[str] = Field(None, pattern=r"^\d{4}-\d{2}-\d{2}$", description="Transaction date (YYYY-MM-DD)")


class GenerateTransactionResponse(BaseModel):
    status: str = "success"
    generated_at: str
    records_generated: int
    data: List[CanteenTransaction]


class HealthResponse(BaseModel):
    status: str = "UP"
    timestamp: str
    service: str = "canteen-mock-api"


class FailureSimulationResponse(BaseModel):
    status: str = "success"
    mode: str
    message: str
