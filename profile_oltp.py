import pandas as pd
from sqlalchemy import create_engine
from dotenv import load_dotenv
import os
load_dotenv()

DB_URL_OLTP = f"postgresql://{os.getenv('DB_USER')}:{os.getenv('DB_PASSWORD')}@{os.getenv('DB_HOST')}:{os.getenv('DB_PORT')}/retail_oltp"
DB_URL_DWH  = f"postgresql://{os.getenv('DB_USER')}:{os.getenv('DB_PASSWORD')}@{os.getenv('DB_HOST')}:{os.getenv('DB_PORT')}/retail_dw"


print("Connecting to the live OLTP database...")
engine = create_engine(DB_URL_OLTP)

print("\n--- 1. PANDAS DAMAGE REPORT ---")
# Pull the whole table into Pandas just like we did with the CSV
df = pd.read_sql("SELECT * FROM customers",engine)
print(df.info())

print("\n--- 2. SQL X-RAY (MISSING DATA) ---")
# Instead of pulling data into Python, let's ask Postgres to count the missing names directly!
missing_names_query = "SELECT COUNT(*) FROM customers WHERE name IS NULL;"
missing_names = pd.read_sql(missing_names_query, engine).iloc[0, 0]
print(f"Alert: Postgres reports {missing_names} customers are missing their names!")


print("\n--- 3. SQL DUPLICATE HUNTER ---")
# Let's ask Postgres if any email address appears more than once.
# A good OLTP database should have a UNIQUE constraint preventing this, but we must verify!
duplicates_query = """
    SELECT email, COUNT(*) as duplicate_count
    FROM customers
    GROUP BY email
    HAVING COUNT(*) > 1;
"""

duplicates = pd.read_sql(duplicates_query, engine)

if len(duplicates) == 0:
     print("Success: Postgres reports ZERO duplicate emails. The database constraints are working!")
else:
     print(f"CRITICAL WARNING: Found {len(duplicates)} duplicate emails!")
     print(duplicates.head())


print("\n--- 4. SQL TIMELINE CHECK ---")
# Let's check the absolute oldest and newest account creation dates

dates_query = "SELECT MIN(created_at) as oldest_account, MAX(created_at) as newest_account FROM customers;"
dates = pd.read_sql(dates_query, engine)
print(dates)
