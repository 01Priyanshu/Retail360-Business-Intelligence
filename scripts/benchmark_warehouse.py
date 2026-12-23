import argparse
import json
from pathlib import Path
from statistics import median
from time import perf_counter

import duckdb

from scripts.validate_warehouse import validate

ROOT = Path(__file__).resolve().parents[1]

TABLES = [
    "DimDate",
    "DimCustomer",
    "DimProduct",
    "DimGeography",
    "DimChannel",
    "DimPayment",
    "FactSales",
]

FORMATS = [
    "csv",
    "parquet",
    "duckdb",
]

WORKLOADS = {
    "executive_summary": """
        SELECT
            SUM(NetRevenueCents),
            SUM(ContributionProfitCents),
            SUM(Quantity),
            COUNT(DISTINCT OrderID),
            COUNT(DISTINCT CustomerKey)
        FROM {fact}
    """,
    "monthly_performance": """
        SELECT
            d.YearMonth,
            SUM(f.NetRevenueCents) AS Revenue,
            SUM(f.ContributionProfitCents) AS Profit,
            COUNT(DISTINCT f.OrderID) AS Orders
        FROM {fact} AS f
        JOIN {date} AS d
            ON f.DateKey = d.DateKey
        GROUP BY d.YearMonth
        ORDER BY d.YearMonth
    """,
    "category_profitability": """
        SELECT
            p.Category,
            SUM(f.NetRevenueCents) AS Revenue,
            SUM(f.ContributionProfitCents) AS Profit,
            SUM(f.DiscountCents) AS Discounts,
            SUM(f.IsReturned) AS Returns
        FROM {fact} AS f
        JOIN {product} AS p
            ON f.ProductKey = p.ProductKey
        GROUP BY p.Category
        ORDER BY p.Category
    """,
    "regional_performance": """
        SELECT
            g.Region,
            g.State,
            SUM(f.NetRevenueCents) AS Revenue,
            SUM(f.ContributionProfitCents) AS Profit,
            COUNT(DISTINCT f.CustomerKey) AS Customers
        FROM {fact} AS f
        JOIN {geography} AS g
            ON f.GeographyKey = g.GeographyKey
        GROUP BY g.Region, g.State
        ORDER BY g.Region, g.State
    """,
    "channel_performance": """
        SELECT
            c.Channel,
            COUNT(DISTINCT f.OrderID) AS Orders,
            SUM(f.NetRevenueCents) AS Revenue,
            SUM(f.ContributionProfitCents) AS Profit,
            SUM(f.ShippingCostCents) AS Shipping
        FROM {fact} AS f
        JOIN {channel} AS c
            ON f.ChannelKey = c.ChannelKey
        GROUP BY c.Channel
        ORDER BY c.Channel
    """,
    "repeat_customer_analysis": """
        WITH CustomerOrders AS (
            SELECT
                CustomerKey,
                COUNT(DISTINCT OrderID) AS Orders,
                SUM(NetRevenueCents) AS Revenue
            FROM {fact}
            GROUP BY CustomerKey
        )
        SELECT
            CASE
                WHEN Orders > 1 THEN 'Repeat'
                ELSE 'Single Purchase'
            END AS Segment,
            COUNT(*) AS Customers,
            SUM(Revenue) AS Revenue
        FROM CustomerOrders
        GROUP BY Segment
        ORDER BY Segment
    """,
}


def sql_path(path):
    return str(path.resolve()).replace("'", "''")


def format_query(query, storage):
    prefix = "" if storage == "duckdb" else f"{storage}_"

    return query.format(
        fact=f"{prefix}FactSales",
        date=f"{prefix}DimDate",
        customer=f"{prefix}DimCustomer",
        product=f"{prefix}DimProduct",
        geography=f"{prefix}DimGeography",
        channel=f"{prefix}DimChannel",
        payment=f"{prefix}DimPayment",
    )


def size_mib(paths):
    return round(
        sum(path.stat().st_size for path in paths) / 1024**2,
        4,
    )


def build_warehouse(data_dir):
    data_dir = Path(data_dir)

    parquet_dir = data_dir / "parquet"

    parquet_dir.mkdir(
        parents=True,
        exist_ok=True,
    )

    database_path = data_dir / "retail360.duckdb"

    connection = duckdb.connect(str(database_path))

    try:
        start = perf_counter()

        for table in TABLES:
            source = sql_path(data_dir / f"{table}.csv")

            connection.execute(
                f"""
                CREATE OR REPLACE TABLE {table}
                AS
                SELECT *
                FROM read_csv_auto(
                    '{source}',
                    header = true
                )
                """
            )

        connection.execute("CHECKPOINT")

        database_build_seconds = perf_counter() - start

        start = perf_counter()

        for table in TABLES:
            target = sql_path(parquet_dir / f"{table}.parquet")

            connection.execute(
                f"""
                COPY {table}
                TO '{target}'
                (
                    FORMAT PARQUET,
                    COMPRESSION ZSTD
                )
                """
            )

        parquet_export_seconds = perf_counter() - start

    finally:
        connection.close()

    return {
        "database_path": database_path,
        "parquet_dir": parquet_dir,
        "database_build_seconds": round(database_build_seconds, 4),
        "parquet_export_seconds": round(parquet_export_seconds, 4),
    }


