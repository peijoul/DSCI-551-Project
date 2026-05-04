import duckdb

# ------------------------------------------------------------
# Step 1: Connect to the DuckDB database
# ------------------------------------------------------------
# This connects to the same database file created in load_data.py.
# Using a persistent database file ensures reproducibility.
print("===== 1: Connect to the DuckDB database =====")
con = duckdb.connect("ecommerce.duckdb")

# ------------------------------------------------------------
# Step 2: Basic aggregation query
# ------------------------------------------------------------
# This query calculates the total sales across the entire dataset.
# It demonstrates DuckDB's columnar scan and vectorized aggregation.
total_sales = con.execute("""
    SELECT
        SUM(Amount) AS total_sales
    FROM sales;
""").fetchdf()

print("\n===== 2. Total sales across all records: =====")
print(total_sales.to_string(index=False))

# ------------------------------------------------------------
# Step 3: GROUP BY aggregation
# ------------------------------------------------------------
# This query aggregates sales by product SKU.
# It is used to study how DuckDB performs grouping and aggregation internally.
sales_by_sku = con.execute("""
    SELECT
        SKU,
        SUM(Amount) AS total_sales
    FROM sales
    GROUP BY SKU
    ORDER BY total_sales DESC
    LIMIT 10;
""").fetchdf()

print("\n===== 3. Top 10 products by total sales: =====")
print(sales_by_sku)

# ------------------------------------------------------------
# Step 4: Business-oriented analytical query
# ------------------------------------------------------------
# This query identifies products that sell frequently but generate low revenue.
# Such queries are common in analytical workloads and involve both aggregation
# and ordering operations.
low_revenue_high_volume = con.execute("""
    SELECT
        SKU,
        COUNT(*) AS total_orders,
        SUM(Amount) AS total_sales
    FROM sales
    GROUP BY SKU
    HAVING COUNT(*) > 100
    ORDER BY total_sales ASC
    LIMIT 10;
""").fetchdf()

print("\n===== 4. High-volume but low-revenue products: =====")
print(low_revenue_high_volume)

# ------------------------------------------------------------
# Step 5: Filtered aggregation query
# ------------------------------------------------------------
# This query computes sales only for higher-value transactions.
# It is used to study predicate pushdown and early filtering behavior.
filtered_sales = con.execute("""
    SELECT
        SUM(Amount) AS filtered_total_sales
    FROM sales
    WHERE Amount > 100;
""").fetchdf()

print("\n===== 5. Total sales for transactions with Amount > 100: ===== ")
print(filtered_sales.to_string(index=False))

# ------------------------------------------------------------
# Step 6: EXPLAIN ANALYZE for GROUP BY query execution analysis
# ------------------------------------------------------------
# EXPLAIN ANALYZE shows the physical execution plan along with actual runtime.
# This output is used to analyze DuckDB's grouped aggregation behavior.
group_explain = con.execute("""
    EXPLAIN ANALYZE
    SELECT
        SKU,
        SUM(Amount) AS total_sales
    FROM sales
    GROUP BY SKU;
""").fetchdf()

print("\n===== 6. EXPLAIN ANALYZE output for GROUP BY query: =====")
for row in group_explain["explain_value"]:
    print(row)

# ------------------------------------------------------------
# Step 7: EXPLAIN ANALYZE for filtered aggregation
# ------------------------------------------------------------
# This plan is used to verify that filtering is applied during scanning,
# which supports predicate pushdown in the report and demo.
filter_explain = con.execute("""
    EXPLAIN ANALYZE
    SELECT
        SUM(Amount) AS filtered_total_sales
    FROM sales
    WHERE Amount > 100;
""").fetchdf()

print("\n===== 7. EXPLAIN ANALYZE output for filtered aggregation: =====")
for row in filter_explain["explain_value"]:
    print(row)

# ------------------------------------------------------------
# Step 8: Close the database connection
# ------------------------------------------------------------
print("\n===== 8: Close the database connection. =====")
con.close()
