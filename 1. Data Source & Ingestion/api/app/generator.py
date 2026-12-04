"""
Synthetic Canteen Transaction Generator for CampusFlow.
Generates realistic, varied, and canonical-compliant transaction data.
"""
import random
import string
from datetime import datetime, timezone
from typing import Dict, List, Optional, Set

from api.app.models import (
    CampusMajorEnum,
    CanteenTransaction,
    ItemCategoryEnum,
    PaymentMethodEnum,
    PaymentStatusEnum,
    SourceChannelEnum,
)

# Set to guarantee transaction_id uniqueness across runtime
_GLOBAL_TRANSACTION_IDS: Set[str] = set()

# Predefined realistic canteen stalls and menus
CANTEEN_STALLS = [
    {
        "stall_id": "STALL-01",
        "stall_name": "Kantin Barokah",
        "menus": [
            {"item_name": "Nasi Kuning Komplit", "item_category": ItemCategoryEnum.FOOD, "unit_price": 13000.0},
            {"item_name": "Nasi Rames Barokah", "item_category": ItemCategoryEnum.FOOD, "unit_price": 15000.0},
            {"item_name": "Es Teh Manis", "item_category": ItemCategoryEnum.BEVERAGE, "unit_price": 4000.0},
            {"item_name": "Tempe Mendoan", "item_category": ItemCategoryEnum.SNACK, "unit_price": 5000.0},
        ],
    },
    {
        "stall_id": "STALL-02",
        "stall_name": "Warung Soto Lamongan",
        "menus": [
            {"item_name": "Soto Ayam Komplit", "item_category": ItemCategoryEnum.FOOD, "unit_price": 18000.0},
            {"item_name": "Soto Daging Sapi", "item_category": ItemCategoryEnum.FOOD, "unit_price": 22000.0},
            {"item_name": "Es Jeruk Peras", "item_category": ItemCategoryEnum.BEVERAGE, "unit_price": 5000.0},
            {"item_name": "Kerupuk Kaleng", "item_category": ItemCategoryEnum.SNACK, "unit_price": 2000.0},
        ],
    },
    {
        "stall_id": "STALL-03",
        "stall_name": "Ayam Geprek Kampus",
        "menus": [
            {"item_name": "Ayam Geprek Sambal Korek", "item_category": ItemCategoryEnum.FOOD, "unit_price": 15000.0},
            {"item_name": "Ayam Geprek Keju Mozarella", "item_category": ItemCategoryEnum.FOOD, "unit_price": 20000.0},
            {"item_name": "Es Lemon Tea", "item_category": ItemCategoryEnum.BEVERAGE, "unit_price": 6000.0},
            {"item_name": "Jamur Crispy", "item_category": ItemCategoryEnum.SNACK, "unit_price": 8000.0},
        ],
    },
    {
        "stall_id": "STALL-04",
        "stall_name": "Kedai Kopi Mahasiswa",
        "menus": [
            {"item_name": "Kopi Susu Gula Aren", "item_category": ItemCategoryEnum.BEVERAGE, "unit_price": 12000.0},
            {"item_name": "Americano Ice", "item_category": ItemCategoryEnum.BEVERAGE, "unit_price": 10000.0},
            {"item_name": "Matcha Latte", "item_category": ItemCategoryEnum.BEVERAGE, "unit_price": 15000.0},
            {"item_name": "Roti Bakar Coklat Keju", "item_category": ItemCategoryEnum.SNACK, "unit_price": 12000.0},
            {"item_name": "Kentang Goreng", "item_category": ItemCategoryEnum.SNACK, "unit_price": 10000.0},
        ],
    },
    {
        "stall_id": "STALL-05",
        "stall_name": "Dapur Mbak Sri",
        "menus": [
            {"item_name": "Nasi Goreng Spesial", "item_category": ItemCategoryEnum.FOOD, "unit_price": 16000.0},
            {"item_name": "Mie Goreng Jawa", "item_category": ItemCategoryEnum.FOOD, "unit_price": 15000.0},
            {"item_name": "Pisang Coklat Crispy", "item_category": ItemCategoryEnum.SNACK, "unit_price": 8000.0},
            {"item_name": "Jus Alpukat", "item_category": ItemCategoryEnum.BEVERAGE, "unit_price": 10000.0},
            {"item_name": "Air Mineral", "item_category": ItemCategoryEnum.BEVERAGE, "unit_price": 3000.0},
        ],
    },
]

