# 01 — Data Dictionary & Schemas Contract

> **DPW Pertemuan 14 — CampusFlow End-to-End Data Processing Platform**  
> **Domain Model: Campus Canteen Transaction Platform**

---

## 1. Domain Overview

Platform CampusFlow mengolah data transaksi kantin kampus secara end-to-end. Data mengalir dari 3 saluran (*channels*):
1. **REST API**: Transaksi harian yang ditarik via HTTP endpoint.
2. **Batch CSV**: Data historis berkala dari sistem POS kantin.
3. **Kafka Stream**: Transaksi live streaming dari payment gateway / tapping kartu mahasiswa (KTM).

---

## 2. Definisi Entitas Transaksi Inti (Canonical Entity)

Seluruh komponen (producer, API, CSV, consumer, validator, Spark, Delta, dbt) harus mengacu pada field standar berikut:

| Field Name | Type | Nullable | Constraint / Format | Contoh Nilai |
|---|---|---|---|---|
| `transaction_id` | String | NO | Unique, pattern: `TXN-[0-9]{8}-[A-Z0-9]{5}` atau UUID v4 | `"TXN-20261121-A1B2C"` |
| `timestamp` | String | NO | ISO-8601 UTC: `YYYY-MM-DDTHH:MM:SSZ` | `"2026-11-21T07:15:30Z"` |
| `student_id` | String | NO | Pattern: `STD-[0-9]{4}-[0-9]{3}` | `"STD-2024-042"` |
| `student_name` | String | NO | Min length 2, Max 100 | `"Ahmad Fauzan"` |
| `campus_major` | String | NO | Enum: `Sains Data Terapan`, `Teknik Informatika`, `Teknik Telekomunikasi`, `Teknik Elektro`, `Teknik Komputer` | `"Sains Data Terapan"` |
| `canteen_stall_id`| String | NO | Pattern: `STALL-[0-9]{2}` | `"STALL-03"` |
| `canteen_stall_name`| String | NO | Min length 2, Max 100 | `"Kantin Barokah"` |
| `item_name` | String | NO | Nama menu makanan/minuman | `"Ayam Geprek Sambal Korek"`|
| `item_category` | String | NO | Enum: `FOOD`, `BEVERAGE`, `SNACK` | `"FOOD"` |
| `quantity` | Integer | NO | Range: `1 <= quantity <= 50` | `2` |
| `unit_price` | Decimal/Float | NO | Range: `1000.0 <= unit_price <= 200000.0` (IDR) | `15000.0` |
| `total_amount` | Decimal/Float | NO | Formula: `quantity * unit_price` | `30000.0` |
| `payment_method`| String | NO | Enum: `QRIS`, `KTM_PAY`, `CASH`, `BANK_TRANSFER` | `"QRIS"` |
| `payment_status`| String | NO | Enum: `SUCCESS`, `PENDING`, `FAILED` | `"SUCCESS"` |
| `source_channel`| String | NO | Enum: `REST_API`, `CSV_BATCH`, `KAFKA_STREAM` | `"REST_API"` |

---

## 3. Skema Ingestion Spesifik Layer 1

### 3.1 Mock REST API Payload (`GET /api/v1/transactions`)
Response berbentuk JSON object dengan wrapper metadata:

```json
{
  "status": "success",
  "generated_at": "2026-11-21T13:45:00Z",
  "total_records": 100,
  "data": [
    {
      "transaction_id": "TXN-20261121-00101",
      "timestamp": "2026-11-21T05:30:12Z",
      "student_id": "STD-2024-001",
      "student_name": "Rizky Pratama",
      "campus_major": "Sains Data Terapan",
      "canteen_stall_id": "STALL-01",
      "canteen_stall_name": "Warung Soto Lamongan",
      "item_name": "Soto Ayam Komplit",
      "item_category": "FOOD",
      "quantity": 1,
      "unit_price": 18000.0,
      "total_amount": 18000.0,
      "payment_method": "QRIS",
      "payment_status": "SUCCESS",
      "source_channel": "REST_API"
    }
  ]
}
```

