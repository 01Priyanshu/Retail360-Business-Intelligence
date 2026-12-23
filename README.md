
# Retail360 | Enterprise Retail Business Intelligence

An end-to-end retail business intelligence platform combining automated data generation, dimensional data modeling, SQL-based validation, performance benchmarking, and interactive Power BI analytics across all 50 US states.

**Developer:** Priyanshu Patra

**Technology Stack:** Power BI · DAX · Power Query · Python · SQL · DuckDB · Apache Parquet · Pytest · Git

---

## Project Overview

Retail360 transforms a reproducible, million-row synthetic US retail dataset into an interactive business intelligence solution for executive reporting, product profitability, customer intelligence, and sales performance analysis.

The project extends traditional e-commerce dashboard reporting by incorporating a dimensional data warehouse, automated quality checks, financial reconciliation, analytical query optimization, and advanced DAX calculations.

## Project Highlights

| Metric | Result |
|---|---:|
| Transaction line items | 1,000,000 |
| Orders | 250,000 |
| Customers | 100,000 |
| Products | 2,000 |
| US states | 50 |
| Geographic regions | 4 |
| Product categories | 8 |
| Sales channels | 4 |
| Payment methods | 5 |
| Historical coverage | 2023–2025 |
| Dimension tables | 6 |
| DAX measures | 36 |
| Data quality checks | 43/43 passed |
| Automated regression tests | 9 |
| Power BI report pages | 3 |

All financial and customer records represent synthetic demonstration data.

---

## Power BI Dashboards

### 1. Executive Overview

![Executive Overview](docs/screenshots/executive-overview.png)

Provides an organization-wide view of retail performance through:

- Net revenue and contribution profit
- Contribution margin and order volume
- Monthly revenue and profitability trends
- Product category performance
- Regional sales comparisons
- Interactive year filtering

### 2. Product & Profitability Analytics

![Product Profitability](docs/screenshots/product-profitability.png)

Supports product portfolio analysis through:

- Active product coverage
- Category-level financial performance
- Contribution margin comparisons
- Transaction-line return rates
- Product-level profitability rankings
- Interactive analytical tooltips

### 3. Customer Intelligence

![Customer Intelligence](docs/screenshots/customer-intelligence.png)

Evaluates customer behavior and market performance through:

- Total customers
- Repeat purchase rate
- Average order value
- Orders per customer
- Customer tier segmentation
- Year-over-year customer retention
- Sales channel performance
- Top 10 states by revenue

---

## System Architecture

```mermaid
flowchart TD
    A[Reproducible Synthetic Retail Data] --> B[Python Data Generation]
    B --> C[CSV Dimensional Warehouse]
    C --> D[DuckDB SQL Validation]
    D --> E[Financial Reconciliation]
    D --> F[Parquet Export]
    E --> G[Data Quality Reports]
    F --> H[Power Query ETL]
    H --> I[Power BI Semantic Model]
    I --> J[DAX Measures]
    J --> K[Executive Overview]
    J --> L[Product Profitability]
    J --> M[Customer Intelligence]
    C --> N[Storage and Query Benchmarks]
```

## Dimensional Data Model

![Star Schema](docs/screenshots/star-schema.png)

Retail360 uses a star schema consisting of one transactional fact table and six dimension tables.

| Table | Purpose |
|---|---|
| FactSales | Transaction-level financial and operational records |
| DimDate | Calendar attributes and time intelligence |
| DimCustomer | Synthetic customer identities and customer tiers |
| DimProduct | Product catalog and category information |
| DimGeography | US states, regions, and country |
| DimChannel | Retail sales channels |
| DimPayment | Payment methods |

The semantic model uses six active many-to-one relationships with single-direction filtering from dimensions to the fact table.

Financial measures are stored in integer cents at the warehouse level and converted into USD for analytical reporting.

---

## Financial Summary

The million-row synthetic warehouse produces the following aggregate results:

| Financial Metric | Value |
|---|---:|
| Gross Sales | $337,415,912.75 |
| Discounts | $27,010,201.89 |
| Refunds | $18,630,206.38 |
| Net Revenue | $291,775,504.48 |
| Cost of Goods Sold | $198,921,772.79 |
| Shipping Costs | $4,950,998.72 |
| Contribution Profit | $87,902,732.97 |
| Contribution Margin | 30.13% |
| Average Order Value | $1,167.10 |
| Units Ordered | 1,420,097 |
| Returned Transaction Lines | 60,343 |
| Transaction-Line Return Rate | 6.03% |

These values are generated from synthetic transactions and do not represent an actual retailer.

## Advanced DAX Analytics

The Power BI semantic model contains 36 reusable DAX measures covering:

### Financial Intelligence

- Gross Sales
- Net Revenue
- Contribution Profit
- Contribution Margin
- Discounts and refunds
- Shipping costs
- Average Order Value

### Customer Intelligence

- Distinct customer counts
- Repeat customers
- Repeat purchase rate
- Single-purchase customers
- Orders per customer
- Revenue per customer
- Year-over-year customer retention

### Time Intelligence

- Year-to-date revenue and profit
- Previous-year revenue and profit
- Year-over-year growth
- Previous-month revenue
- Month-over-month growth

### Operational Intelligence

- Active products
- Active states
- Returned transaction lines
- Transaction-line return rate
- Loss-making transaction lines
- Discount rate

---

## Data Quality and Validation

The warehouse is evaluated using 43 automated SQL-based validation rules.

Validation covers:

