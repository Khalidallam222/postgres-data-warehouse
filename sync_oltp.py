import pandas as pd
from sqlalchemy import create_engine
import random
from faker import Faker

from dotenv import load_dotenv
import os
load_dotenv()

DB_URL_OLTP = f"postgresql://{os.getenv('DB_USER')}:{os.getenv('DB_PASSWORD')}@{os.getenv('DB_HOST')}:{os.getenv('DB_PORT')}/retail_oltp"
DB_URL_DWH  = f"postgresql://{os.getenv('DB_USER')}:{os.getenv('DB_PASSWORD')}@{os.getenv('DB_HOST')}:{os.getenv('DB_PORT')}/retail_dw"


fake = Faker()

print("1. Reading messy sales data to find our customers...")
df = pd.read_csv('/tmp/dirty_sales_data.csv')

# Extract unique customers based on email. We drop the rows where email is blank 
# because an operational database usually requires an email to create an account!
customers = df.dropna(subset=['email'])[['customer_name', 'email', 'region']].drop_duplicates(subset=['email'])

print(f"2. Found {len(customers)} unique customers. Generating account creation dates...")
# Generate a random account creation date for each customer
customers['created_at'] = [fake.date_between(start_date='-2y', end_date='today') for _ in range(len(customers))]

# Let's inject a little bit of dirty data into our OLTP too! 
# 5% of users refused to provide their real name when signing up.
customers['customer_name'] = customers['customer_name'].apply(lambda x: None if random.random() < 0.05 else x)

# Rename the column to match our OLTP database schema (which uses 'name' instead of 'customer_name')
customers.rename(columns={'customer_name': 'name'}, inplace=True)

print("3. Connecting to the live OLTP Database...")
# Connect using the password we set up earlier!
oltp_engine = create_engine(BD_URL_OLTP)

print("4. Inserting customers into the PostgreSQL operational database...")
# if_exists='append' ensures we add these to the 4 customers we created earlier
customers.to_sql('customers', oltp_engine, if_exists='append', index=False)

print(f"Success! {len(customers)} customers have been successfully loaded into the retail_oltp database.")
