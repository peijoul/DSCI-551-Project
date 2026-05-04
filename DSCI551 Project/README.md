# DSCI 551 Project - DuckDB Sales Analysis

## Requirements

* Python 3.10+
* pip

## Install Dependencies

pip install -r requirements.txt
# pip install duckdb pandas kagglehub

## Dataset

The dataset `Amazon Sale Report.csv` is included in this submission.

## Steps to Run

Run all commands from the project submission folder.

1. Load data and create the database:
   python load_data.py

2. Run analysis queries:
   python analysis.py

3. Run performance benchmarks:
   python benchmark.py

## Optional

`getKaggleData.py` is included only as an optional helper script for independent dataset download or testing. It is not required for grading, since the dataset is already included in the submission.

## Notes

* The database file `ecommerce.duckdb` will be created automatically.
* No Kaggle authentication is required.
