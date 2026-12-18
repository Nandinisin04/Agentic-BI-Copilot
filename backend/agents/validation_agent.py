import json
import re
from typing import Any

from core.config import get_settings
from core.llm_client import get_anthropic_client

settings = get_settings()

TOLERANCE = 0.01  # 1%, per spec

EXTRACT_CLAIMS_PROMPT = (
    "Extract every distinct numerical claim from the text below. For each claim, "
    "give a short plain-language description, its numeric value, and its unit "
    "('%' , 'USD', 'count', or '' if unitless). A percentage decline like '-12%' "
    "has value -12, not 12.\n\n"
    "Text:\n{insight}\n\n"
    'Return ONLY valid JSON, no markdown, in exactly this shape:\n'
    '[{{"claim": "...", "value": <number>, "unit": "..."}}]\n'
    "If there are no numerical claims, return []."
)

REGENERATE_PROMPT_TEMPLATE = (
    "Your previous answer had unverifiable claims:\n{failed_checks}\n\n"
    "Rewrite the explanation using ONLY these exact computed numbers - do not use, "
    "round, or estimate any figure that isn't present here:\n{numbers}\n\n"
    "Question: {question}\n\n"
    "Explain in 2-3 sentences for a non-technical manager. Return plain text only, "
    "no markdown, no preamble."
)


class ValidationAgent:
    """Grounds every numeric claim in the LLM-written insight against the
    deterministic analysis numbers actually computed - the last line of
    defense against hallucinated figures. Claim extraction uses Claude
    (it's a language-understanding task); verifying each claim against the
    real numbers is plain Python, no LLM involved."""

    @property
    def client(self):
        return get_anthropic_client()

    def extract_claims(self, insight_text: str) -> list[dict[str, Any]]:
        if not insight_text or not insight_text.strip():
            return []
        prompt = EXTRACT_CLAIMS_PROMPT.format(insight=insight_text)
        response = self.client.messages.create(
            model=settings.claude_model,
            max_tokens=1024,
            messages=[{"role": "user", "content": prompt}],
        )
        parsed = self._parse_json(response.content[0].text)
        return parsed if isinstance(parsed, list) else []

    def verify_claims(
        self, claims: list[dict[str, Any]], analysis_results: dict[str, Any]
    ) -> dict[str, Any]:
        actual_values = self._flatten_numbers(analysis_results)
        checks = []
        for claim in claims:
            value = claim.get("value")
            actual = (
                self._find_closest(float(value), actual_values)
                if isinstance(value, (int, float)) and not isinstance(value, bool)
                else None
            )
            checks.append(
                {
                    "claim": claim.get("claim", ""),
                    "claimed_value": value,
                    "actual": actual,
                    "passed": actual is not None,
                }
            )
        return {"all_passed": all(c["passed"] for c in checks) if checks else True, "checks": checks}

    def validate(self, insight: str, analysis_results: dict[str, Any]) -> dict[str, Any]:
        claims = self.extract_claims(insight)
        report = self.verify_claims(claims, analysis_results)
        report["claims_extracted"] = len(claims)
        return report

    def regenerate_insight(
        self, question: str, analysis_results: dict[str, Any], failed_checks: list[dict[str, Any]]
    ) -> str:
        failed_text = (
            "; ".join(
                f"\"{c['claim']}\" (claimed {c['claimed_value']}, no matching computed value found)"
                for c in failed_checks
                if not c.get("passed")
            )
            or "unspecified"
        )
        numbers = json.dumps(analysis_results, default=str)[:6000]
        prompt = REGENERATE_PROMPT_TEMPLATE.format(
            failed_checks=failed_text, numbers=numbers, question=question
        )
        response = self.client.messages.create(
            model=settings.claude_model,
            max_tokens=512,
            messages=[{"role": "user", "content": prompt}],
        )
        return response.content[0].text.strip()

    # --- internal helpers -------------------------------------------------

    @staticmethod
    def _flatten_numbers(obj: Any, acc: list[float] | None = None) -> list[float]:
        if acc is None:
            acc = []
        if isinstance(obj, dict):
            for v in obj.values():
                ValidationAgent._flatten_numbers(v, acc)
        elif isinstance(obj, (list, tuple)):
            for v in obj:
                ValidationAgent._flatten_numbers(v, acc)
        elif isinstance(obj, (int, float)) and not isinstance(obj, bool):
            acc.append(float(obj))
        return acc

    @staticmethod
    def _find_closest(
        value: float, candidates: list[float], tolerance: float = TOLERANCE
    ) -> float | None:
        for candidate in candidates:
            denom = abs(candidate) if candidate != 0 else 1.0
            if abs(value - candidate) / denom <= tolerance:
                return candidate
        return None

    @staticmethod
    def _parse_json(raw: str) -> Any:
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            cleaned = re.sub(r"^```[a-zA-Z]*\n?", "", cleaned)
            cleaned = re.sub(r"\n?```$", "", cleaned)
        try:
            return json.loads(cleaned.strip())
        except json.JSONDecodeError:
            match = re.search(r"\[.*\]", cleaned, re.DOTALL)
            if match:
                try:
                    return json.loads(match.group(0))
                except json.JSONDecodeError:
                    return None
            return None
