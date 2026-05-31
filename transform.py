import pandas as pd
from datetime import datetime

print("1. Loading raw data...")
df = pd.read_csv('/tmp/dirty_sales_data.csv')
print(f"Starting row count: {len(df)}")

# ==========================================
# PHASE 1: THE PURGE
# ==========================================
print("\nApplying Phase 1: The Purge...")
# Drop the 2,000 exact duplicates
df = df.drop_duplicates()
# Drop the 2,601 orphaned rows missing emails
df = df.dropna(subset=['email'])

# ==========================================
# PHASE 2: TYPE CASTING
# ==========================================
print("Applying Phase 2: Type Casting...")
# Force 'Yesterday' and 'Unknown' into NaT (Not a Time)
df['sale_date'] = pd.to_datetime(df['sale_date'], errors='coerce')
df['price'] = pd.to_numeric(df['price'], errors='coerce')
df['quantity'] = pd.to_numeric(df['quantity'], errors='coerce')

# ==========================================
# PHASE 3: BUSINESS LOGIC FILTERING
# ==========================================
print("Applying Phase 3: Business Logic...")
# Drop the dates that were originally missing OR turned into NaT in Phase 2
df = df.dropna(subset=['sale_date', 'price', 'quantity'])
# Filter out the negative quantities (-5)
df = df[df['quantity'] > 0]

# ==========================================
# PHASE 4: STRING MANIPULATION
# ==========================================
print("Applying Phase 4: String Formatting...")
# Force 'NORTH' and 'North ' to become a clean 'North'
df['region'] = df['region'].str.title().str.strip()
df['category'] = df['category'].str.title().str.strip()

# ==========================================
# PHASE 5: CALCULATIONS & TIMESTAMPING
# ==========================================
print("Applying Phase 5: Final Calculations...")
# Strip the timestamp leaving just YYYY-MM-DD for the database
df['sale_date'] = df['sale_date'].dt.date
# Recalculate revenue to guarantee the math is accurate
df['revenue'] = df['price'] * df['quantity']

# ==========================================
# EXPORT
# ==========================================
output_path = '/tmp/clean_sales_data.csv'
df.to_csv(output_path, index=False)
print(f"\n✅ SUCCESS! Pipeline complete.")
print(f"Final clean row count: {len(df)}")
print(f"Pristine data saved to: {output_path}")

