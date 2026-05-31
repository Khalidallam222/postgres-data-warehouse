from dotenv import load_dotenv
import os
load_dotenv()

import pandas as pd
from sqlalchemy import create_engine, text
import pytz
from datetime import datetime


DB_URL_OLTP = f"postgresql://{os.getenv('DB_USER')}:{os.getenv('DB_PASSWORD')}@{os.getenv('DB_HOST')}:{os.getenv('DB_PORT')}/retail_oltp"
DB_URL_DWH  = f"postgresql://{os.getenv('DB_USER')}:{os.getenv('DB_PASSWORD')}@{os.getenv('DB_HOST')}:{os.getenv('DB_PORT')}/retail_dw"

print("Connecting to Data Warehouse...")
# Replace with your actual database credentials
engine_dw = create_engine(DB_URL_DWH)

# ==========================================
# PHASE 1: LOAD DIM_DATE
# ==========================================
print("\n--- 1. Generating Date Dimension ---")
# We use PostgreSQL's native generate_series to build dates from 2020 to 2030
date_sql = """
INSERT INTO dim_date (date, year, month, month_name, quarter, quarter_name, day_of_week, day_of_week_name)
SELECT 
    datum AS date,
    EXTRACT(YEAR FROM datum) AS year,
    EXTRACT(MONTH FROM datum) AS month,
    TO_CHAR(datum, 'Month') AS month_name,
    EXTRACT(QUARTER FROM datum) AS quarter,
    'Q' || EXTRACT(QUARTER FROM datum) AS quarter_name,
    EXTRACT(ISODOW FROM datum) AS day_of_week,
    TO_CHAR(datum, 'Day') AS day_of_week_name
FROM generate_series('2020-01-01'::date, '2030-12-31'::date, '1 day'::interval) AS datum
"""
with engine_dw.begin() as conn:
    conn.execute(text(date_sql))
print("✅ dim_date populated successfully.")

# ==========================================
# PHASE 2: LOAD DIM_CUSTOMER
# ==========================================
print("\n--- 2. Loading Customer Dimension ---")
df_customers = pd.read_csv('/tmp/clean_customers_data.csv')

# Translate OLTP column names to Data Warehouse column names
df_customers = df_customers.rename(columns={
    'id': 'customer_id',
    'name': 'customer_name',
    'created_at': 'signup_date'
})

# NEW FIX: The Master Deduplication
# Keep only the first instance of every email to prevent cartesian explosions
df_customers = df_customers.drop_duplicates(subset=['email'])

df_customers.to_sql('dim_customer', engine_dw, if_exists='append', index=False)
print(f"✅ Loaded {len(df_customers)} UNIQUE customers into dim_customer.")

# ==========================================
# PHASE 3: EXTRACT & LOAD DIM_PRODUCT
# ==========================================
print("\n--- 3. Loading Product Dimension ---")
df_sales = pd.read_csv('/tmp/clean_sales_data.csv')

# Extract unique products and take the max price if prices changed over time
df_products = df_sales[['product_name', 'category', 'price']]
df_products = df_products.groupby(['product_name', 'category'], as_index=False).max()

# Load into the database. PostgreSQL will automatically generate the 'product_id' Serial Keys!
df_products.to_sql('dim_product', engine_dw, if_exists='append', index=False)
print(f"✅ Extracted and loaded {len(df_products)} unique products into dim_product.")


# ==========================================
# PHASE 4: THE MAPPING (BUILDING THE FACT TABLE)
# ==========================================
print("\n--- 4. Mapping Foreign Keys for Fact Table ---")

# Step A: Read the generated IDs back from the Data Warehouse
db_customers = pd.read_sql("SELECT customer_id, email FROM dim_customer", engine_dw)
db_products = pd.read_sql("SELECT product_id, product_name FROM dim_product", engine_dw)
db_dates = pd.read_sql("SELECT date_id, date AS sale_date FROM dim_date", engine_dw)

# Step B: Standardize date formats BEFORE merging to guarantee a perfect match
# FIX: We format df_sales because fact_sales doesn't exist yet!
df_sales['sale_date'] = pd.to_datetime(df_sales['sale_date']).dt.date
db_dates['sale_date'] = pd.to_datetime(db_dates['sale_date']).dt.date

# Step C: Swap the text in our Sales DataFrame for the Database IDs using Pandas MERGE
print("Mapping Customer IDs...")
# FIX: Start the merge chain using df_sales
fact_sales = df_sales.merge(db_customers, on='email', how='inner')

print("Mapping Product IDs...")
fact_sales = fact_sales.merge(db_products, on='product_name', how='inner')

print("Mapping Date IDs...")
fact_sales = fact_sales.merge(db_dates, on='sale_date', how='inner')
myt_timezone = pytz.timezone('Africa/Cairo')
fact_sales['sale_timestamp'] = datetime.now(myt_timezone).strftime('%Y-%m-%d %H:%M:%S')
# Step D: Drop all the dimension text columns! The Fact table only wants numbers/IDs.
fact_sales = fact_sales[['date_id', 'customer_id', 'product_id', 'quantity', 'revenue', 'sale_timestamp']]

# ==========================================
# PHASE 5: LOAD FACT_SALES
# ==========================================
print("\n--- 5. Loading Fact Table ---")
# Use chunksize to prevent memory crashes on large datasets
fact_sales.to_sql('fact_sales', engine_dw, if_exists='append', index=False, chunksize=10000)

print(f"✅ SUCCESS! {len(fact_sales)} transactions loaded into fact_sales.")
print("ETL Pipeline Execution Complete. The Data Warehouse is ready for querying.")
