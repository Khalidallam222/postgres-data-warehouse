import pandas as pd 

# Load your raw data
# (Assuming the file is in /tmp/dirty_sales_data.csv as we used previously)
file_path = '/tmp/dirty_sales_data.csv'
print(f"Loading data from {file_path}...\n")
df = pd.read_csv(file_path)

print(f"--- INITIAL SHAPE: {df.shape[0]} rows, {df.shape[1]} columns ---\n")

# ==========================================
# 1. EXACT ROW DUPLICATES
# ==========================================
print("--- 1. EXACT ROW DUPLICATES ---")
duplicate_count = df.duplicated().sum()
if duplicate_count > 0:
    print(f"⚠️ FOUND: {duplicate_count} exact duplicate rows.")
    # Show a sample of the duplicates
    print(df[df.duplicated(keep=False)].sort_values(by=df.columns.tolist()).head(4))
else:
    print("✅ No exact duplicates found.")
print("\n")

# ==========================================
# 2. MISSING CRITICAL IDENTIFIERS (NULLS)
# ==========================================
print("--- 2. MISSING VALUES (NULLS) ---")

null_counts = df.isnull().sum()
columns_with_nulls = null_counts[null_counts > 0]

if not columns_with_nulls.empty:
    print("⚠️ FOUND MISSING DATA IN THESE COLUMNS:")
    print(columns_with_nulls)
else:
    print("✅ No missing values found in any column.")
print("\n")


# ==========================================
# 3. DATA TYPE MISMATCHES (Hidden Text)
# ==========================================
print("--- 3. DATA TYPE MISMATCHES ---")
# To find text hiding in numeric columns, we try to force the column to numeric.
# If it fails, pandas turns the bad data into 'NaN'. We then hunt down those NaNs.

# Example: Checking the 'price' column (which should be numeric)
if 'price' in df.columns:
    bad_prices = df[pd.to_numeric(df['price'], errors='coerce').isna()]
    if not bad_prices.empty:
        print(f"⚠️ FOUND: {len(bad_prices)} non-numeric values in 'price'.")
        print("Sample of bad data:", bad_prices['price'].unique()[:5])
    else:
        print("✅ 'price' column is cleanly numeric.")


# Example: Checking the 'sale_date' column (which should be a date)
if 'sale_date' in df.columns:
    bad_dates = df[pd.to_datetime(df['sale_date'], errors='coerce').isna()]
    bad_dates = bad_dates.dropna(subset=['sale_date'])
    if not bad_dates.empty:
        print(f"⚠️ FOUND: {len(bad_dates)} invalid date strings in 'sale_date'.")
        print("Sample of bad data:", bad_dates['sale_date'].unique()[:5])
    else:
        print("✅ 'sale_date' column contains valid dates.")
print("\n")


# ==========================================
# 4. CATEGORICAL INCONSISTENCIES
# ==========================================
print("--- 4. CATEGORICAL INCONSISTENCIES ---")
# Look at text columns that should have a fixed set of categories (like 'region' or 'category')
# We print the value counts so you can visually spot casing issues or typos.


text_columns_to_check = ['region', 'category'] # Add any categorical columns here
for col in text_columns_to_check:
     if col in df.columns:
         print(f"Value counts for '{col}':")
         # .head(10) ensures we don't flood the terminal if there are thousands of categories
         print(df[col].value_counts(dropna=False).head(10))
         print("-" * 20)
print("\n")
                        



# ==========================================
# 5. MATHEMATICAL IMPOSSIBILITIES (OUTLIERS)
# ==========================================
print("--- 5. MATHEMATICAL IMPOSSIBILITIES ---")
# Generate summary statistics for all numeric columns
stats = df.describe()

# We specifically look for negative minimums in columns that shouldn't be negative
numeric_cols_to_check = ['quantity', 'revenue', 'price']
found_impossibility = False

for col in numeric_cols_to_check:
    if col in stats.columns:
        min_val = stats.loc['min', col]
        if min_val < 0:
            print(f"🚨 CRITICAL: Found negative minimum value ({min_val}) in '{col}'!")
            found_impossibility = True

if not found_impossibility:
    print("✅ No obvious negative outliers in core numeric columns.")

print("\n--- Summary Statistics ---")
print(stats)


