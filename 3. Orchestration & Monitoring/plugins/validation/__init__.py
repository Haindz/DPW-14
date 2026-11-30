"""
CampusFlow Data Contract & Validation Engine
Layer 2: Processing & Storage
"""

try:
    from .contract import (
        CampusMajorEnum,
        ItemCategoryEnum,
        PaymentMethodEnum,
        PaymentStatusEnum,
        SourceChannelEnum,
        CanteenTransactionContract,
    )
except (ImportError, ValueError):
    from plugins.validation.contract import (
        CampusMajorEnum,
        ItemCategoryEnum,
        PaymentMethodEnum,
        PaymentStatusEnum,
        SourceChannelEnum,
        CanteenTransactionContract,
    )

try:
    from .validator import BatchValidator
except (ImportError, ValueError):
    from plugins.validation.validator import BatchValidator

__all__ = [
    "CampusMajorEnum",
    "ItemCategoryEnum",
    "PaymentMethodEnum",
    "PaymentStatusEnum",
    "SourceChannelEnum",
    "CanteenTransactionContract",
    "BatchValidator",
]