# Synthetic student cohort
STUDENTS = [
    {"student_id": "STD-2024-001", "student_name": "Rizky Pratama", "campus_major": CampusMajorEnum.SAINS_DATA_TERAPAN},
    {"student_id": "STD-2024-002", "student_name": "Ahmad Fauzan", "campus_major": CampusMajorEnum.TEKNIK_INFORMATIKA},
    {"student_id": "STD-2024-003", "student_name": "Nur Hidayah", "campus_major": CampusMajorEnum.TEKNIK_INFORMATIKA},
    {"student_id": "STD-2024-004", "student_name": "Siti Rahma", "campus_major": CampusMajorEnum.SAINS_DATA_TERAPAN},
    {"student_id": "STD-2024-005", "student_name": "Budi Santoso", "campus_major": CampusMajorEnum.TEKNIK_ELEKTRO},
    {"student_id": "STD-2024-006", "student_name": "Dewi Lestari", "campus_major": CampusMajorEnum.TEKNIK_TELEKOMUNIKASI},
    {"student_id": "STD-2024-007", "student_name": "Putri Maharani", "campus_major": CampusMajorEnum.TEKNIK_KOMPUTER},
    {"student_id": "STD-2024-008", "student_name": "Fajar Nugraha", "campus_major": CampusMajorEnum.TEKNIK_ELEKTRO},
    {"student_id": "STD-2024-009", "student_name": "Aditya Wijaya", "campus_major": CampusMajorEnum.SAINS_DATA_TERAPAN},
    {"student_id": "STD-2024-010", "student_name": "Annisa Permata", "campus_major": CampusMajorEnum.TEKNIK_KOMPUTER},
    {"student_id": "STD-2024-011", "student_name": "Dimas Saputra", "campus_major": CampusMajorEnum.TEKNIK_INFORMATIKA},
    {"student_id": "STD-2024-012", "student_name": "Intan Nuraini", "campus_major": CampusMajorEnum.TEKNIK_TELEKOMUNIKASI},
    {"student_id": "STD-2024-013", "student_name": "Farhan Maulana", "campus_major": CampusMajorEnum.SAINS_DATA_TERAPAN},
    {"student_id": "STD-2024-014", "student_name": "Nabila Azzahra", "campus_major": CampusMajorEnum.TEKNIK_INFORMATIKA},
    {"student_id": "STD-2024-015", "student_name": "Reza Rahardian", "campus_major": CampusMajorEnum.TEKNIK_KOMPUTER},
    {"student_id": "STD-2024-016", "student_name": "Maya Anggraini", "campus_major": CampusMajorEnum.TEKNIK_ELEKTRO},
    {"student_id": "STD-2024-017", "student_name": "Yoga Pratama", "campus_major": CampusMajorEnum.TEKNIK_TELEKOMUNIKASI},
    {"student_id": "STD-2024-018", "student_name": "Tiara Andini", "campus_major": CampusMajorEnum.SAINS_DATA_TERAPAN},
    {"student_id": "STD-2024-019", "student_name": "Gilang Ramadhan", "campus_major": CampusMajorEnum.TEKNIK_INFORMATIKA},
    {"student_id": "STD-2024-020", "student_name": "Fitri Handayani", "campus_major": CampusMajorEnum.TEKNIK_KOMPUTER},
    {"student_id": "STD-2024-021", "student_name": "Kevin Sanjaya", "campus_major": CampusMajorEnum.TEKNIK_ELEKTRO},
    {"student_id": "STD-2024-022", "student_name": "Clarissa Olivia", "campus_major": CampusMajorEnum.SAINS_DATA_TERAPAN},
    {"student_id": "STD-2024-023", "student_name": "Hendra Kurniawan", "campus_major": CampusMajorEnum.TEKNIK_TELEKOMUNIKASI},
    {"student_id": "STD-2024-024", "student_name": "Alifia Zahra", "campus_major": CampusMajorEnum.TEKNIK_INFORMATIKA},
    {"student_id": "STD-2024-025", "student_name": "Ilham Pratama", "campus_major": CampusMajorEnum.TEKNIK_KOMPUTER},
]

