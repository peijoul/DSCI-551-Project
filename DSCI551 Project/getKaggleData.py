
"""
import kagglehub

# Download latest version
path = kagglehub.dataset_download("thedevastator/unlock-profits-with-e-commerce-sales-data", output_dir='./data')

print("Path to dataset files:", path)
"""

import duckdb
print("duckDB version:",  duckdb.__version__)

# test duckDB
con = duckdb.connect()

result = con.execute("""
    SELECT 1 + 1 AS test_result
""").fetchall()

print(result)