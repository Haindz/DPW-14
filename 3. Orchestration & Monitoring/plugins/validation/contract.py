"""
CampusFlow Data Contract — Layer 2: Processing & Storage
Phase 2.1: Data Contract & Dead-Letter Quarantine Engine
Canonical Pydantic v2 Models for Canteen Transactions
"""

from datetime import datetime, timezone, timedelta
from enum import Enum
import re
from typing import Any, Union
import uuid
from pydantic import (
    BaseModel,
    Field,
    field_validator,
    model_validator,
    field_serializer,
    ConfigDict,
)

class CampusMajorEnum(str, Enum):
    SAINS_DATA_TERAPAN = "Sains Data Terapan"
    TEKNIK_INFORMATIKA = "Teknik Informatika"
    TEKNIK_TELEKOMUNIKASI = "Teknik Telekomunikasi"
    TEKNIK_ELEKTRO = "Teknik Elektro"
    TEKNIK_KOMPUTER = "Teknik Komputer"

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

TXN_ID_REGEX = re.compile(r"^TXN-[0-9]{8}-[A-Z0-9]{5}$")
STUDENT_ID_REGEX = re.compile(r"^STD-\d{4}-\d{3}$")
STALL_ID_REGEX = re.compile(r"^STALL-\d{2}$")
ISO_UTC_REGEX = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z$")

def is_valid_uuid4(val: str) -> bool:
    try:
        parsed = uuid.UUID(str(val))
        return parsed.version == 4 and str(parsed).lower() == str(val).lower()
    except (ValueError, AttributeError, TypeError):
        return False

class CanteenTransactionContract(BaseModel):
    model_config = ConfigDict(extra="ignore")

    transaction_id: str = Field(..., description="CampusFlow TXN ID (TXN-YYYYMMDD-XXXXX) or UUID v4")
    timestamp: datetime = Field(..., description="Canonical ISO-8601 UTC timestamp ending in Z")
    student_id: str = Field(..., pattern=r"^STD-\d{4}-\d{3}$")
    student_name: str = Field(..., min_length=2, max_length=100)
    campus_major: CampusMajorEnum
    canteen_stall_id: str = Field(..., pattern=r"^STALL-\d{2}$")
    canteen_stall_name: str = Field(..., min_length=2, max_length=100)
    item_name: str = Field(..., min_length=2, max_length=100)
    item_category: ItemCategoryEnum
    quantity: int = Field(..., ge=1, le=50)
    unit_price: float = Field(..., ge=1000.0, le=200000.0)
    total_amount: float = Field(..., ge=1000.0)
    payment_method: PaymentMethodEnum
    payment_status: PaymentStatusEnum
    source_channel: SourceChannelEnum

    @field_validator("transaction_id")
    @classmethod
    def validate_transaction_id(cls, v: str) -> str:
        if not (TXN_ID_REGEX.match(v) or is_valid_uuid4(v)):
            raise ValueError(
                f"Invalid transaction_id '{v}'. Must match CampusFlow format 'TXN-[0-9]{{8}}-[A-Z0-9]{{5}}' or UUID v4."
            )
        return v

    @field_validator("timestamp", mode="before")
    @classmethod
    def validate_timestamp_format(cls, v: Any) -> datetime:
        if isinstance(v, datetime):
            if v.tzinfo is None or v.utcoffset() != timedelta(0):
                raise ValueError("Timestamp must be timezone-aware UTC with 0 offset")
            return v
        if not isinstance(v, str):
            raise ValueError("Timestamp must be a string or datetime")
        if not ISO_UTC_REGEX.match(v):
            raise ValueError("Timestamp must match canonical ISO-8601 UTC format YYYY-MM-DDTHH:MM:SSZ")
        try:
            dt = datetime.fromisoformat(v.replace("Z", "+00:00"))
            return dt
        except Exception as e:
            raise ValueError(f"Invalid timestamp value: {e}")

    @field_serializer("timestamp")
    def serialize_timestamp(self, dt: datetime, _info: Any) -> str:
        if dt.microsecond > 0:
            return dt.strftime("%Y-%m-%dT%H:%M:%S.%fZ")
        return dt.strftime("%Y-%m-%dT%H:%M:%SZ")

    @field_validator("quantity", mode="before")
    @classmethod
    def validate_quantity_not_bool(cls, v: Any) -> Any:
        if isinstance(v, bool):
            raise ValueError("quantity cannot be a boolean")
        if isinstance(v, float) and not v.is_integer():
            raise ValueError("quantity must be an integer")
        return v

    @field_validator("unit_price", "total_amount", mode="before")
    @classmethod
    def validate_numeric_not_bool(cls, v: Any) -> Any:
        if isinstance(v, bool):
            raise ValueError("Numeric fields cannot be a boolean")
        return v

    @model_validator(mode="after")
    def validate_cross_field_total(self) -> "CanteenTransactionContract":
        expected = round(self.quantity * self.unit_price, 2)
        if abs(self.total_amount - expected) > 0.01:
            raise ValueError(
                f"total_amount ({self.total_amount}) does not match quantity ({self.quantity}) * unit_price ({self.unit_price}) = {expected}"
            )
        return self
