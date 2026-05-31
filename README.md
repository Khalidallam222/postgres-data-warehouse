# PostgreSQL Data Warehouse — Complete A-to-Z Playbook

> A step-by-step reproduction guide covering every phase: environment setup, schema creation, data generation, profiling, transformation, loading, optimization, and testing.

---

## Table of Contents

1. [Environment Setup](#1-environment-setup)
2. [Database Setup — OLTP & DWH](#2-database-setup)
3. [Generate Messy Source Data](#3-generate-messy-source-data)
4. [Profile the Data (EDA)](#4-profile-the-data)
5. [Transform the CSV Data](#5-transform-the-csv-data)
6. [Transform the OLTP Data](#6-transform-the-oltp-data)
7. [Load the Data Warehouse](#7-load-the-data-warehouse)
8. [Optimize the Warehouse](#8-optimize-the-warehouse)
9. [Test & Validate](#9-test--validate)
10. [Full Script Execution Order](#10-full-script-execution-order)

---

## 1. Environment Setup

### 1.1 Install PostgreSQL

```bash
sudo apt update && sudo apt install postgresql postgresql-contrib -y
```

Start the service and verify:

```bash
sudo systemctl start postgresql
sudo systemctl enable postgresql
psql --version
```

### 1.2 Set the postgres User Password

```bash
sudo -u postgres psql
```

Inside the psql shell:

```sql
ALTER USER postgres WITH PASSWORD 'admin123';
\q
```

### 1.3 Install Python & pip

```bash
sudo apt install python3 python3-pip python3-venv -y
```

### 1.4 Create a Virtual Environment

```bash
python3 -m venv dwh_env
source dwh_env/bin/activate
```

### 1.5 Install Python Libraries

```bash
pip install pandas sqlalchemy psycopg2-binary faker pytz
```

> **Note:** Every time you open a new terminal session, re-activate the environment with `source dwh_env/bin/activate` before running any script.

---

## 2. Database Setup

You need **two separate databases**: one OLTP (operational) and one DWH (analytical).

### 2.1 Connect to PostgreSQL

```bash
sudo -u postgres psql
```

### 2.2 Create Both Databases

```sql
CREATE DATABASE retail_oltp;
CREATE DATABASE retail_dw;
\q
```

### 2.3 Create the OLTP Schema

Connect to the OLTP database:

```bash
psql -U postgres -h localhost -d retail_oltp
```

Create the customers table:

```sql
CREATE TABLE customers (
    id        SERIAL PRIMARY KEY,
    name      VARCHAR(100),
    email     VARCHAR(100) UNIQUE,
    region    VARCHAR(50),
    created_at DATE
);
\q
```

### 2.4 Create the DWH Schema (Star Schema)

Connect to the data warehouse:

```bash
psql -U postgres -h localhost -d retail_dw
```

Create all four tables in order:

```sql
-- 1. Date Dimension
CREATE TABLE dim_date (
    date_id          SERIAL PRIMARY KEY,
    date             DATE NOT NULL,
    year             INT NOT NULL,
    month            INT NOT NULL,
    month_name       VARCHAR(20) NOT NULL,
    quarter          INT NOT NULL,
    quarter_name     VARCHAR(20) NOT NULL,
    day_of_week      INT NOT NULL,
    day_of_week_name VARCHAR(20) NOT NULL
);

-- 2. Product Dimension
CREATE TABLE dim_product (
    product_id   SERIAL PRIMARY KEY,
    product_name VARCHAR(100) NOT NULL,
    category     VARCHAR(50) NOT NULL,
    price        DECIMAL(10,2) NOT NULL,
    created_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 3. Customer Dimension
CREATE TABLE dim_customer (
    customer_id   SERIAL PRIMARY KEY,
    customer_name VARCHAR(100),
    email         VARCHAR(100) UNIQUE NOT NULL,
    region        VARCHAR(50),
    signup_date   DATE
);

-- 4. Fact Table
CREATE TABLE fact_sales (
    sale_id        SERIAL PRIMARY KEY,
    date_id        INT NOT NULL REFERENCES dim_date(date_id),
    product_id     INT NOT NULL REFERENCES dim_product(product_id),
    customer_id    INT NOT NULL REFERENCES dim_customer(customer_id),
    quantity       INT NOT NULL CHECK (quantity > 0),
    revenue        DECIMAL(10,2) NOT NULL CHECK (revenue >= 0),
    sale_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

\q
```

### Schema Reference

```
DWH STAR SCHEMA
───────────────────────────────────────────
dim_date          fact_sales         dim_product
─────────         ──────────         ───────────
date_id (PK) ◄── date_id (FK)       product_id (PK)
date             product_id (FK) ──► product_name
year             customer_id (FK)    category
month            quantity            price
month_name       revenue
quarter          sale_timestamp
quarter_name
day_of_week                          dim_customer
day_of_week_name                     ────────────
                                     customer_id (PK)
                 customer_id (FK) ──► customer_name
                                     email
                                     region
                                     signup_date

OLTP SCHEMA
───────────
customers
─────────
id (PK)
name
email (UNIQUE)
region
created_at
```

---

## 3. Generate Messy Source Data

**Script:** `generate_data.py`

This script generates 50,000 rows of intentionally dirty sales data and saves it to `/tmp/dirty_sales_data.csv`. It injects 5 categories of real-world problems:

| Problem Injected | How |
|---|---|
| Bad dates | 5% of rows get "Yesterday", "Unknown", "N/A", or None |
| Negative quantities | 5% of rows get qty between -5 and 0 |
| Missing emails | 5% of rows get NULL email |
| Inconsistent casing | 5% of regions are ALL CAPS (e.g. "NORTH") |
| Exact duplicate rows | 2,000 random rows are copied and appended |

Run it:

```bash
python3 generate_data.py
```

Expected output:
```
Generating 50,000 rows of raw, messy data...
Injecting duplicate records...
Success! A very messy dataset with 52000 rows has been saved to /tmp/dirty_sales_data.csv
```

It also populates the OLTP `customers` table via `sync_oltp.py`. Run that next:

```bash
python3 sync_oltp.py
```

This extracts unique customers from the CSV, generates fake account creation dates, injects ~5% NULL names, and loads them into `retail_oltp.customers`.

Expected output:
```
Success! XXXX customers have been successfully loaded into the retail_oltp database.
```

---

## 4. Profile the Data

Before writing a single transformation, you **profile** the data to understand its exact vulnerabilities. This is what separates a proactive data engineer from a reactive one.

### 4.1 Profile the CSV

**Script:** `profile_data.py`

```bash
python3 profile_data.py
```

**What it checks and what to expect:**

| Check | Expected Finding |
|---|---|
| Exact row duplicates | ⚠️ 2,000 duplicate rows |
| Missing values | ⚠️ ~1,311 missing `sale_date`, ~2,601 missing `email` |
| Data type mismatches | ⚠️ ~1,383 invalid date strings ("Unknown", "Yesterday") |
| Categorical inconsistencies | ⚠️ "NORTH", "WEST" etc. mixed with title-case |
| Mathematical impossibilities | 🚨 Negative `quantity` (min: -5), negative `revenue` |

### 4.2 Profile the OLTP Database

**Script:** `profile_oltp.py`

```bash
python3 profile_oltp.py
```

**What it checks and what to expect:**

| Check | Expected Finding |
|---|---|
| Pandas schema info | Shows column types, non-null counts |
| Missing names | ⚠️ ~5% of customers have NULL name |
| Duplicate emails | ✅ Zero duplicates (UNIQUE constraint working) |
| Date timeline | Shows oldest and newest `created_at` dates |

> **Key insight:** The OLTP database prevents structural problems (duplicate emails, wrong types) but **cannot** prevent business-logic problems (NULL names, inconsistent casing). You must handle both.

---

## 5. Transform the CSV Data

**Script:** `transform.py`

The transformation follows a strict order — **reduce first, then transform**. This is the Senior Data Engineer's philosophy: don't waste CPU formatting rows you're about to delete.

```bash
python3 transform.py
```

### The 5-Phase Pipeline

**Phase 1 — The Purge** (drop before doing anything else)
- Drop 2,000 exact duplicate rows → `df.drop_duplicates()`
- Drop ~2,601 rows missing `email` → `df.dropna(subset=['email'])`

**Phase 2 — Type Casting** (coerce, don't crash)
- Convert `sale_date` to datetime; "Yesterday" and "Unknown" become `NaT` → `errors='coerce'`
- Convert `price` and `quantity` to numeric; bad values become `NaN`

**Phase 3 — Business Logic Filtering**
- Drop rows where `sale_date`, `price`, or `quantity` are now `NaT`/`NaN`
- Drop rows where `quantity <= 0` (returns and glitches)

**Phase 4 — String Manipulation**
- Standardize `region` and `category` to Title Case + strip whitespace
- "NORTH" → "North", "North " → "North"

**Phase 5 — Calculations & Timestamping**
- Strip time from `sale_date`, keeping only `YYYY-MM-DD`
- Recalculate `revenue = price * quantity` to guarantee math accuracy

**Output:** `/tmp/clean_sales_data.csv`

Expected output:
```
Starting row count: 52000
✅ SUCCESS! Pipeline complete.
Final clean row count: ~44000
Pristine data saved to: /tmp/clean_sales_data.csv
```

---

## 6. Transform the OLTP Data

**Script:** `transform_oltp.py`

The OLTP transformation is shorter because the database constraints already did half the work.

```bash
python3 transform_oltp.py
```

### Key Difference: Imputation over Deletion

| Source | Strategy | Why |
|---|---|---|
| CSV (missing email) | **Drop** the row | Row is useless — can't join to anything |
| OLTP (missing name) | **Fill** with "Unknown Customer" | Deleting would orphan their sales records |

### The 2-Phase Pipeline

**Phase 1 — Handling Missing Names**
- Fill NULL `name` with "Unknown Customer" → `df['name'].fillna('Unknown Customer')`

**Phase 2 — Type Casting & Formatting**
- Convert `created_at` string → strict date format
- Title-case and strip `region` (even databases can't fully trust web app inputs)

**Output:** `/tmp/clean_customers_data.csv`

Expected output:
```
✅ SUCCESS! Pipeline complete.
Final clean row count: XXXX
Pristine data saved to: /tmp/clean_customers_data.csv
```

---

## 7. Load the Data Warehouse

**Script:** `load_warehouse.py`

This is the final ETL stage. It maps foreign keys and physically inserts data into the star schema. Dimensions must be loaded **before** the fact table.

```bash
python3 load_warehouse.py
```

### The 5-Phase Load

**Phase 1 — Load `dim_date`**

Uses PostgreSQL's native `generate_series` to produce every date from 2020-01-01 to 2030-12-31. No CSV needed — the database generates it internally.

**Phase 2 — Load `dim_customer`**

Reads `/tmp/clean_customers_data.csv`. Renames OLTP columns to DWH column names:

| OLTP column | DWH column |
|---|---|
| `id` | `customer_id` |
| `name` | `customer_name` |
| `created_at` | `signup_date` |

Deduplicates on `email` before inserting to prevent cartesian explosion during the fact table merge.

**Phase 3 — Extract & Load `dim_product`**

Products don't have their own source table — they're extracted from the sales CSV. Groups by `product_name` and `category`, takes the `max()` price (handles price changes over time). PostgreSQL auto-assigns the `product_id` serial keys.

**Phase 4 — Map Foreign Keys (The Critical Step)**

This is where text gets swapped for integer IDs:

```
df_sales: "Laptop" + "john@email.com" + "2023-05-15"
              ↓ merge              ↓ merge           ↓ merge
db_products: product_id=1   db_customers: customer_id=42   db_dates: date_id=1231
              ↓
fact_sales row: date_id=1231, customer_id=42, product_id=1, quantity=2, revenue=1999.98
```

Uses `how='inner'` merge — this mathematically guarantees no orphaned records in the fact table.

**Phase 5 — Load `fact_sales`**

Drops all text columns. Only integers, decimals, and timestamps go into the fact table. Loaded in chunks of 10,000 rows to prevent memory crashes.

Expected output:
```
✅ dim_date populated successfully.
✅ Loaded XXXX UNIQUE customers into dim_customer.
✅ Extracted and loaded 5 unique products into dim_product.
✅ SUCCESS! ~44000 transactions loaded into fact_sales.
ETL Pipeline Execution Complete. The Data Warehouse is ready for querying.
```

---

## 8. Optimize the Warehouse

Connect to the DWH:

```bash
psql -U postgres -h localhost -d retail_dw
```

### 8.1 Build Indexes

Indexes create a "glossary" so PostgreSQL doesn't scan every row for every query.

```sql
-- Index foreign keys in the fact table (speeds up all JOIN operations)
CREATE INDEX idx_fact_sales_date     ON fact_sales(date_id);
CREATE INDEX idx_fact_sales_customer ON fact_sales(customer_id);
CREATE INDEX idx_fact_sales_product  ON fact_sales(product_id);

-- Index dimension columns analysts filter by most often
CREATE INDEX idx_dim_date_year         ON dim_date(year);
CREATE INDEX idx_dim_product_category  ON dim_product(category);
CREATE INDEX idx_dim_customer_region   ON dim_customer(region);
```

### 8.2 Run ANALYZE (The Brain Upgrade)

Without this, PostgreSQL's query planner doesn't know the indexes exist.

```sql
ANALYZE VERBOSE fact_sales;
ANALYZE VERBOSE dim_customer;
ANALYZE VERBOSE dim_product;
ANALYZE VERBOSE dim_date;
```

### 8.3 Partitioning (For Future Scale)

> **Do not implement this yet.** Partitioning adds overhead that slows down tables under ~10 million rows. Save this script for when you scale.

When your fact table crosses 10–50 million rows, run this to replace it with a partitioned version:

```sql
DROP TABLE fact_sales;

CREATE TABLE fact_sales (
    sale_id        SERIAL,
    date_id        INT NOT NULL REFERENCES dim_date(date_id),
    product_id     INT NOT NULL REFERENCES dim_product(product_id),
    customer_id    INT NOT NULL REFERENCES dim_customer(customer_id),
    quantity       INT NOT NULL CHECK (quantity > 0),
    revenue        DECIMAL(10,2) NOT NULL CHECK (revenue >= 0),
    sale_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) PARTITION BY RANGE (sale_timestamp);

-- Create one child table per month
CREATE TABLE fact_sales_2023_01 PARTITION OF fact_sales
    FOR VALUES FROM ('2023-01-01') TO ('2023-02-01');

CREATE TABLE fact_sales_2023_02 PARTITION OF fact_sales
    FOR VALUES FROM ('2023-02-01') TO ('2023-03-01');

-- Continue for each month as needed...
```

**Why partitioning is powerful at scale:**
- Query pruning: a filter on January only reads January's physical file — all other months are ignored
- Instant archiving: `DROP TABLE fact_sales_2018_01` removes an entire year of data in milliseconds

---

## 9. Test & Validate

Connect to the DWH:

```bash
psql -U postgres -h localhost -d retail_dw
```

### 9.1 Data Accuracy — The Reconciliation Test

**Step A:** Get the total revenue from the clean CSV (in terminal):

```bash
python3 -c "import pandas as pd; print('CSV Total:', pd.read_csv('/tmp/clean_sales_data.csv')['revenue'].sum())"
```

**Step B:** Get the total revenue from the warehouse (in psql):

```sql
SELECT SUM(revenue) AS dw_total_revenue FROM fact_sales;
```

✅ **These two numbers must match exactly.** If they do, not a single dollar was lost in the ETL.

### 9.2 Query Performance — Proving the Indexes

Use `EXPLAIN ANALYZE` to print a performance receipt for a query:

```sql
EXPLAIN ANALYZE
SELECT
    c.customer_name,
    c.region,
    SUM(f.revenue) AS total_spent
FROM fact_sales f
JOIN dim_customer c ON f.customer_id = c.customer_id
GROUP BY c.customer_name, c.region
ORDER BY total_spent DESC
LIMIT 5;
```

Look for `Execution Time` at the bottom of the output. With indexes and ANALYZE, this should run in single-digit milliseconds.

### 9.3 Orphan Check — Data Integrity

**Check 1:** No fact records pointing to a missing date:

```sql
SELECT COUNT(*) AS orphaned_dates
FROM fact_sales f
LEFT JOIN dim_date d ON f.date_id = d.date_id
WHERE d.date_id IS NULL;
-- Must return: 0
```

**Check 2:** No negative revenue or invalid quantities:

```sql
SELECT COUNT(*) AS invalid_financials
FROM fact_sales
WHERE revenue < 0 OR quantity <= 0;
-- Must return: 0
```

### 9.4 Bonus Analytics Queries

Monthly sales by product category:

```sql
SELECT
    d.year,
    d.month_name,
    p.category,
    SUM(f.quantity)  AS total_quantity,
    SUM(f.revenue)   AS total_revenue
FROM fact_sales f
JOIN dim_date    d ON f.date_id    = d.date_id
JOIN dim_product p ON f.product_id = p.product_id
WHERE d.year = 2024
GROUP BY d.year, d.month_name, p.category
ORDER BY d.month, total_revenue DESC;
```

Top 5 customers by revenue:

```sql
SELECT
    c.customer_name,
    c.region,
    SUM(f.revenue) AS total_spent
FROM fact_sales f
JOIN dim_customer c ON f.customer_id = c.customer_id
GROUP BY c.customer_name, c.region
ORDER BY total_spent DESC
LIMIT 5;
```

---

## 10. Full Script Execution Order

Run every script in exactly this sequence:

```
STEP 1  →  python3 generate_data.py        # Create /tmp/dirty_sales_data.csv
STEP 2  →  python3 sync_oltp.py            # Populate retail_oltp.customers
STEP 3  →  python3 profile_data.py         # Audit the CSV — understand the dirt
STEP 4  →  python3 profile_oltp.py         # Audit the OLTP DB — understand the gaps
STEP 5  →  python3 transform.py            # Clean CSV → /tmp/clean_sales_data.csv
STEP 6  →  python3 transform_oltp.py       # Clean OLTP → /tmp/clean_customers_data.csv
STEP 7  →  python3 load_warehouse.py       # Load all dimensions + fact table
STEP 8  →  psql (run index + ANALYZE SQL)  # Optimize
STEP 9  →  psql (run test queries)         # Validate
```

### Quick Reset (Start Over Cleanly)

If you need to wipe and redo everything:

```bash
# In psql:
DROP DATABASE retail_dw;
DROP DATABASE retail_oltp;
CREATE DATABASE retail_dw;
CREATE DATABASE retail_oltp;
# Then re-run the schema creation SQL from Section 2
# Then re-run all scripts from Step 1
```

---

## Cheat Sheet — Key Concepts

| Concept | One-line summary |
|---|---|
| Star Schema | One fat fact table surrounded by small dimension tables |
| Fact table | Numbers and IDs only — quantity, revenue, foreign keys |
| Dimension table | Descriptive text — names, categories, dates |
| ETL | Extract (pull raw data) → Transform (clean it) → Load (insert it) |
| Profiling | Auditing data before transforming — find the dirt first |
| Imputation | Filling NULLs with a placeholder instead of dropping the row |
| INNER JOIN / merge | Only keeps rows that match in both tables — prevents orphans |
| B-Tree Index | A glossary that lets Postgres jump directly to matching rows |
| ANALYZE | Updates Postgres's query planner so it actually uses the indexes |
| Partitioning | Splitting a huge table into monthly physical files — use at 10M+ rows |
| EXPLAIN ANALYZE | Prints a performance receipt showing how a query actually ran |

---

*Built on PostgreSQL 15 · Python 3 · pandas · SQLAlchemy · psycopg2 · Faker · pytz*
