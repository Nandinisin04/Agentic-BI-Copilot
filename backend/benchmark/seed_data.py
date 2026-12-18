"""Generates the fixed-seed synthetic sales dataset used by the benchmark
suite, and seeds it into Postgres as two related tables (`benchmark_customers`,
`benchmark_orders`) so join questions are meaningful. Deterministic (seed 42)
so the ground-truth values hardcoded in benchmark.py stay valid forever -
re-running this never changes the data.
"""

import numpy as np
import pandas as pd
from sqlalchemy import Engine, text

SEED = 42
N_CUSTOMERS = 100
N_ORDERS = 300
SEGMENTS = ["Enterprise", "SMB", "Consumer", "Mid-Market"]
REGIONS = ["East", "West", "North", "South"]

CUSTOMERS_TABLE = "benchmark_customers"
ORDERS_TABLE = "benchmark_orders"


def generate_dataset() -> tuple[pd.DataFrame, pd.DataFrame]:
    rng = np.random.default_rng(SEED)

    customer_segment = rng.choice(SEGMENTS, size=N_CUSTOMERS, p=[0.35, 0.3, 0.2, 0.15])
    customers = pd.DataFrame(
        {
            "customer_id": np.arange(1, N_CUSTOMERS + 1),
            "name": [f"Customer {i}" for i in range(1, N_CUSTOMERS + 1)],
            "segment": customer_segment,
        }
    )

    order_customer_id = rng.integers(1, N_CUSTOMERS + 1, size=N_ORDERS)
    order_segment = customers.set_index("customer_id").loc[order_customer_id, "segment"].to_numpy()
    region = rng.choice(REGIONS, size=N_ORDERS)

    base_revenue = np.where(np.isin(order_segment, ["Enterprise", "Mid-Market"]), 800, 150)
    revenue = np.round(rng.gamma(shape=2.0, scale=base_revenue / 2.0), 2)

    start = pd.Timestamp("2025-01-01")
    order_date = start + pd.to_timedelta(rng.integers(0, 365, size=N_ORDERS), unit="D")

    orders = pd.DataFrame(
        {
            "order_id": np.arange(1, N_ORDERS + 1),
            "customer_id": order_customer_id,
            "region": region,
            "order_date": order_date,
            "revenue": revenue,
        }
    ).sort_values("order_date").reset_index(drop=True)
    orders["order_id"] = np.arange(1, N_ORDERS + 1)

    return customers, orders


def seed_postgres(
    engine: Engine, data: tuple[pd.DataFrame, pd.DataFrame] | None = None
) -> tuple[pd.DataFrame, pd.DataFrame]:
    customers, orders = data if data is not None else generate_dataset()

    with engine.begin() as conn:
        conn.execute(text(f"DROP TABLE IF EXISTS {ORDERS_TABLE}"))
        conn.execute(text(f"DROP TABLE IF EXISTS {CUSTOMERS_TABLE}"))
        conn.execute(
            text(
                f"""
                CREATE TABLE {CUSTOMERS_TABLE} (
                    customer_id INTEGER PRIMARY KEY,
                    name TEXT NOT NULL,
                    segment TEXT NOT NULL
                )
                """
            )
        )
        conn.execute(
            text(
                f"""
                CREATE TABLE {ORDERS_TABLE} (
                    order_id INTEGER PRIMARY KEY,
                    customer_id INTEGER NOT NULL REFERENCES {CUSTOMERS_TABLE}(customer_id),
                    region TEXT NOT NULL,
                    order_date DATE NOT NULL,
                    revenue NUMERIC NOT NULL
                )
                """
            )
        )

    customers.to_sql(CUSTOMERS_TABLE, engine, if_exists="append", index=False)
    orders.to_sql(ORDERS_TABLE, engine, if_exists="append", index=False)
    return customers, orders


def get_schema() -> dict:
    return {
        "tables": [
            {
                "table_name": CUSTOMERS_TABLE,
                "columns": [
                    {"name": "customer_id", "type": "INTEGER"},
                    {"name": "name", "type": "TEXT"},
                    {"name": "segment", "type": "TEXT"},
                ],
                "primary_keys": ["customer_id"],
                "foreign_keys": [],
            },
            {
                "table_name": ORDERS_TABLE,
                "columns": [
                    {"name": "order_id", "type": "INTEGER"},
                    {"name": "customer_id", "type": "INTEGER"},
                    {"name": "region", "type": "TEXT"},
                    {"name": "order_date", "type": "DATE"},
                    {"name": "revenue", "type": "NUMERIC"},
                ],
                "primary_keys": ["order_id"],
                "foreign_keys": [
                    {
                        "constrained_columns": ["customer_id"],
                        "referred_table": CUSTOMERS_TABLE,
                        "referred_columns": ["customer_id"],
                    }
                ],
            },
        ],
        "suggested_join_paths": [
            {
                "from_table": ORDERS_TABLE,
                "from_columns": ["customer_id"],
                "to_table": CUSTOMERS_TABLE,
                "to_columns": ["customer_id"],
            }
        ],
    }


def get_merged_dataframe() -> pd.DataFrame:
    """The denormalized view used to compute benchmark ground-truth values -
    equivalent to what `orders JOIN customers` would return."""
    customers, orders = generate_dataset()
    return orders.merge(customers, on="customer_id")


if __name__ == "__main__":
    from sqlalchemy import create_engine

    engine = create_engine("postgresql+psycopg2://postgres:postgres@postgres:5432/agentic_bi")
    customers, orders = seed_postgres(engine)
    print(f"Seeded {len(customers)} customers and {len(orders)} orders")
