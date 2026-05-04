import duckdb
import kagglehub
import os

# ------------------------------------------------------------
# Step 1: Download the e-commerce sales dataset from Kaggle
# ------------------------------------------------------------
# KaggleHub downloads the dataset and returns the local path.
# The dataset will be stored under the specified output directory.
dataset_path = kagglehub.dataset_download(
    "thedevastator/unlock-profits-with-e-commerce-sales-data", output_dir="./data"
)

print("Dataset downloaded to:", dataset_path)

# ------------------------------------------------------------
# Step 2: Connect to DuckDB
# ------------------------------------------------------------
# DuckDB runs in-process, so no external database server is required.
# The database is stored in a local file for reuse across scripts.
con = duckdb.connect("ecommerce.duckdb")

# ------------------------------------------------------------
# Step 3: Load CSV data into DuckDB
# ------------------------------------------------------------
# Select one representative CSV file for analysis.
# DuckDB automatically infers the schema using read_csv_auto.
csv_file = os.path.join(dataset_path, "Amazon Sale Report.csv")

con.execute(f"""
    CREATE OR REPLACE TABLE sales AS
    SELECT *
    FROM read_csv_auto('{csv_file}');
""")

# ------------------------------------------------------------
# Step 4: Verify data loading
# ------------------------------------------------------------
# Check the total number of rows to confirm successful ingestion.
row_count = con.execute("""
    SELECT COUNT(*) FROM sales;
""").fetchone()

print("Data loading completed.")
print("Total number of rows loaded:", row_count[0])

# ------------------------------------------------------------
# Step 5: Inspect inferred schema
# ------------------------------------------------------------
# Display column names and data types inferred by DuckDB.
schema_info = con.execute("""
    DESCRIBE sales;
""").fetchdf()

print("\nInferred schema:")
print(schema_info)

# ------------------------------------------------------------
# Step 6: Close the database connection
# ------------------------------------------------------------
con.close()