### 3.2 Batch CSV Format (`data/batch/canteen_transactions_*.csv`)
- **Delimiter**: `,` (Comma)
- **Line Terminator**: `\n` (Unix)
- **Header Line**: WAJIB ada di baris pertama
- **Quote Character**: `"` (Double quote untuk teks berspasi/koma)

**Header Contoh**:
```csv
transaction_id,timestamp,student_id,student_name,campus_major,canteen_stall_id,canteen_stall_name,item_name,item_category,quantity,unit_price,total_amount,payment_method,payment_status,source_channel
TXN-20261121-00201,2026-11-21T06:12:00Z,STD-2024-015,Nur Hidayah,Teknik Informatika,STALL-02,Dapur Mbak Sri,Nasi Goreng Spesial,FOOD,1,16000.0,16000.0,KTM_PAY,SUCCESS,CSV_BATCH
```

### 3.3 Kafka Event Contract
- **Topic Name**: `campusflow.canteen.transactions`
- **Partitions**: `3`
- **Replication Factor**: `1` (Single KRaft Broker)
- **Key**: String (`student_id` untuk memastikan in-order partition per mahasiswa, e.g. `STD-2024-001`)
- **Value**: UTF-8 JSON String (format canonical item di atas)

---

## 4. Data Contract & Assertion Rules (Layer 2 Ingestion Validator)

Menggunakan Pydantic v2 / Great Expectations untuk validasi:

```python
from pydantic import BaseModel, Field, field_validator
from enum import Enum
from datetime import datetime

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

class CanteenTransactionContract(BaseModel):
    transaction_id: str = Field(..., min_length=10, max_length=50)
    timestamp: datetime
    student_id: str = Field(..., pattern=r"^STD-\d{4}-\d{3}$")
    student_name: str = Field(..., min_length=2, max_length=100)
    campus_major: str = Field(..., min_length=2, max_length=100)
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

    @field_validator("total_amount")
    @classmethod
    def validate_total_amount(cls, v, info):
        # Memastikan total_amount == quantity * unit_price (toleransi floating point 0.01)
        data = info.data
        if "quantity" in data and "unit_price" in data:
            expected = round(data["quantity"] * data["unit_price"], 2)
            if abs(v - expected) > 0.01:
                raise ValueError(f"total_amount {v} does not match quantity * unit_price ({expected})")
        return v
```

**Perlakuan Rekor Gagal (Dead-Letter / Quarantine)**:
- Rekor yang lolos validasi -> dialirkan ke **Bronze/Silver Delta Lake**.
- Rekor yang gagal validasi -> disimpan ke `s3://campusflow/quarantine/invalid_transactions/YYYY-MM-DD/` bersama pesan error validasinya untuk audit dan memicu Webhook Alert jika melebihi threshold error.

---

## 5. Storage Schemas (Delta Lake)

### 5.1 Bronze Table: `bronze_canteen_transactions`
Lokasi: `s3a://campusflow/delta/bronze_canteen_transactions`
Menyimpan data mentah gabungan 3 saluran dengan tambahan metadata audit pipeline:
- Semua kolom Canonical Transaction.
- `_ingested_at`: Timestamp UTC saat data dimasukkan ke Bronze.
- `_raw_source_file`: Nama file sumber atau Kafka offset.
- `_pipeline_batch_id`: UUID run pipeline Airflow.

### 5.2 Silver Table: `silver_canteen_transactions`
Lokasi: `s3a://campusflow/delta/silver_canteen_transactions`
Tabel hasil pembersihan, deduplikasi, dan standarisasi:
- Deduplikasi berdasarkan `transaction_id` (mengambil record terakhir jika ada update).
- Hanya transaksi dengan `payment_status` valid.
- Normalisasi tipe data: `timestamp` bertipe `TimestampType`, `total_amount` bertipe `DecimalType(12, 2)`.
- Partisi Delta: `date(timestamp)` untuk optimasi query time-travel & partition pruning.

---

## 6. Analytical Star Schema (PostgreSQL `warehouse_db` - Gold Layer)

Layer Gold dimodelkan menggunakan dbt di database `warehouse_db` (schema: `public` atau `gold`).

