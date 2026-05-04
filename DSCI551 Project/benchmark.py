import duckdb
import time
import pandas as pd
from typing import Dict, List, Tuple
import re

# ============================================================
# Connect
# ============================================================
con = duckdb.connect("ecommerce.duckdb")

# enabled profiling in DuckDB to capture execution details
# such as operator usage and runtime.
# The results are exported as a JSON file for analysis.
# We can analyze internal execution behavior and validate performance characteristics.
con.execute("PRAGMA enable_profiling;")
con.execute("PRAGMA profiling_output='duckdb_profile.json';")


# ============================================================
# Helpers
# ============================================================
# Safely quote a string for SQL.
def sql_quote(value: str) -> str:
    return "'" + str(value).replace("'", "''") + "'"


# Run a query multiple times and return average execution time in ms.
def benchmark(label: str, query: str, runs: int = 5) -> float:
    print(f"\n[RUN] {label}")

    times: List[float] = []
    for _ in range(runs):
        start = time.time()
        con.execute(query).fetchall()
        end = time.time()
        times.append(end - start)

    avg_ms = (sum(times) / len(times)) * 1000
    print(f"Avg time: {avg_ms:.2f} ms")
    return avg_ms

# Get the full explain text as one string.
# Using fetchall() is more robust than assuming a specific dataframe layout.
def get_explain_text(query: str, analyze: bool = True) -> str:
    prefix = "EXPLAIN ANALYZE" if analyze else "EXPLAIN"
    result = con.execute(f"{prefix} {query}").fetchall()

    parts = []
    for row in result:
        # Prefer explain_value if available
        if len(row) > 1 and row[1]:
            parts.append(row[1])
        elif len(row) > 0 and row[0]:
            parts.append(row[0])

    return "\n".join(parts)

# DuckDB plan names can vary, so use broader matching instead of exact literals.
# Count how many times major operators appear in DuckDB EXPLAIN text.
# This is more informative than only checking presence/absence.
def summarize_operators(plan_text: str) -> Dict[str, int]:
    text = plan_text.upper()

    def count_token(token: str) -> int:
        return len(re.findall(re.escape(token), text))

    return {
        "TABLE_SCAN": count_token("TABLE_SCAN"),
        "SEQUENTIAL_SCAN_TYPE": count_token("SEQUENTIAL SCAN"),
        "INDEX_SCAN": count_token("INDEX_SCAN") + count_token("INDEX SCAN"),
        "HASH_GROUP_BY": (
            count_token("HASH_GROUP_BY")
            + count_token("PERFECT_HASH_GROUP_BY")
            + count_token("HASH AGGREGATE")
            + count_token("HASH_AGGREGATE")
        ),
        "SORT": count_token("ORDER_BY") + count_token("SORT") + count_token("TOP_N"),
        "FILTER": count_token("FILTER"),
        "PROJECTION": count_token("PROJECTION"),
        "UNGROUPED_AGGREGATE": count_token("UNGROUPED_AGGREGATE"),
    }

# Print a robust EXPLAIN ANALYZE summary and optionally the full raw plan text.
def explain(label: str, query: str, show_full_plan: bool = True) -> Dict[str, int]:
    print(f"\n[EXPLAIN] {label}")

    plan_text = get_explain_text(query, analyze=True)
    operators = summarize_operators(plan_text)

    if show_full_plan:
        print("Raw EXPLAIN ANALYZE output:")
        print(plan_text)

    print("\nOperator count summary:")
    for k, v in operators.items():
        print(f"  {k}: {v}")

    return operators

# Pick a real SKU that actually exists, instead of hardcoding one that may not.
def get_representative_sku() -> str:
    row = con.execute("""
        SELECT SKU
        FROM sales
        WHERE SKU IS NOT NULL
        GROUP BY SKU
        ORDER BY COUNT(*) DESC, SKU
        LIMIT 1
    """).fetchone()

    if row is None or row[0] is None:
        raise ValueError("Could not find a valid SKU in sales table.")

    return str(row[0])


# ============================================================
# 1. STORAGE LAYER (ROW GROUP ANALYSIS)
# ============================================================
print("\n===== 1. STORAGE LAYER (ROW GROUP ANALYSIS) =====")

# Execute DuckDB PRAGMA command to retrieve physical storage metadata
# for the 'sales' table (e.g., row groups, column segments, compression, etc.)
# and convert the result into a Pandas DataFrame for further analysis
info = con.execute("PRAGMA storage_info('sales')").fetchdf()

# Count the number of storage_info records per row group
# Note: this is NOT the number of table rows in each row group.
row_groups = info["row_group_id"].nunique()
rows_per_group = info.groupby("row_group_id").size()

print(f"Row groups: {row_groups}")
print("\nRows per group:")
print(rows_per_group)


