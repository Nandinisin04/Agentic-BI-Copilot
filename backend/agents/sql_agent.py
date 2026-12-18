import json
import re
from typing import Any

import sqlparse
from sqlalchemy import text
from sqlalchemy.engine import Engine

from core.config import get_settings
from core.llm_client import get_anthropic_client

settings = get_settings()

FORBIDDEN_KEYWORDS = {
    "drop",
    "delete",
    "update",
    "insert",
    "alter",
    "truncate",
    "grant",
    "revoke",
    "create",
    "attach",
    "detach",
    "pragma",
}

SCHEMA_PROMPT_TEMPLATE = (
    "You are a data analyst assistant. Given the user question and the data schema "
    "below, identify which parts of the schema are relevant.\n\n"
    "Schema:\n{schema}\n\n"
    "Question: {question}\n\n"
    'Return ONLY valid JSON, no markdown, no explanation, in exactly this shape:\n'
    '{{"relevant_tables": ["..."], "relevant_columns": ["..."], '
    '"operation_type": "aggregation|comparison|trend|filter|join|ranking", '
    '"requires_join": true|false}}'
)

SQL_SYSTEM_PROMPT_TEMPLATE = (
    "You are a SQL generation engine for a business intelligence tool. "
    "You have access to these tables and columns ONLY, and no other data:\n{schema}\n\n"
    "{business_context}"
    "Rules:\n"
    "- Generate exactly one read-only SELECT query that answers the question.\n"
    "- Never use DROP, DELETE, UPDATE, INSERT, ALTER, TRUNCATE, GRANT, REVOKE, or CREATE.\n"
    "- Only reference tables and columns listed above.\n"
    "- Return ONLY the raw SQL. No explanation, no markdown code fences."
)

RETRY_USER_PROMPT_TEMPLATE = (
    "The previous SQL had this error:\n{error}\n\n"
    "Previous SQL:\n{previous_sql}\n\n"
    "Question: {question}\n\n"
    "Generate corrected SQL that fixes this error."
)


