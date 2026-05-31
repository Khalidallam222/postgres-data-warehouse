import pandas as pd
import random
from faker import Faker

fake = Faker()

# Our mock product catalog
products = [
    {"name": "Laptop", "category": "Electronics", "price": 999.99},
    {"name": "Mouse", "category": "Electronics", "price": 25.50},
    {"name": "Desk", "category": "Furniture", "price": 199.00},
    {"name": "Coffee Maker", "category": "Appliances", "price": 45.00},
    {"name": "T-Shirt", "category": "Clothing", "price": 15.99}
]

print("Generating 50,000 rows of raw, messy data...")
data = []

# Loop 50,000 times to create our base data
for _ in range(50000):
    prod = random.choice(products)
    
    # 1. INJECT BAD DATES: 5% chance the date is completely invalid text
    if random.random() < 0.05:
        sale_date = random.choice(["Yesterday", "Unknown", "N/A", None])
    else:
        sale_date = fake.date_between(start_date='-1y', end_date='today').isoformat()

    # 2. INJECT BAD QUANTITIES: 5% chance someone returned an item (negative qty) or glitch (0 qty)
    if random.random() < 0.05:
        qty = random.randint(-5, 0)
    else:
        qty = random.randint(1, 10)

    # 3. INJECT MISSING DATA: 5% chance the customer didn't provide an email
    email = None if random.random() < 0.05 else fake.email()
    
    # 4. INJECT INCONSISTENT CASING: 5% chance the region is typed in ALL CAPS
    region = random.choice(["North", "South", "East", "West"])
    if random.random() < 0.05:
        region = region.upper()

    revenue = round(prod["price"] * qty, 2)

    data.append({
        "sale_date": sale_date,
        "product_name": prod["name"],
        "category": prod["category"],
        "price": prod["price"],
        "customer_name": fake.name(),
        "email": email,
        "region": region,
        "quantity": qty,
        "revenue": revenue
    })

# Convert our list into a Pandas DataFrame
df = pd.DataFrame(data)

# 5. INJECT EXACT DUPLICATES: Copy 2,000 random rows and stick them at the bottom
print("Injecting duplicate records...")
duplicates = df.sample(n=2000)
df = pd.concat([df, duplicates], ignore_index=True)

# Shuffle the entire dataset so the duplicates and errors are mixed everywhere
df = df.sample(frac=1).reset_index(drop=True)

# Save the messy data to our /tmp/ folder
output_path = '/tmp/dirty_sales_data.csv'
df.to_csv(output_path, index=False)

print(f"Success! A very messy dataset with {len(df)} rows has been saved to {output_path}")
