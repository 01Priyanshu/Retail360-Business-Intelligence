import argparse
import json
from decimal import Decimal
from pathlib import Path
from time import perf_counter

import duckdb

ROOT = Path(__file__).resolve().parents[1]

DIMENSIONS = {
    "DimDate": "DateKey",
    "DimCustomer": "CustomerKey",
    "DimProduct": "ProductKey",
    "DimGeography": "GeographyKey",
    "DimChannel": "ChannelKey",
    "DimPayment": "PaymentKey",
}

FACT_COLUMNS = [
    "SalesLineID",
    "OrderID",
    "DateKey",
    "CustomerKey",
    "ProductKey",
    "GeographyKey",
    "ChannelKey",
    "PaymentKey",
    "Quantity",
    "GrossSalesCents",
    "DiscountCents",
    "RefundCents",
    "NetRevenueCents",
    "COGSCents",
    "ShippingCostCents",
    "ContributionProfitCents",
    "IsReturned",
]


def scalar(connection, query):
    return connection.execute(query).fetchone()[0]


def validate(data_dir, expected_report=None):
    data_dir = Path(data_dir)

    start = perf_counter()

    connection = duckdb.connect(":memory:")

    checks = {}

    try:
        table_names = [
            *DIMENSIONS,
            "FactSales",
        ]

        # Load source files independently.
        for table in table_names:
            path = data_dir / f"{table}.csv"

            if not path.exists():
                raise FileNotFoundError(path)

            relation = connection.read_csv(
                str(path),
                header=True,
            )

            relation.create(table)

        load_seconds = perf_counter() - start
        validation_start = perf_counter()

        # Dimension primary key validation.
        for table, key in DIMENSIONS.items():
            checks[f"{table}_duplicate_keys"] = scalar(
                connection,
                f"""
                SELECT COUNT(*)
                       - COUNT(DISTINCT {key})
                FROM {table}
                """,
            )

            checks[f"{table}_null_keys"] = scalar(
                connection,
                f"""
                SELECT COUNT(*)
                FROM {table}
                WHERE {key} IS NULL
                """,
            )

            # Referential integrity.
            checks[f"{table}_orphan_references"] = scalar(
                connection,
                f"""
                SELECT COUNT(*)
                FROM FactSales AS f
                LEFT JOIN {table} AS d
                    ON f.{key} = d.{key}
                WHERE d.{key} IS NULL
                """,
            )

        # Fact table uniqueness.
        checks["duplicate_sales_line_ids"] = scalar(
            connection,
            """
            SELECT COUNT(*)
                   - COUNT(DISTINCT SalesLineID)
            FROM FactSales
            """,
        )

        # Missing required values.
        null_condition = " OR ".join(f"{column} IS NULL" for column in FACT_COLUMNS)

        checks["rows_with_null_values"] = scalar(
            connection,
            f"""
            SELECT COUNT(*)
            FROM FactSales
            WHERE {null_condition}
            """,
        )

        checks["invalid_identifiers"] = scalar(
            connection,
            """
            SELECT COUNT(*)
            FROM FactSales
            WHERE SalesLineID <= 0
               OR OrderID <= 0
            """,
        )

        checks["invalid_quantity"] = scalar(
            connection,
            """
            SELECT COUNT(*)
            FROM FactSales
            WHERE Quantity <= 0
            """,
        )

        checks["invalid_financial_values"] = scalar(
            connection,
            """
            SELECT COUNT(*)
            FROM FactSales
            WHERE GrossSalesCents < 0
               OR DiscountCents < 0
               OR RefundCents < 0
               OR NetRevenueCents < 0
               OR COGSCents < 0
               OR ShippingCostCents < 0
               OR DiscountCents > GrossSalesCents
               OR RefundCents >
                  GrossSalesCents - DiscountCents
            """,
        )

        checks["revenue_reconciliation_errors"] = scalar(
            connection,
            """
            SELECT COUNT(*)
            FROM FactSales
            WHERE NetRevenueCents <>
                GrossSalesCents
                - DiscountCents
                - RefundCents
            """,
        )

        checks["profit_reconciliation_errors"] = scalar(
            connection,
            """
            SELECT COUNT(*)
            FROM FactSales
            WHERE ContributionProfitCents <>
                NetRevenueCents
                - COGSCents
                - ShippingCostCents
            """,
        )

        checks["invalid_return_flags"] = scalar(
            connection,
            """
            SELECT COUNT(*)
            FROM FactSales
            WHERE IsReturned NOT IN (0, 1)
            """,
        )

        checks["return_policy_errors"] = scalar(
            connection,
            """
            SELECT COUNT(*)
            FROM FactSales
            WHERE
                (
                    IsReturned = 1
                    AND (
                        NetRevenueCents <> 0
                        OR COGSCents <> 0
                        OR RefundCents <>
                           GrossSalesCents
                           - DiscountCents
                    )
                )
                OR
                (
                    IsReturned = 0
                    AND RefundCents <> 0
                )
            """,
        )

        checks["product_price_mismatches"] = scalar(
            connection,
            """
            SELECT COUNT(*)
            FROM FactSales AS f
            JOIN DimProduct AS p
                ON f.ProductKey = p.ProductKey
            WHERE f.GrossSalesCents <>
                  p.ListPriceCents * f.Quantity
               OR f.COGSCents <>
                  CASE
                      WHEN f.IsReturned = 1
                      THEN 0
                      ELSE
                          p.UnitCostCents * f.Quantity
                  END
            """,
        )

        checks["invalid_store_shipping"] = scalar(
            connection,
            """
            SELECT COUNT(*)
            FROM FactSales AS f
            JOIN DimChannel AS c
                ON f.ChannelKey = c.ChannelKey
            WHERE c.Channel = 'Physical Store'
              AND f.ShippingCostCents <> 0
            """,
        )

        # Order attributes should remain consistent
        # across every line belonging to an order.
        checks["inconsistent_orders"] = scalar(
            connection,
            """
            SELECT COUNT(*)
            FROM (
                SELECT OrderID
                FROM FactSales
                GROUP BY OrderID
                HAVING COUNT(DISTINCT DateKey) > 1
                    OR COUNT(DISTINCT CustomerKey) > 1
                    OR COUNT(DISTINCT GeographyKey) > 1
                    OR COUNT(DISTINCT ChannelKey) > 1
                    OR COUNT(DISTINCT PaymentKey) > 1
            )
            """,
        )

        # Independently recompute warehouse totals.
        result = connection.execute(
            """
            SELECT
                COUNT(*),
                COUNT(DISTINCT OrderID),
                COUNT(DISTINCT CustomerKey),
                COUNT(DISTINCT ProductKey),
                COUNT(DISTINCT GeographyKey),
                SUM(GrossSalesCents),
                SUM(DiscountCents),
                SUM(RefundCents),
                SUM(NetRevenueCents),
                SUM(COGSCents),
                SUM(ShippingCostCents),
                SUM(ContributionProfitCents),
                SUM(Quantity),
                SUM(IsReturned)
            FROM FactSales
            """
        ).fetchone()

        summary = {
            "transaction_rows": result[0],
            "orders": result[1],
            "active_customers": result[2],
            "active_products": result[3],
            "active_states": result[4],
            "gross_sales_cents": result[5],
            "discount_cents": result[6],
            "refund_cents": result[7],
            "net_revenue_cents": result[8],
            "cogs_cents": result[9],
            "shipping_cost_cents": result[10],
            "contribution_profit_cents": result[11],
            "units_ordered": result[12],
            "returned_lines": result[13],
        }

        if expected_report is not None:
            expected = json.loads(Path(expected_report).read_text(encoding="utf-8"))

            expected_financials = expected["financial_summary"]

            counts = {
                "transaction_rows": expected["transaction_line_items"],
                "orders": expected["orders"],
                "active_customers": expected["customers"],
                "active_states": expected["states"],
                "units_ordered": expected_financials["units_ordered"],
                "returned_lines": expected["returned_lines"],
            }

            for metric, value in counts.items():
                checks[f"report_{metric}_mismatch"] = int(summary[metric] != value)

            financial_metrics = {
                "gross_sales_cents": "gross_sales_usd",
                "discount_cents": "discount_usd",
                "refund_cents": "refunds_usd",
                "net_revenue_cents": "net_revenue_usd",
                "cogs_cents": "cogs_usd",
                "shipping_cost_cents": "shipping_cost_usd",
                "contribution_profit_cents": "contribution_profit_usd",
            }

            for metric, source in financial_metrics.items():
                expected_cents = int(Decimal(str(expected_financials[source])) * 100)

                checks[f"report_{metric}_mismatch"] = int(
                    summary[metric] != expected_cents
                )

        validation_seconds = perf_counter() - validation_start

        total_seconds = perf_counter() - start

        passed = sum(value == 0 for value in checks.values())

        report = {
            "platform": "Retail360 V2",
            "dataset_type": "Synthetic US retail",
            "validation_engine": "DuckDB SQL",
            "summary": summary,
            "checks_executed": len(checks),
            "checks_passed": passed,
            "checks_failed": len(checks) - passed,
            "validation_status": ("PASS" if passed == len(checks) else "FAIL"),
            "rule_results": checks,
            "load_seconds": round(load_seconds, 4),
            "validation_seconds": round(
                validation_seconds,
                4,
            ),
            "total_seconds": round(total_seconds, 4),
            "validation_rows_per_second": round(
                summary["transaction_rows"] / validation_seconds,
                2,
            ),
        }

        return report

    finally:
        connection.close()


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--data-dir",
        type=Path,
        default=ROOT / "data" / "v2",
    )

    parser.add_argument(
        "--expected-report",
        type=Path,
        default=(ROOT / "reports" / "warehouse_generation.json"),
    )

    args = parser.parse_args()

    report = validate(
        args.data_dir,
        args.expected_report,
    )

    output = ROOT / "reports" / "warehouse_validation.json"

    output.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    output.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )

    print(json.dumps(report, indent=2))

    print(f"\nReport saved to: {output}")

    if report["validation_status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