- Primary key uniqueness
- Referential integrity
- Foreign key consistency
- Transaction completeness
- Valid monetary values
- Quantity validation
- Financial reconciliation
- Return transaction consistency
- Dimensional table integrity

### Validation Results

| Metric | Result |
|---|---:|
| Validation rules | 43 |
| Passed | 43 |
| Failed | 0 |
| Validation execution time | 0.2434 seconds |
| CSV ingestion and validation | 1.2061 seconds |
| Automated regression tests | 9 passed |

See [Warehouse Validation Report](reports/warehouse_validation.json) for detailed results.

---

## Scalability Benchmarks

The synthetic warehouse generator was evaluated at three dataset scales.

| Transaction Lines | Orders | Generation Time |
|---:|---:|---:|
| 10,000 | 2,500 | 0.0809 seconds |
| 100,000 | 25,000 | 0.6525 seconds |
| 1,000,000 | 250,000 | 7.3195 seconds |

The largest workload achieved approximately **136,621 generated transaction lines per second**.

Benchmark reports:

- [10K Warehouse](reports/warehouse_10k.json)
- [100K Warehouse](reports/warehouse_100k.json)
- [1M Warehouse](reports/warehouse_1m.json)

## Storage Optimization

The same warehouse was evaluated across CSV, Apache Parquet, and native DuckDB storage.

| Storage Format | Size |
|---|---:|
| CSV | 74.76 MiB |
| Apache Parquet | 17.20 MiB |
| DuckDB | 25.01 MiB |

Apache Parquet reduced storage requirements by approximately **77% compared with CSV**.

## Analytical Query Performance

Six analytical SQL workloads were evaluated across the three storage formats.

The benchmark used:

- Identical analytical workloads
- Equivalent result validation
- Seven measured repetitions
- Warm-up executions
- Rotating execution order
- Four processing threads
- Median execution latency

Native DuckDB queries achieved median execution times between **6.52 ms and 25.95 ms**, delivering approximately **9.6x–34.83x acceleration** compared with raw CSV queries.

These results represent local analytical SQL benchmarks and should not be interpreted as Power BI rendering or production-system performance measurements.

See [Storage and Query Benchmark](reports/storage_query_benchmark.json).

---

## Repository Structure

```text
Retail360-Business-Intelligence/
├── docs/
│   └── screenshots/
│       ├── executive-overview.png
│       ├── product-profitability.png
│       ├── customer-intelligence.png
│       └── star-schema.png
├── powerbi/
│   ├── Retail360.pbix
│   └── retail360-theme.json
├── reports/
│   ├── warehouse_10k.json
│   ├── warehouse_100k.json
│   ├── warehouse_1m.json
│   ├── warehouse_generation.json
│   ├── warehouse_validation.json
│   └── storage_query_benchmark.json
├── scripts/
│   ├── generate_warehouse.py
│   ├── validate_warehouse.py
│   └── benchmark_warehouse.py
├── tests/
│   └── test_warehouse_validation.py
├── requirements.txt
├── .gitignore
└── README.md
```

Generated warehouse datasets are excluded from version control and can be reproduced locally.

---

## Getting Started

### 1. Clone the Repository

```bash
git clone https://github.com/01Priyanshu/Retail360-Business-Intelligence.git
cd Retail360-Business-Intelligence
```

### 2. Configure the Python Environment

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

### 3. Generate the Million-Row Warehouse

```bash
python scripts/generate_warehouse.py --orders 250000 --customers 100000 --products 2000
```

### 4. Validate and Benchmark the Warehouse

Review the available command-line options:

```bash
python scripts/validate_warehouse.py --help
python scripts/benchmark_warehouse.py --help
```

Use the validation and benchmarking scripts to reproduce the quality reports, analytical benchmarks, and Parquet warehouse exports.

### 5. Run Automated Tests

```bash
python -m pytest tests/ -v
ruff check scripts/ tests/
```

### 6. Open the Power BI Report

Open:

```text
powerbi/Retail360.pbix
```

The report contains the imported analytical model. To refresh the dataset:

1. Generate the warehouse and its Parquet exports.
2. Open Power Query through Transform Data.
3. Update the WarehouseFolder parameter to your local Parquet directory.
4. Select Close & Apply.
5. Refresh the report.

Power BI Desktop is required to edit and interact with the PBIX report locally.

---

## Business Applications

Retail360 demonstrates analytical workflows relevant to:

- Executive business reporting
- Retail sales analytics
- Product portfolio optimization
- Profitability analysis
- Customer segmentation
- Customer retention monitoring
- Omnichannel retail analytics
- Regional market performance
- Data warehouse engineering
- Financial data quality assurance

## Limitations

- All transactions and customers are synthetic.
- Geographic and customer distributions do not represent actual US market demand.
- Customer retention results reflect the dataset generation assumptions.
- Contribution profit excludes operating expenses and taxes and is not equivalent to net income.
- Benchmark performance depends on hardware and execution environment.
- The dataset covers 2023–2025 and does not provide live retail reporting.

---

## Author

**Priyanshu Patra**

MS Data Science, Analytics & Engineering  
Arizona State University

- [GitHub](https://github.com/01Priyanshu)
- [LinkedIn](https://www.linkedin.com/in/priyanshu-patra-01gg/)
- [Portfolio](https://01priyanshu.github.io/Priyanshu-Patra/)

---

Built to demonstrate scalable data engineering, business intelligence, analytical modeling, and evidence-based business reporting.
