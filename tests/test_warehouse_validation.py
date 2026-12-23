import csv

import pytest

from scripts import generate_warehouse
from scripts.validate_warehouse import validate


@pytest.fixture
def warehouse(tmp_path, monkeypatch):
    data_dir = tmp_path / "data"

    monkeypatch.setattr(
        generate_warehouse,
        "ROOT",
        tmp_path,
    )

    monkeypatch.setattr(
        generate_warehouse,
        "OUTPUT",
        data_dir,
    )

    generate_warehouse.generate(
        seed=42,
        orders_count=100,
        customers_count=50,
        products_count=20,
    )

    return (
        data_dir,
        tmp_path / "reports" / "warehouse_generation.json",
    )


def modify_fact(data_dir, modification):
    path = data_dir / "FactSales.csv"

    with path.open(
        encoding="utf-8",
        newline="",
    ) as file:
        reader = csv.DictReader(file)
        columns = reader.fieldnames
        rows = list(reader)

    modification(rows)

    with path.open(
        "w",
        encoding="utf-8",
        newline="",
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=columns,
        )

        writer.writeheader()
        writer.writerows(rows)


def test_clean_warehouse(warehouse):
    data_dir, expected = warehouse

    report = validate(data_dir, expected)

    assert report["validation_status"] == "PASS"
    assert report["checks_failed"] == 0


def test_transaction_count(warehouse):
    data_dir, expected = warehouse

    report = validate(data_dir, expected)

    assert report["summary"]["transaction_rows"] == 400
    assert report["summary"]["orders"] == 100


def test_duplicate_line_detection(warehouse):
    data_dir, expected = warehouse

    modify_fact(
        data_dir,
        lambda rows: rows.append(rows[0].copy()),
    )

    report = validate(data_dir, expected)

    assert report["validation_status"] == "FAIL"

    assert report["rule_results"]["duplicate_sales_line_ids"] > 0


def test_orphan_customer_detection(warehouse):
    data_dir, expected = warehouse

    def corrupt(rows):
        rows[0]["CustomerKey"] = "99999999"

    modify_fact(data_dir, corrupt)

    report = validate(data_dir, expected)

    assert report["rule_results"]["DimCustomer_orphan_references"] == 1


def test_profit_reconciliation_failure(warehouse):
    data_dir, expected = warehouse

    def corrupt(rows):
        rows[0]["ContributionProfitCents"] = str(
            int(rows[0]["ContributionProfitCents"]) + 100
        )

    modify_fact(data_dir, corrupt)

    report = validate(data_dir, expected)

    assert report["rule_results"]["profit_reconciliation_errors"] == 1


def test_revenue_reconciliation_failure(warehouse):
    data_dir, expected = warehouse

    def corrupt(rows):
        rows[0]["NetRevenueCents"] = str(int(rows[0]["NetRevenueCents"]) + 100)

    modify_fact(data_dir, corrupt)

    report = validate(data_dir, expected)

    assert report["rule_results"]["revenue_reconciliation_errors"] == 1


def test_invalid_quantity(warehouse):
    data_dir, expected = warehouse

    def corrupt(rows):
        rows[0]["Quantity"] = "0"

    modify_fact(data_dir, corrupt)

    report = validate(data_dir, expected)

    assert report["rule_results"]["invalid_quantity"] == 1


def test_missing_value(warehouse):
    data_dir, expected = warehouse

    def corrupt(rows):
        rows[0]["Quantity"] = ""

    modify_fact(data_dir, corrupt)

    report = validate(data_dir, expected)

    assert report["rule_results"]["rows_with_null_values"] == 1


def test_invalid_return_flag(warehouse):
    data_dir, expected = warehouse

    def corrupt(rows):
        rows[0]["IsReturned"] = "2"

    modify_fact(data_dir, corrupt)

    report = validate(data_dir, expected)

    assert report["rule_results"]["invalid_return_flags"] == 1