class SQLAgent:
    """Generates and validates SQL. The LLM only proposes SQL text; every
    query is deterministically validated and executed in Python before any
    result reaches the user (see validate_sql / execute_sql)."""

    @property
    def client(self):
        return get_anthropic_client()

    def understand_schema(self, question: str, schema: dict[str, Any]) -> dict[str, Any]:
        prompt = SCHEMA_PROMPT_TEMPLATE.format(
            schema=json.dumps(schema, default=str), question=question
        )
        response = self.client.messages.create(
            model=settings.claude_model,
            max_tokens=1024,
            messages=[{"role": "user", "content": prompt}],
        )
        raw = response.content[0].text
        parsed = self._parse_json(raw)
        return parsed or {
            "relevant_tables": [],
            "relevant_columns": [],
            "operation_type": "unknown",
            "requires_join": False,
        }

    def generate_sql(
        self, question: str, schema: dict[str, Any], business_context: str = ""
    ) -> str:
        context_block = f"{business_context}\n\n" if business_context else ""
        system_prompt = SQL_SYSTEM_PROMPT_TEMPLATE.format(
            schema=json.dumps(schema, default=str), business_context=context_block
        )
        response = self.client.messages.create(
            model=settings.claude_model,
            max_tokens=1024,
            system=system_prompt,
            messages=[{"role": "user", "content": question}],
        )
        return self._strip_markdown_fences(response.content[0].text.strip())

    def regenerate_sql(
        self, question: str, schema: dict[str, Any], previous_sql: str, error: str
    ) -> str:
        system_prompt = SQL_SYSTEM_PROMPT_TEMPLATE.format(
            schema=json.dumps(schema, default=str), business_context=""
        )
        user_prompt = RETRY_USER_PROMPT_TEMPLATE.format(
            error=error, previous_sql=previous_sql, question=question
        )
        response = self.client.messages.create(
            model=settings.claude_model,
            max_tokens=1024,
            system=system_prompt,
            messages=[{"role": "user", "content": user_prompt}],
        )
        return self._strip_markdown_fences(response.content[0].text.strip())

    def validate_sql(self, sql: str, schema: dict[str, Any]) -> dict[str, Any]:
        errors: list[str] = []
        sql = (sql or "").strip()

        if not sql:
            return {"valid": False, "errors": ["Generated SQL is empty."]}

        parsed = sqlparse.parse(sql)
        if not parsed:
            return {"valid": False, "errors": ["SQL failed to parse."]}

        if len(parsed) > 1 and any(stmt.token_first(skip_ws=True) for stmt in parsed[1:]):
            errors.append("Only a single SQL statement is allowed.")

        statement = parsed[0]
        stmt_type = statement.get_type()
        if stmt_type != "SELECT":
            errors.append(f"Only SELECT statements are allowed, got: {stmt_type}")

        lowered = sql.lower()
        for keyword in FORBIDDEN_KEYWORDS:
            if re.search(rf"\b{keyword}\b", lowered):
                errors.append(f"Forbidden keyword detected: {keyword.upper()}")

        known_tables, known_columns = self._known_identifiers(schema)
        referenced_tables, aliases = self._extract_tables_and_aliases(statement)
        if known_tables:
            for table in referenced_tables:
                if table not in known_tables:
                    errors.append(f"Unknown table referenced: {table}")

        if known_columns:
            select_aliases = self._extract_select_aliases(statement)
            allowed_names = referenced_tables | set(aliases.keys()) | select_aliases
            for column in self._extract_column_candidates(statement, allowed_names):
                if column.lower() not in known_columns:
                    errors.append(f"Unknown column referenced: {column}")

        return {"valid": len(errors) == 0, "errors": errors}

    def execute_sql(self, sql: str, engine: Engine) -> list[dict[str, Any]]:
        with engine.connect() as conn:
            result = conn.execute(text(sql))
            return [dict(row) for row in result.mappings()]

    def retry_loop(
        self,
        question: str,
        schema: dict[str, Any],
        engine: Engine,
        business_context: str = "",
        max_retries: int = 3,
    ) -> dict[str, Any]:
        sql = ""
        errors: list[str] = []
        corrections: list[dict[str, Any]] = []

        for attempt in range(1, max_retries + 1):
            if attempt == 1:
                sql = self.generate_sql(question, schema, business_context)
            else:
                sql = self.regenerate_sql(question, schema, sql, "; ".join(errors))

            validation = self.validate_sql(sql, schema)
            if not validation["valid"]:
                errors = validation["errors"]
                corrections.append({"attempt": attempt, "sql": sql, "errors": errors})
                if attempt == max_retries:
                    return {
                        "sql": sql,
                        "results": None,
                        "attempts": attempt,
                        "success": False,
                        "errors": errors,
                        "corrections": corrections,
                    }
                continue

            try:
                results = self.execute_sql(sql, engine)
                return {
                    "sql": sql,
                    "results": results,
                    "attempts": attempt,
                    "success": True,
                    "errors": [],
                    "corrections": corrections,
                }
            except Exception as exc:  # noqa: BLE001 - surfaced to the retry prompt
                errors = [str(exc)]
                corrections.append({"attempt": attempt, "sql": sql, "errors": errors})
                if attempt == max_retries:
                    return {
                        "sql": sql,
                        "results": None,
                        "attempts": attempt,
                        "success": False,
                        "errors": errors,
                        "corrections": corrections,
                    }

        return {
            "sql": sql,
            "results": None,
            "attempts": max_retries,
            "success": False,
            "errors": errors or ["Max retries exceeded."],
            "corrections": corrections,
        }

    # --- internal helpers -------------------------------------------------

    @staticmethod
    def _parse_json(raw: str) -> dict[str, Any] | None:
        cleaned = SQLAgent._strip_markdown_fences(raw).strip()
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            match = re.search(r"\{.*\}", cleaned, re.DOTALL)
            if match:
                try:
                    return json.loads(match.group(0))
                except json.JSONDecodeError:
                    return None
            return None

    @staticmethod
    def _strip_markdown_fences(text_value: str) -> str:
        stripped = text_value.strip()
        if stripped.startswith("```"):
            stripped = re.sub(r"^```[a-zA-Z]*\n?", "", stripped)
            stripped = re.sub(r"\n?```$", "", stripped)
        return stripped.strip()

    @staticmethod
    def _known_identifiers(schema: dict[str, Any]) -> tuple[set[str], set[str]]:
        tables = {t["table_name"].lower() for t in schema.get("tables", [])}
        columns = {
            col["name"].lower() for t in schema.get("tables", []) for col in t.get("columns", [])
        }
        return tables, columns

    @staticmethod
    def _extract_tables_and_aliases(
        statement: sqlparse.sql.Statement,
    ) -> tuple[set[str], dict[str, str]]:
        """Walks the (non-flattened) FROM/JOIN clauses to collect real table
        names and any aliases assigned to them, e.g. 'FROM orders o' ->
        tables={'orders'}, aliases={'o': 'orders'}. Table names and aliases
        are excluded from column-reference checking in
        _extract_column_candidates, since they are not columns."""
        tables: set[str] = set()
        aliases: dict[str, str] = {}
        tokens = [t for t in statement.tokens if not t.is_whitespace]

        for i, token in enumerate(tokens):
            is_from_or_join = token.ttype is sqlparse.tokens.Keyword and (
                token.value.upper() == "FROM" or "JOIN" in token.value.upper()
            )
            if not is_from_or_join or i + 1 >= len(tokens):
                continue

            nxt = tokens[i + 1]
            identifiers: list[Any] = []
            if isinstance(nxt, sqlparse.sql.IdentifierList):
                identifiers = list(nxt.get_identifiers())
            elif isinstance(nxt, sqlparse.sql.Identifier):
                identifiers = [nxt]
            elif nxt.ttype in (sqlparse.tokens.Name, None):
                tables.add(nxt.value.strip('"`[]').lower())
                continue

            for ident in identifiers:
                real_name = (ident.get_real_name() or "").strip('"`[]')
                alias = ident.get_alias()
                if real_name:
                    tables.add(real_name.lower())
                if alias:
                    aliases[alias.lower()] = real_name.lower()

        return tables, aliases

    @staticmethod
    def _extract_select_aliases(statement: sqlparse.sql.Statement) -> set[str]:
        """Collects output aliases from the SELECT list (e.g. the
        'total_revenue' in 'SUM(revenue) AS total_revenue'). These are valid
        to reference elsewhere in the same query - most commonly
        'ORDER BY total_revenue DESC' after a GROUP BY - so they must not be
        flagged as unknown columns."""
        aliases: set[str] = set()
        tokens = [t for t in statement.tokens if not t.is_whitespace]
        in_select = False

        for token in tokens:
            if token.ttype is sqlparse.tokens.DML and token.value.upper() == "SELECT":
                in_select = True
                continue
            if not in_select:
                continue
            if token.ttype is sqlparse.tokens.Keyword and token.value.upper() == "FROM":
                break

            identifiers: list[Any] = []
            if isinstance(token, sqlparse.sql.IdentifierList):
                identifiers = list(token.get_identifiers())
            elif isinstance(token, sqlparse.sql.Identifier):
                identifiers = [token]

            for ident in identifiers:
                alias = ident.get_alias()
                if alias:
                    aliases.add(alias.strip('"`[]').lower())

        return aliases

    @staticmethod
    def _extract_column_candidates(
        statement: sqlparse.sql.Statement, skip_names: set[str]
    ) -> list[str]:
        """Best-effort extraction of identifiers that look like column
        references: bare names and the right-hand side of dotted
        'alias.column' refs, excluding table names, join aliases, SELECT-list
        output aliases, SQL keywords, function-call names (identifier
        immediately followed by '('), and alias definitions (identifier
        immediately preceded by AS). This is a heuristic, not a full SQL
        parser, so it favors avoiding false positives on complex expressions
        over catching every misuse."""
        significant = [t for t in statement.flatten() if not t.is_whitespace]
        candidates = []

        for i, token in enumerate(significant):
            if token.ttype is sqlparse.tokens.Punctuation:
                continue
            is_name_like = token.ttype in (
                sqlparse.tokens.Name,
                sqlparse.tokens.Name.Placeholder,
            ) or (token.ttype is None and re.match(r"^[a-zA-Z_]\w*$", token.value))
            if not is_name_like:
                continue

            value = token.value.strip('"`[]')
            upper = value.upper()
            if upper in sqlparse.keywords.KEYWORDS or upper in (
                "AS",
                "AND",
                "OR",
                "NULL",
                "TRUE",
                "FALSE",
            ):
                continue

            next_is_paren = (
                i + 1 < len(significant)
                and significant[i + 1].ttype is sqlparse.tokens.Punctuation
                and significant[i + 1].value == "("
            )
            prev_is_as = i > 0 and significant[i - 1].value.upper() == "AS"
            if next_is_paren or prev_is_as or value.lower() in skip_names:
                continue

            candidates.append(value)

        return candidates