```
           +-----------------------------+
           |     dim_canteen_stalls      |
           +-----------------------------+
           | PK  stall_key               |
           |     canteen_stall_id        |
           |     canteen_stall_name      |
           +--------------+--------------+
                          |
+----------------------+  |  +-----------------------------+
|     dim_students     |  |  |     dim_payment_methods     |
+----------------------+  |  +-----------------------------+
| PK  student_key      |  |  | PK  payment_method_key      |
|     student_id       |  |  |     payment_method_code     |
|     student_name     |  |  |     payment_method_name     |
|     campus_major     |  |  +--------------+--------------+
+----------+-----------+  |                 |
           |              |                 |
           |       +------+------+          |
           +-----> |     fct_    | <--------+
                   | transactions|
           +-----> |             | <--------+
           |       +------+------+          |
+----------+-----------+  |  +--------------+--------------+
|       dim_date       |  |  |   agg_daily_stall_revenue   |
+----------------------+  |  +-----------------------------+
| PK  date_key         |  |  | PK  agg_key                 |
|     full_date        |  |  | FK  date_key                |
|     day_of_week      |  |  | FK  stall_key               |
|     month_name       |  |  |     total_orders            |
|     year             |  |  |     gross_revenue           |
|     is_weekend       |  |  +-----------------------------+
+----------------------+  |
```

### DDL Lengkap PostgreSQL:
```sql
CREATE SCHEMA IF NOT EXISTS gold;

-- 1. Dimension: Students
CREATE TABLE IF NOT EXISTS gold.dim_students (
    student_key SERIAL PRIMARY KEY,
    student_id VARCHAR(50) UNIQUE NOT NULL,
    student_name VARCHAR(100) NOT NULL,
    campus_major VARCHAR(100) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 2. Dimension: Canteen Stalls
CREATE TABLE IF NOT EXISTS gold.dim_canteen_stalls (
    stall_key SERIAL PRIMARY KEY,
    canteen_stall_id VARCHAR(50) UNIQUE NOT NULL,
    canteen_stall_name VARCHAR(100) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 3. Dimension: Payment Methods
CREATE TABLE IF NOT EXISTS gold.dim_payment_methods (
    payment_method_key SERIAL PRIMARY KEY,
    payment_method_code VARCHAR(30) UNIQUE NOT NULL,
    payment_method_name VARCHAR(50) NOT NULL
);

-- 4. Dimension: Date
CREATE TABLE IF NOT EXISTS gold.dim_date (
    date_key INT PRIMARY KEY, -- format YYYYMMDD, e.g. 20261121
    full_date DATE NOT NULL,
    day_of_week INT NOT NULL,
    day_name VARCHAR(20) NOT NULL,
    month INT NOT NULL,
    month_name VARCHAR(20) NOT NULL,
    year INT NOT NULL,
    is_weekend BOOLEAN NOT NULL
);

-- 5. Fact Table: Canteen Transactions
CREATE TABLE IF NOT EXISTS gold.fct_canteen_transactions (
    transaction_key BIGSERIAL PRIMARY KEY,
    transaction_id VARCHAR(50) UNIQUE NOT NULL,
    date_key INT REFERENCES gold.dim_date(date_key),
    student_key INT REFERENCES gold.dim_students(student_key),
    stall_key INT REFERENCES gold.dim_canteen_stalls(stall_key),
    payment_method_key INT REFERENCES gold.dim_payment_methods(payment_method_key),
    item_name VARCHAR(100) NOT NULL,
    item_category VARCHAR(30) NOT NULL,
    quantity INT NOT NULL,
    unit_price NUMERIC(12, 2) NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL,
    payment_status VARCHAR(20) NOT NULL,
    source_channel VARCHAR(30) NOT NULL,
    transaction_timestamp TIMESTAMP NOT NULL
);

-- 6. Aggregate Table: Daily Stall Revenue
CREATE TABLE IF NOT EXISTS gold.agg_daily_stall_revenue (
    date_key INT REFERENCES gold.dim_date(date_key),
    stall_key INT REFERENCES gold.dim_canteen_stalls(stall_key),
    total_orders INT NOT NULL,
    total_items_sold INT NOT NULL,
    gross_revenue NUMERIC(15, 2) NOT NULL,
    successful_revenue NUMERIC(15, 2) NOT NULL,
    PRIMARY KEY (date_key, stall_key)
);
```
