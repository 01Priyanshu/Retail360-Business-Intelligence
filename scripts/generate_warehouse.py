import argparse
import csv
import json
import random
from datetime import date, timedelta
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data" / "v2"

REGIONS = {
    "Northeast": """
        Connecticut, Maine, Massachusetts,
        New Hampshire, Rhode Island, Vermont,
        New Jersey, New York, Pennsylvania
    """,
    "Midwest": """
        Illinois, Indiana, Michigan, Ohio,
        Wisconsin, Iowa, Kansas, Minnesota,
        Missouri, Nebraska, North Dakota,
        South Dakota
    """,
    "South": """
        Delaware, Florida, Georgia, Maryland,
        North Carolina, South Carolina,
        Virginia, West Virginia, Alabama,
        Kentucky, Mississippi, Tennessee,
        Arkansas, Louisiana, Oklahoma, Texas
    """,
    "West": """
        Arizona, Colorado, Idaho, Montana,
        Nevada, New Mexico, Utah, Wyoming,
        Alaska, California, Hawaii, Oregon,
        Washington
    """,
}

PRODUCT_CATEGORIES = {
    "Electronics": (3000, 150000),
    "Home and Furniture": (2500, 90000),
    "Clothing": (1500, 18000),
    "Beauty": (500, 10000),
    "Sports and Outdoors": (1500, 60000),
    "Books and Stationery": (300, 8000),
    "Health and Personal Care": (500, 15000),
    "Grocery": (200, 5000),
}

CHANNELS = [
    "Website",
    "Mobile App",
    "Marketplace",
    "Physical Store",
]

PAYMENTS = [
    "Credit Card",
    "Debit Card",
    "Digital Wallet",
    "Buy Now Pay Later",
    "Gift Card",
]


def write_csv(name, fields, rows):
    with (OUTPUT / name).open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(fields)
        writer.writerows(rows)