def benchmark(data_dir, repeats=7, threads=4):
    if repeats < 1:
        raise ValueError("Repeats must be positive")

    if threads < 1:
        raise ValueError("Threads must be positive")

    data_dir = Path(data_dir)

    build = build_warehouse(data_dir)

    connection = duckdb.connect(
        str(build["database_path"]),
        read_only=True,
    )

    connection.execute(f"SET threads = {int(threads)}")

    results = []

    validation = {}

    try:
        # Register equivalent CSV and Parquet
        # views for every table.
        for table in TABLES:
            csv_source = sql_path(data_dir / f"{table}.csv")

            parquet_source = sql_path(build["parquet_dir"] / f"{table}.parquet")

            connection.execute(
                f"""
                CREATE TEMP VIEW csv_{table} AS
                SELECT *
                FROM read_csv_auto(
                    '{csv_source}',
                    header = true
                )
                """
            )

            connection.execute(
                f"""
                CREATE TEMP VIEW parquet_{table} AS
                SELECT *
                FROM read_parquet(
                    '{parquet_source}'
                )
                """
            )

        # Verify row counts across all
        # seven tables and storage formats.
        for table in TABLES:
            counts = {}

            for storage in FORMATS:
                prefix = "" if storage == "duckdb" else f"{storage}_"

                counts[storage] = connection.execute(
                    f"""
                        SELECT COUNT(*)
                        FROM {prefix}{table}
                        """
                ).fetchone()[0]

            validation[table] = {
                "row_counts": counts,
                "verified": (len(set(counts.values())) == 1),
            }

            if not validation[table]["verified"]:
                raise ValueError(f"Row count mismatch: {table}")

        # Benchmark identical queries.
        for name, query in WORKLOADS.items():
            print(f"Benchmarking: {name}")

            queries = {
                storage: format_query(
                    query,
                    storage,
                )
                for storage in FORMATS
            }

            # Untimed warm-up and result verification.
            reference = connection.execute(queries["duckdb"]).fetchall()

            for storage in FORMATS:
                actual = connection.execute(queries[storage]).fetchall()

                if actual != reference:
                    raise ValueError(f"Result mismatch: {name}, {storage}")

            timings = {storage: [] for storage in FORMATS}

            # Rotate execution order to reduce
            # systematic ordering bias.
            for repeat in range(repeats):
                offset = repeat % len(FORMATS)

                order = FORMATS[offset:] + FORMATS[:offset]

                for storage in order:
                    start = perf_counter()

                    actual = connection.execute(queries[storage]).fetchall()

                    elapsed_ms = (perf_counter() - start) * 1000

                    if actual != reference:
                        raise ValueError(f"Result mismatch: {name}, {storage}")

                    timings[storage].append(elapsed_ms)

            medians = {storage: median(timings[storage]) for storage in FORMATS}

            results.append(
                {
                    "workload": name,
                    "verified": True,
                    "result_rows": len(reference),
                    "csv_median_ms": round(medians["csv"], 4),
                    "parquet_median_ms": round(medians["parquet"], 4),
                    "duckdb_median_ms": round(medians["duckdb"], 4),
                    "parquet_speedup_vs_csv": round(
                        medians["csv"] / medians["parquet"],
                        2,
                    ),
                    "duckdb_speedup_vs_csv": round(
                        medians["csv"] / medians["duckdb"],
                        2,
                    ),
                }
            )

        transaction_rows = connection.execute(
            "SELECT COUNT(*) FROM FactSales"
        ).fetchone()[0]

    finally:
        connection.close()

    csv_size = size_mib([data_dir / f"{table}.csv" for table in TABLES])

    parquet_size = size_mib(
        [build["parquet_dir"] / f"{table}.parquet" for table in TABLES]
    )

    database_size = size_mib([build["database_path"]])

    return {
        "platform": "Retail360 V2",
        "dataset_type": "Synthetic US retail",
        "dataset_rows": transaction_rows,
        "benchmark_engine": "DuckDB",
        "duckdb_version": duckdb.__version__,
        "threads": threads,
        "repeats": repeats,
        "methodology": (
            "Identical SQL workloads and logical "
            "data across three representations, "
            "warm-up, rotated execution order, "
            "median latency including result "
            "materialization. Native tables are "
            "prebuilt; CSV and Parquet are queried "
            "directly."
        ),
        "database_build_seconds": build["database_build_seconds"],
        "parquet_export_seconds": build["parquet_export_seconds"],
        "storage_mib": {
            "csv": csv_size,
            "parquet": parquet_size,
            "duckdb": database_size,
        },
        "storage_reduction_pct": {
            "parquet_vs_csv": round(
                (1 - parquet_size / csv_size) * 100,
                2,
            ),
            "duckdb_vs_csv": round(
                (1 - database_size / csv_size) * 100,
                2,
            ),
        },
        "table_validation": validation,
        "verified_workloads": len(results),
        "results": results,
    }


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--repeats",
        type=int,
        default=7,
    )

    parser.add_argument(
        "--threads",
        type=int,
        default=4,
    )

    args = parser.parse_args()

    data_dir = ROOT / "data" / "v2"

    # Refuse to benchmark an invalid source.
    quality = validate(
        data_dir,
        ROOT / "reports" / "warehouse_generation.json",
    )

    if quality["validation_status"] != "PASS":
        raise SystemExit("Source validation failed.")

    report = benchmark(
        data_dir,
        repeats=args.repeats,
        threads=args.threads,
    )

    output = ROOT / "reports" / "storage_query_benchmark.json"

    output.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )

    print("\nRETAIL360 STORAGE BENCHMARK")
    print("=" * 55)
    print(json.dumps(report, indent=2))

    print(f"\nReport saved to: {output}")


if __name__ == "__main__":
    main()
