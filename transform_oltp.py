import pandas as pd
from sqlalchemy import create_engine

from dotenv import load_dotenv
import os
load_dotenv()

DB_URL_OLTP = f"postgresql://{os.getenv('DB_USER')}:{os.getenv('DB_PASSWORD')}@{os.getenv('DB_HOST')}:{os.getenv('DB_PORT')}/retail_oltp"
DB_URL_DWH  = f"postgresql://{os.getenv('DB_USER')}:{os.getenv('DB_PASSWORD')}@{os.getenv('DB_HOST')}:{os.getenv('DB_PORT')}/retail_dw"


print("1. Extracting data from OLTP Database...")
# Connect to the source database
engine = create_engine(DB_URL_OLTP)
df = pd.read_sql("SELECT * FROM customers", engine)
print(f"Starting row count: {len(df)}")

# ==========================================
# PHASE 1: HANDLING MISSING DATA (IMPUTATION)
# ==========================================
print("\nApplying Phase 1: Handling Missing Names...")
# We DO NOT drop these rows. We fill the empty cells so the database doesn't complain.
df['name'] = df['name'].fillna('Unknown Customer')
# ==========================================
# PHASE 2: TYPE CASTING & FORMATTING
# ==========================================
print("Applying Phase 2: Formatting and Type Casting...")
# The profiler showed 'created_at' as an 'object' (string). We force it into a strict Date format.
df['created_at'] = pd.to_datetime(df['created_at']).dt.date

# Even though it's a database, never trust that the web app enforced casing rules!
df['region'] = df['region'].str.title().str.strip()

# ==========================================
# EXPORT
# ==========================================
output_path = '/tmp/clean_customers_data.csv'
df.to_csv(output_path, index=False)

print(f"\n✅ SUCCESS! Pipeline complete.")
print(f"Final clean row count: {len(df)}")
print(f"Pristine data saved to: {output_path}")