def generate(
    seed,
    orders_count,
    customers_count,
    products_count,
):
    start_time = perf_counter()
    rng = random.Random(seed)

    if customers_count < 50:
        raise ValueError("At least 50 customers are required")

    if products_count < len(PRODUCT_CATEGORIES):
        raise ValueError("Insufficient products to cover all categories")

    if orders_count < customers_count:
        raise ValueError("Order count must be at least customer count")

    if orders_count % 2:
        raise ValueError("Order count must be even")

    OUTPUT.mkdir(parents=True, exist_ok=True)

    print("Generating Retail360 synthetic warehouse...")

    # ---------------------------------------------
    # 1. Geography dimension
    # ---------------------------------------------

    geography = []

    for region, states in REGIONS.items():
        for state in states.split(","):
            geography.append(
                (
                    len(geography) + 1,
                    state.strip(),
                    region,
                    "United States",
                )
            )

    assert len(geography) == 50

    write_csv(
        "DimGeography.csv",
        [
            "GeographyKey",
            "State",
            "Region",
            "Country",
        ],
        geography,
    )

    # ---------------------------------------------
    # 2. Date dimension
    # ---------------------------------------------

    first_date = date(2023, 1, 1)
    last_date = date(2025, 12, 31)

    dates = [
        first_date + timedelta(days=i) for i in range((last_date - first_date).days + 1)
    ]

    date_keys = [int(day.strftime("%Y%m%d")) for day in dates]

    write_csv(
        "DimDate.csv",
        [
            "DateKey",
            "Date",
            "Year",
            "Quarter",
            "MonthNumber",
            "MonthName",
            "YearMonth",
        ],
        [
            (
                key,
                day.isoformat(),
                day.year,
                (day.month - 1) // 3 + 1,
                day.month,
                day.strftime("%B"),
                day.strftime("%Y-%m"),
            )
            for key, day in zip(date_keys, dates)
        ],
    )

    # Simulated November and December demand uplift.
    weights = [1.6 if day.month in (11, 12) else 1.0 for day in dates]

    order_dates = rng.choices(
        date_keys,
        weights=weights,
        k=orders_count,
    )

    # ---------------------------------------------
    # 3. Customer dimension
    # ---------------------------------------------

    customers = []
    customer_geography = {}

    for customer_id in range(1, customers_count + 1):
        geography_key = (
            (customer_id - 1) % 50 + 1 if customer_id <= 50 else rng.randint(1, 50)
        )

        customer_geography[customer_id] = geography_key

        customers.append(
            (
                customer_id,
                f"CUST-{customer_id:07d}",
                rng.choices(
                    [
                        "Standard",
                        "Premium",
                        "Business",
                    ],
                    weights=[75, 20, 5],
                )[0],
            )
        )

    write_csv(
        "DimCustomer.csv",
        [
            "CustomerKey",
            "CustomerID",
            "CustomerTier",
        ],
        customers,
    )

    # ---------------------------------------------
    # 4. Product dimension
    # ---------------------------------------------

    products = []
    product_prices = {}

    categories = list(PRODUCT_CATEGORIES)

    for product_id in range(1, products_count + 1):
        category = categories[(product_id - 1) % len(categories)]

        low, high = PRODUCT_CATEGORIES[category]

        price = rng.randint(low, high)

        cost = price * rng.randint(40, 85) // 100

        product_prices[product_id] = (
            price,
            cost,
        )

        products.append(
            (
                product_id,
                f"SKU-{product_id:05d}",
                category,
                f"{category} Product {product_id}",
                price,
                cost,
            )
        )

    write_csv(
        "DimProduct.csv",
        [
            "ProductKey",
            "SKU",
            "Category",
            "ProductName",
            "ListPriceCents",
            "UnitCostCents",
        ],
        products,
    )

    # ---------------------------------------------
    # 5. Channel dimension
    # ---------------------------------------------

    write_csv(
        "DimChannel.csv",
        [
            "ChannelKey",
            "Channel",
        ],
        enumerate(CHANNELS, start=1),
    )

    # ---------------------------------------------
    # 6. Payment dimension
    # ---------------------------------------------

    write_csv(
        "DimPayment.csv",
        [
            "PaymentKey",
            "PaymentMethod",
        ],
        enumerate(PAYMENTS, start=1),
    )

    # ---------------------------------------------
    # 7. Fact sales table
    # ---------------------------------------------

    fields = [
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

    line_id = 0

    total_gross = 0
    total_discount = 0
    total_refunds = 0
    total_revenue = 0
    total_cogs = 0
    total_shipping = 0
    total_profit = 0
    total_quantity = 0

    returned_lines = 0
    loss_making_lines = 0

    print("Generating transactional fact table...")

    with (OUTPUT / "FactSales.csv").open(
        "w",
        newline="",
        encoding="utf-8",
    ) as file:
        writer = csv.writer(file)
        writer.writerow(fields)

        for order_id in range(1, orders_count + 1):
            # Every synthetic customer places
            # at least one order.
            customer_id = (
                order_id
                if order_id <= customers_count
                else rng.randint(
                    1,
                    customers_count,
                )
            )

            geography_key = customer_geography[customer_id]

            channel = rng.choices(
                [1, 2, 3, 4],
                weights=[35, 30, 25, 10],
            )[0]

            payment = rng.choices(
                [1, 2, 3, 4, 5],
                weights=[40, 25, 22, 10, 3],
            )[0]

            # Variable basket sizes averaging
            # exactly four lines per order.
            if order_id % 2:
                basket_size = rng.randint(1, 7)
                paired_size = 8 - basket_size
            else:
                basket_size = paired_size

            for _ in range(basket_size):
                line_id += 1

                product_id = rng.randint(
                    1,
                    products_count,
                )

                price, cost = product_prices[product_id]

                quantity = rng.choices(
                    [1, 2, 3, 4],
                    weights=[70, 20, 8, 2],
                )[0]

                gross = price * quantity

                discount_pct = rng.choices(
                    [0, 5, 10, 15, 20, 30],
                    weights=[40, 15, 15, 15, 10, 5],
                )[0]

                discount = gross * discount_pct // 100

                is_returned = int(rng.random() < 0.06)

                refund = gross - discount if is_returned else 0

                revenue = gross - discount - refund

                # Simplified assumption:
                # Returned inventory is recovered
                # and fully resalable.
                cogs = 0 if is_returned else cost * quantity

                shipping = 0 if channel == 4 else rng.randint(100, 1000)

                profit = revenue - cogs - shipping

                writer.writerow(
                    (
                        line_id,
                        order_id,
                        order_dates[order_id - 1],
                        customer_id,
                        product_id,
                        geography_key,
                        channel,
                        payment,
                        quantity,
                        gross,
                        discount,
                        refund,
                        revenue,
                        cogs,
                        shipping,
                        profit,
                        is_returned,
                    )
                )

                total_gross += gross
                total_discount += discount
                total_refunds += refund
                total_revenue += revenue
                total_cogs += cogs
                total_shipping += shipping
                total_profit += profit
                total_quantity += quantity

                returned_lines += is_returned

                loss_making_lines += int(profit < 0)

            if order_id % 50000 == 0:
                print(f"Processed {order_id:,} orders | {line_id:,} lines")

    # ---------------------------------------------
    # 8. Internal financial reconciliation
    # ---------------------------------------------

    assert line_id == orders_count * 4

    assert total_revenue == (total_gross - total_discount - total_refunds)

    assert total_profit == (total_revenue - total_cogs - total_shipping)

    elapsed = perf_counter() - start_time

    # ---------------------------------------------
    # 9. Benchmark report
    # ---------------------------------------------

    report = {
        "platform": "Retail360 V2",
        "developer": "Priyanshu Patra",
        "dataset_type": ("Synthetic US retail transactions"),
        "seed": seed,
        "currency": "USD",
        "period": "2023-2025",
        "orders": orders_count,
        "transaction_line_items": line_id,
        "customers": customers_count,
        "products": products_count,
        "states": len(geography),
        "regions": len(REGIONS),
        "categories": len(categories),
        "channels": len(CHANNELS),
        "payment_methods": len(PAYMENTS),
        "financial_summary": {
            "gross_sales_usd": total_gross / 100,
            "discount_usd": total_discount / 100,
            "refunds_usd": total_refunds / 100,
            "net_revenue_usd": total_revenue / 100,
            "cogs_usd": total_cogs / 100,
            "shipping_cost_usd": (total_shipping / 100),
            "contribution_profit_usd": (total_profit / 100),
            "units_ordered": total_quantity,
            "margin_pct": (
                round(
                    total_profit / total_revenue * 100,
                    2,
                )
                if total_revenue
                else None
            ),
            "average_order_value_usd": round(
                total_revenue / orders_count / 100,
                2,
            ),
        },
        "returned_lines": returned_lines,
        "return_rate_pct": round(
            returned_lines / line_id * 100,
            2,
        ),
        "loss_making_lines": loss_making_lines,
        "generation_seconds": round(elapsed, 4),
        "generation_rows_per_second": round(
            line_id / elapsed,
            2,
        ),
        "warehouse_size_mib": round(
            sum(path.stat().st_size for path in OUTPUT.glob("*.csv")) / 1024**2,
            2,
        ),
    }

    report_path = ROOT / "reports" / "warehouse_generation.json"

    report_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    report_path.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )

    print("\nRETAIL360 WAREHOUSE BENCHMARK")
    print("=" * 55)

    print(json.dumps(report, indent=2))

    print(f"\nReport saved to: {report_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description=("Retail360 synthetic US retail warehouse generator")
    )

    parser.add_argument(
        "--orders",
        type=int,
        default=250000,
    )

    parser.add_argument(
        "--customers",
        type=int,
        default=100000,
    )

    parser.add_argument(
        "--products",
        type=int,
        default=2000,
    )

    parser.add_argument(
        "--seed",
        type=int,
        default=42,
    )

    args = parser.parse_args()

    generate(
        args.seed,
        args.orders,
        args.customers,
        args.products,
    )