# ============================================================
# 2. SCALING TEST (1x / 2x / 4x / 8x)
# ============================================================
print("\n===== 2. SCALING TEST (1x / 2x / 4x / 8x) =====")

con.execute("""
CREATE OR REPLACE TABLE sales_2x AS
SELECT * FROM sales
UNION ALL
SELECT * FROM sales;
""")

con.execute("""
CREATE OR REPLACE TABLE sales_4x AS
SELECT * FROM sales_2x
UNION ALL
SELECT * FROM sales_2x;
""")

con.execute("""
CREATE OR REPLACE TABLE sales_8x AS
SELECT * FROM sales_4x
UNION ALL
SELECT * FROM sales_4x;
""")

tables = {
    "1x": "sales",
    "2x": "sales_2x",
    "4x": "sales_4x",
    "8x": "sales_8x",
}

scale_results: Dict[str, float] = {}

for scale, table_name in tables.items():
    q = f"SELECT SUM(Amount) FROM {table_name}"
    scale_results[scale] = benchmark(f"SUM {scale}", q)


# ============================================================
# 3. INDEX vs NO INDEX
# ============================================================
print("\n===== 3. INDEX VS NO INDEX =====")

con.execute("DROP INDEX IF EXISTS idx_sku;")
con.execute("CREATE INDEX idx_sku ON sales(SKU);")

real_sku = get_representative_sku()
print(f"Representative SKU used for selective query: {real_sku}")

q_index = f"SELECT SUM(Amount) FROM sales WHERE SKU = {sql_quote(real_sku)}"
q_scan = "SELECT SUM(Amount) FROM sales WHERE SKU LIKE '%A%'"

t_index = benchmark("Selective query (index possible)", q_index)
t_scan = benchmark("Pattern scan (no index)", q_scan)

exp_index = explain("INDEX query", q_index, show_full_plan=True)
exp_scan = explain("SCAN query", q_scan, show_full_plan=True)


# ============================================================
# 4. COLUMNAR EFFECT
# ============================================================
print("\n===== 4. COLUMNAR EFFECT =====")
# Columnar SUM
t_col = benchmark("SUM only", "SELECT SUM(Amount) FROM sales")

# Full table scan
t_full = benchmark("Full scan", "SELECT * FROM sales")

col_plan = explain("Columnar SUM", "SELECT SUM(Amount) FROM sales", show_full_plan=True)


# ============================================================
# 5. MEMORY STRESS TEST
# ============================================================
print("\n===== 5. MEMORY STRESS TEST =====")

mem_levels = ["50MB", "100MB", "200MB"]
mem_results: List[Tuple[str, float]] = []

for mem in mem_levels:
    con.execute(f"PRAGMA memory_limit='{mem}'")

    q_group = "SELECT SKU, SUM(Amount) FROM sales GROUP BY SKU"

    t = benchmark(f"GROUP BY @ {mem}", q_group)
    ops = explain(f"Memory {mem}", q_group, show_full_plan=True)

    mem_results.append((mem, t))

# Reset memory limit after test
con.execute("PRAGMA memory_limit='1GB'")


# ============================================================
# 6. PIPELINE TEST
# ============================================================
print("\n===== 6. PIPELINE TEST =====")

q_filter = "SELECT SUM(Amount) FROM sales WHERE Amount > 100"
t_filter = benchmark("Filtered aggregation", q_filter)
filter_plan = explain("Filtered query", q_filter, show_full_plan=True)


# ============================================================
# 7. FINAL RESULT TABLES
# ============================================================
print("\n===== 7. FINAL SUMMARY TABLE =====")

df_scale = pd.DataFrame(list(scale_results.items()), columns=["Scale", "Time(ms)"])
df_mem = pd.DataFrame(mem_results, columns=["Memory", "Time(ms)"])

print("\nScaling results:")
print(df_scale)

print("\nMemory results:")
print(df_mem)

print("\nKey comparison:")
print(f"Columnar SUM: {t_col:.2f} ms")
print(f"Full scan: {t_full:.2f} ms")
print(f"Index query: {t_index:.2f} ms")
print(f"Scan query: {t_scan:.2f} ms")
print(f"Filtered aggregation: {t_filter:.2f} ms")


# Optional: save results for report use
df_scale.to_csv("benchmark_scaling.csv", index=False)
df_mem.to_csv("benchmark_memory.csv", index=False)

con.close()


# ============================================================
# 8. CROSS ANALYSIS INSIGHT
# ============================================================
print("\n===== 8. CROSS ANALYSIS INSIGHT =====")
print("""
1. Columnar access greatly reduces unnecessary I/O.
2. GROUP BY cost increases under tighter memory constraints.
3. DuckDB performance in this project is driven more by efficient scans and vectorized execution than by indexing.
4. Row group structure provides a physical basis for scalable sequential processing.
5. Filtered aggregation benefits from predicate pushdown and reduced data flow.
""")