# Payment method weights
PAYMENT_METHODS = [
    PaymentMethodEnum.QRIS,
    PaymentMethodEnum.KTM_PAY,
    PaymentMethodEnum.CASH,
    PaymentMethodEnum.BANK_TRANSFER,
]
PAYMENT_METHOD_WEIGHTS = [0.50, 0.30, 0.15, 0.05]

# Payment status weights
PAYMENT_STATUSES = [
    PaymentStatusEnum.SUCCESS,
    PaymentStatusEnum.PENDING,
    PaymentStatusEnum.FAILED,
]
PAYMENT_STATUS_WEIGHTS = [0.90, 0.05, 0.05]


def generate_unique_transaction_id(
    date_str: str,
    rng: Optional[random.Random] = None,
    seen_ids: Optional[Set[str]] = None,
) -> str:
    """
    Generate unique transaction ID adhering to pattern TXN-YYYYMMDD-XXXXX.
    Uses local RNG and seen-ID set when provided to guarantee full determinism
    isolated from global random state.
    """
    local_rng = rng if rng is not None else random
    id_store = seen_ids if seen_ids is not None else _GLOBAL_TRANSACTION_IDS
    date_compact = date_str.replace("-", "")
    charset = string.ascii_uppercase + string.digits
    while True:
        suffix = "".join(local_rng.choices(charset, k=5))
        txn_id = f"TXN-{date_compact}-{suffix}"
        if txn_id not in id_store:
            id_store.add(txn_id)
            return txn_id


def generate_single_transaction(
    date_str: Optional[str] = None,
    source_channel: SourceChannelEnum = SourceChannelEnum.REST_API,
    rng: Optional[random.Random] = None,
    seen_ids: Optional[Set[str]] = None,
) -> CanteenTransaction:
    """
    Generate a single synthetic transaction valid against CanteenTransaction contract.
    """
    local_rng = rng if rng is not None else random
    if date_str is None:
        date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    # Time within normal canteen hours (07:00 to 19:59)
    hour = local_rng.randint(7, 19)
    minute = local_rng.randint(0, 59)
    second = local_rng.randint(0, 59)
    timestamp = f"{date_str}T{hour:02d}:{minute:02d}:{second:02d}Z"

    # Select random student
    student = local_rng.choice(STUDENTS)

    # Select random stall and menu
    stall = local_rng.choice(CANTEEN_STALLS)
    menu_item = local_rng.choice(stall["menus"])

    # Quantity 1 - 5 (weighted towards 1 and 2)
    quantity = local_rng.choices([1, 2, 3, 4, 5], weights=[0.60, 0.25, 0.10, 0.03, 0.02])[0]
    unit_price = float(menu_item["unit_price"])
    total_amount = round(quantity * unit_price, 2)

    payment_method = local_rng.choices(PAYMENT_METHODS, weights=PAYMENT_METHOD_WEIGHTS)[0]
    payment_status = local_rng.choices(PAYMENT_STATUSES, weights=PAYMENT_STATUS_WEIGHTS)[0]

    txn_id = generate_unique_transaction_id(date_str, rng=local_rng, seen_ids=seen_ids)

    return CanteenTransaction(
        transaction_id=txn_id,
        timestamp=timestamp,
        student_id=student["student_id"],
        student_name=student["student_name"],
        campus_major=student["campus_major"],
        canteen_stall_id=stall["stall_id"],
        canteen_stall_name=stall["stall_name"],
        item_name=menu_item["item_name"],
        item_category=menu_item["item_category"],
        quantity=quantity,
        unit_price=unit_price,
        total_amount=total_amount,
        payment_method=payment_method,
        payment_status=payment_status,
        source_channel=source_channel,
    )


def generate_transactions(
    count: int = 50,
    date_str: Optional[str] = None,
    source_channel: SourceChannelEnum = SourceChannelEnum.REST_API,
    seed: Optional[int] = None,
) -> List[CanteenTransaction]:
    """
    Generate a list of synthetic transactions.
    When `seed` is provided, uses an isolated `random.Random(seed)` instance and
    local uniqueness set for 100% deterministic, reproducible output.
    """
    if date_str is None:
        date_str = "2026-11-21"
    local_rng: Optional[random.Random] = random.Random(seed) if seed is not None else None
    local_seen: Optional[Set[str]] = set() if seed is not None else None
    return [
        generate_single_transaction(
            date_str=date_str,
            source_channel=source_channel,
            rng=local_rng,
            seen_ids=local_seen,
        )
        for _ in range(count)
    ]
