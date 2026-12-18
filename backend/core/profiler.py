from typing import Any

import numpy as np
import pandas as pd
from sqlalchemy.engine import Engine
from sqlalchemy.inspection import inspect as sa_inspect


# App-internal tables that must never be exposed to users or the SQL agent,
# even when a user connects to the same Postgres database the app uses for
# its own bookkeeping (see core/models.py).
INTERNAL_TABLES = {"query_history"}


class DataProfiler:
    """Builds the ONLY view of the data the LLM ever sees: schema + statistics,
    never raw rows. Output feeds directly into the SQL agent (Phase 3)."""

    def profile_dataframe(self, df: pd.DataFrame) -> dict[str, Any]:
        columns = []
        numeric_cols = []
        categorical_cols = []
        id_like_cols = []

        for col in df.columns:
            series = df[col]
            dtype = str(series.dtype)
            null_count = int(series.isna().sum())
            row_count = len(series)
            col_info: dict[str, Any] = {
                "name": col,
                "dtype": dtype,
                "null_count": null_count,
                "null_percentage": round(null_count / row_count * 100, 2) if row_count else 0.0,
                "unique_count": int(series.nunique(dropna=True)),
                "sample_values": self._safe_samples(series),
            }

            if pd.api.types.is_numeric_dtype(series):
                non_null = series.dropna()
                col_info["min"] = float(non_null.min()) if not non_null.empty else None
                col_info["max"] = float(non_null.max()) if not non_null.empty else None
                numeric_cols.append(col)
            elif pd.api.types.is_datetime64_any_dtype(series):
                non_null = series.dropna()
                col_info["min"] = str(non_null.min()) if not non_null.empty else None
                col_info["max"] = str(non_null.max()) if not non_null.empty else None
            else:
                categorical_cols.append(col)

            if col.lower().endswith("_id") or col.lower() == "id":
                id_like_cols.append(col)

            columns.append(col_info)

        suggested_measures = [c for c in numeric_cols if c not in id_like_cols]

        return {
            "row_count": len(df),
            "column_count": len(df.columns),
            "columns": columns,
            "detected_relationships": id_like_cols,
            "suggested_measures": suggested_measures,
            "suggested_dimensions": categorical_cols,
        }

    def profile_postgres_schema(self, engine: Engine) -> dict[str, Any]:
        inspector = sa_inspect(engine)
        tables = []

        for table_name in inspector.get_table_names():
            if table_name in INTERNAL_TABLES:
                continue

            columns = [
                {
                    "name": col["name"],
                    "type": str(col["type"]),
                    "nullable": col["nullable"],
                }
                for col in inspector.get_columns(table_name)
            ]

            pk_constraint = inspector.get_pk_constraint(table_name)
            primary_keys = pk_constraint.get("constrained_columns", [])

            foreign_keys = [
                {
                    "constrained_columns": fk["constrained_columns"],
                    "referred_table": fk["referred_table"],
                    "referred_columns": fk["referred_columns"],
                }
                for fk in inspector.get_foreign_keys(table_name)
            ]

            tables.append(
                {
                    "table_name": table_name,
                    "columns": columns,
                    "primary_keys": primary_keys,
                    "foreign_keys": foreign_keys,
                }
            )

        suggested_join_paths = [
            {
                "from_table": table["table_name"],
                "from_columns": fk["constrained_columns"],
                "to_table": fk["referred_table"],
                "to_columns": fk["referred_columns"],
            }
            for table in tables
            for fk in table["foreign_keys"]
        ]

        return {
            "tables": tables,
            "suggested_join_paths": suggested_join_paths,
        }

    @staticmethod
    def _safe_samples(series: pd.Series, n: int = 5) -> list:
        samples = series.dropna().unique()[:n]
        result = []
        for value in samples:
            if isinstance(value, (np.integer,)):
                result.append(int(value))
            elif isinstance(value, (np.floating,)):
                result.append(float(value))
            else:
                result.append(str(value))
        return result
