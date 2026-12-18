import json
import re
from typing import Any

import numpy as np
import pandas as pd
import plotly.express as px

from core.config import get_settings
from core.llm_client import get_anthropic_client

settings = get_settings()

CHART_PROMPT_TEMPLATE = (
    "You are choosing how to visualize business analysis results. You are given "
    "only column names and computed summary statistics, never raw row-level data.\n\n"
    "Available columns by type: {columns}\n"
    "Computed analysis (operation -> summary): {results_summary}\n"
    "Question: {question}\n\n"
    'Return ONLY valid JSON, no markdown, in exactly this shape:\n'
    '{{"chart_type": "bar|line|scatter|histogram", "x": "column_name", '
    '"y": "column_name or null", "title": "short chart title", "color": "column_name or null"}}'
)

INSIGHT_PROMPT_TEMPLATE = (
    "You are a business analyst. Explain these results in 2-3 sentences for a "
    "non-technical manager. Use ONLY the numbers given below - never invent, "
    "round differently, or estimate any figure that isn't present.\n\n"
    "Computed numbers:\n{numbers}\n\n"
    "Context: {context}\n"
    "Question: {question}\n\n"
    "Return plain text only, no markdown, no preamble."
)


class AnalysisAgent:
    """Runs deterministic Pandas/NumPy analysis over SQL results, picks a
    chart (Claude decides the spec; Plotly renders it deterministically), and
    asks Claude to phrase - never compute - the final explanation."""

    @property
    def client(self):
        return get_anthropic_client()

    # --- orchestration ------------------------------------------------

    def analyze(self, results_df: pd.DataFrame, question: str = "") -> dict[str, Any]:
        df = self._coerce_numeric_columns(results_df.copy())
        numeric_cols = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
        date_cols = [c for c in df.columns if c not in numeric_cols and self._looks_like_date(df[c])]
        categorical_cols = [c for c in df.columns if c not in numeric_cols and c not in date_cols]

        operations_run: list[str] = []
        results: dict[str, Any] = {}

        if numeric_cols:
            results["descriptive_stats"] = self.descriptive_stats(df, numeric_cols)
            operations_run.append("descriptive_stats")

            results["outlier_detection"] = self.outlier_detection(df, numeric_cols[0])
            operations_run.append("outlier_detection")

        if len(numeric_cols) >= 2:
            results["correlation_matrix"] = self.correlation_matrix(df, numeric_cols)
            operations_run.append("correlation_matrix")

        if categorical_cols and numeric_cols:
            group_col, value_col = categorical_cols[0], numeric_cols[0]
            results["group_comparison"] = self.group_comparison(df, group_col, value_col)
            operations_run.append("group_comparison")
            results["contribution_analysis"] = self.contribution_analysis(df, value_col, group_col)
            operations_run.append("contribution_analysis")
            results["rank_by"] = self.rank_by(df, value_col)
            operations_run.append("rank_by")
            results["top_n"] = self.top_n(df, value_col, n=min(5, len(df)))
            operations_run.append("top_n")
            results["percentage_change"] = self.percentage_change(df, value_col, group_col)
            operations_run.append("percentage_change")
        elif numeric_cols:
            results["percentage_change"] = self.percentage_change(df, numeric_cols[0])
            operations_run.append("percentage_change")

        if date_cols and numeric_cols:
            date_col, value_col = date_cols[0], numeric_cols[0]
            sorted_df = df.sort_values(date_col)
            results["trend_analysis"] = self.trend_analysis(sorted_df, date_col, value_col)
            operations_run.append("trend_analysis")
            results["moving_average"] = self.moving_average(sorted_df, value_col)
            operations_run.append("moving_average")
            results["growth_rate"] = self.growth_rate(sorted_df, value_col, date_col)
            operations_run.append("growth_rate")
            results["period_comparison"] = self.period_comparison(sorted_df, value_col, date_col)
            operations_run.append("period_comparison")

        return {
            "operations_run": operations_run,
            "results": results,
            "source_data": self._clean_records(df.to_dict(orient="records")),
            "columns": {
                "numeric": numeric_cols,
                "date": date_cols,
                "categorical": categorical_cols,
            },
        }

    def select_chart(self, analysis_results: dict[str, Any], question: str) -> dict[str, Any]:
        columns = analysis_results.get("columns", {})
        prompt = CHART_PROMPT_TEMPLATE.format(
            columns=json.dumps(columns),
            results_summary=json.dumps(analysis_results.get("results", {}), default=str)[:4000],
            question=question,
        )
        response = self.client.messages.create(
            model=settings.claude_model,
            max_tokens=512,
            messages=[{"role": "user", "content": prompt}],
        )
        parsed = self._parse_json(response.content[0].text)
        return parsed or self._fallback_chart_spec(columns)

    def generate_chart(
        self, analysis_results: dict[str, Any], chart_spec: dict[str, Any]
    ) -> str | None:
        df = pd.DataFrame(analysis_results.get("source_data", []))
        if df.empty:
            return None

        chart_type = chart_spec.get("chart_type", "bar")
        x = chart_spec.get("x")
        y = chart_spec.get("y")
        color = chart_spec.get("color") if chart_spec.get("color") in df.columns else None
        title = chart_spec.get("title", "")

        if x not in df.columns:
            return None
        if chart_type != "histogram" and y not in df.columns:
            return None

        if chart_type == "line":
            fig = px.line(df, x=x, y=y, color=color, title=title)
        elif chart_type == "scatter":
            fig = px.scatter(df, x=x, y=y, color=color, title=title)
        elif chart_type == "histogram":
            fig = px.histogram(df, x=x, color=color, title=title)
        else:
            fig = px.bar(df, x=x, y=y, color=color, title=title, barmode="group")

        return fig.to_json()

    def generate_insight(
        self, question: str, analysis_results: dict[str, Any], sql_results_summary: str = ""
    ) -> str:
        numbers = json.dumps(analysis_results.get("results", {}), default=str)[:6000]
        prompt = INSIGHT_PROMPT_TEMPLATE.format(
            numbers=numbers, context=sql_results_summary, question=question
        )
        response = self.client.messages.create(
            model=settings.claude_model,
            max_tokens=512,
            messages=[{"role": "user", "content": prompt}],
        )
        return response.content[0].text.strip()

    # --- deterministic analytical operations ---------------------------

    def percentage_change(
        self, df: pd.DataFrame, value_col: str, group_col: str | None = None
    ) -> dict[str, Any]:
        if group_col and group_col in df.columns:
            pct = df.groupby(group_col)[value_col].apply(lambda s: s.pct_change() * 100)
        else:
            pct = df[value_col].pct_change() * 100
        pct = pct.replace([np.inf, -np.inf], np.nan)
        return {
            "values": self._clean_list(pct.tolist()),
            "mean_pct_change": self._clean(pct.mean()),
        }

    def rank_by(self, df: pd.DataFrame, value_col: str, ascending: bool = False) -> dict[str, Any]:
        ranked = df.sort_values(value_col, ascending=ascending)
        return {"ranked_rows": self._clean_records(ranked.to_dict(orient="records"))}

    def top_n(self, df: pd.DataFrame, value_col: str, n: int = 5) -> dict[str, Any]:
        top = df.nlargest(n, value_col)
        return {"top_rows": self._clean_records(top.to_dict(orient="records"))}

    def period_comparison(self, df: pd.DataFrame, value_col: str, period_col: str) -> dict[str, Any]:
        grouped = df.groupby(period_col)[value_col].sum().sort_index()
        payload: dict[str, Any] = {
            "periods": self._clean_records(grouped.reset_index().to_dict(orient="records"))
        }
        if len(grouped) >= 2:
            last, prev = grouped.iloc[-1], grouped.iloc[-2]
            payload.update(
                {
                    "latest_period": self._clean(grouped.index[-1]),
                    "previous_period": self._clean(grouped.index[-2]),
                    "latest_value": self._clean(last),
                    "previous_value": self._clean(prev),
                    "change_pct": self._clean((last - prev) / prev * 100) if prev else None,
                }
            )
        return payload

    def descriptive_stats(self, df: pd.DataFrame, numeric_cols: list[str]) -> dict[str, Any]:
        stats = {}
        for col in numeric_cols:
            series = df[col].dropna()
            if series.empty:
                continue
            stats[col] = {
                "mean": self._clean(series.mean()),
                "median": self._clean(series.median()),
                "std": self._clean(series.std()),
                "min": self._clean(series.min()),
                "max": self._clean(series.max()),
            }
        return stats

    def correlation_matrix(self, df: pd.DataFrame, numeric_cols: list[str]) -> dict[str, Any]:
        if len(numeric_cols) < 2:
            return {}
        corr = df[numeric_cols].corr()
        return {
            col: {other: self._clean(corr.loc[col, other]) for other in numeric_cols}
            for col in numeric_cols
        }

    def outlier_detection(self, df: pd.DataFrame, col: str) -> dict[str, Any]:
        series = df[col].dropna()
        if series.empty:
            return {"outlier_count": 0, "outlier_values": []}
        q1, q3 = series.quantile(0.25), series.quantile(0.75)
        iqr = q3 - q1
        lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
        outliers = series[(series < lower) | (series > upper)]
        return {
            "q1": self._clean(q1),
            "q3": self._clean(q3),
            "iqr": self._clean(iqr),
            "lower_bound": self._clean(lower),
            "upper_bound": self._clean(upper),
            "outlier_count": int(outliers.shape[0]),
            "outlier_values": self._clean_list(outliers.tolist()),
        }

    def trend_analysis(self, df: pd.DataFrame, date_col: str, value_col: str) -> dict[str, Any]:
        sub = df[[date_col, value_col]].dropna()
        if sub.shape[0] < 2:
            return {"slope": None, "direction": "insufficient_data"}
        dates = pd.to_datetime(sub[date_col])
        x = (dates - dates.min()).dt.days.to_numpy(dtype=float)
        y = sub[value_col].to_numpy(dtype=float)
        slope, intercept = np.polyfit(x, y, 1)
        direction = "increasing" if slope > 0 else "decreasing" if slope < 0 else "flat"
        return {"slope": self._clean(slope), "intercept": self._clean(intercept), "direction": direction}

    def group_comparison(self, df: pd.DataFrame, group_col: str, value_col: str) -> dict[str, Any]:
        grouped = df.groupby(group_col)[value_col].agg(["sum", "mean", "count"]).reset_index()
        return {"groups": self._clean_records(grouped.to_dict(orient="records"))}

    def contribution_analysis(
        self, df: pd.DataFrame, value_col: str, group_col: str
    ) -> dict[str, Any]:
        grouped = df.groupby(group_col)[value_col].sum()
        total = grouped.sum()
        pct = (grouped / total * 100) if total else grouped * 0
        combined = pd.DataFrame({"total": grouped, "pct_of_total": pct}).reset_index()
        return {"contributions": self._clean_records(combined.to_dict(orient="records"))}

    def moving_average(self, df: pd.DataFrame, value_col: str, window: int = 3) -> dict[str, Any]:
        ma = df[value_col].rolling(window=window, min_periods=1).mean()
        return {"moving_average": self._clean_list(ma.tolist()), "window": window}

    def growth_rate(self, df: pd.DataFrame, value_col: str, period_col: str) -> dict[str, Any]:
        grouped = df.groupby(period_col)[value_col].sum().sort_index()
        growth = grouped.pct_change() * 100
        return {
            "periods": self._clean_list(grouped.index.tolist()),
            "growth_rate_pct": self._clean_list(growth.tolist()),
        }

    # --- internal helpers -----------------------------------------------

    @staticmethod
    def _coerce_numeric_columns(df: pd.DataFrame) -> pd.DataFrame:
        """SQL drivers often return numeric SQL types (e.g. Postgres NUMERIC)
        as Python Decimal objects, which pandas stores as `object` dtype -
        invisible to is_numeric_dtype and silently excluded from every
        analysis operation. Recover real numeric columns without touching
        genuinely non-numeric ones (a column of coercion failures stays put)."""
        for col in df.columns:
            if df[col].dtype == object:
                coerced = pd.to_numeric(df[col], errors="coerce")
                if df[col].notna().any() and coerced.notna().sum() == df[col].notna().sum():
                    df[col] = coerced
        return df

    @staticmethod
    def _looks_like_date(series: pd.Series) -> bool:
        if pd.api.types.is_datetime64_any_dtype(series):
            return True
        if series.dtype == object:
            parsed = pd.to_datetime(series, errors="coerce")
            return parsed.notna().mean() > 0.8
        return False

    @staticmethod
    def _fallback_chart_spec(columns: dict[str, list[str]]) -> dict[str, Any]:
        categorical = columns.get("categorical", [])
        numeric = columns.get("numeric", [])
        date = columns.get("date", [])
        if date and numeric:
            return {"chart_type": "line", "x": date[0], "y": numeric[0], "title": "Trend", "color": None}
        if categorical and numeric:
            return {
                "chart_type": "bar",
                "x": categorical[0],
                "y": numeric[0],
                "title": "Comparison",
                "color": None,
            }
        if numeric:
            return {"chart_type": "histogram", "x": numeric[0], "y": None, "title": "Distribution", "color": None}
        return {"chart_type": "bar", "x": None, "y": None, "title": "", "color": None}

    @staticmethod
    def _parse_json(raw: str) -> dict[str, Any] | None:
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            cleaned = re.sub(r"^```[a-zA-Z]*\n?", "", cleaned)
            cleaned = re.sub(r"\n?```$", "", cleaned)
        try:
            return json.loads(cleaned.strip())
        except json.JSONDecodeError:
            match = re.search(r"\{.*\}", cleaned, re.DOTALL)
            if match:
                try:
                    return json.loads(match.group(0))
                except json.JSONDecodeError:
                    return None
            return None

    @staticmethod
    def _clean(value: Any) -> Any:
        if value is None:
            return None
        if isinstance(value, (np.integer,)):
            return int(value)
        if isinstance(value, (np.floating, float)):
            v = float(value)
            return None if np.isnan(v) else v
        if isinstance(value, (pd.Timestamp, np.datetime64)):
            return pd.Timestamp(value).isoformat()
        try:
            if pd.isna(value):
                return None
        except (TypeError, ValueError):
            pass
        return value

    @classmethod
    def _clean_list(cls, values: list[Any]) -> list[Any]:
        return [cls._clean(v) for v in values]

    @classmethod
    def _clean_records(cls, records: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [{k: cls._clean(v) for k, v in record.items()} for record in records]
