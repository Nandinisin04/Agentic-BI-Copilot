from anthropic import Anthropic

from core.config import get_settings

settings = get_settings()
_client: Anthropic | None = None


def get_anthropic_client() -> Anthropic:
    global _client
    if not settings.anthropic_api_key:
        raise RuntimeError(
            "ANTHROPIC_API_KEY is not set. Add it to your .env file to enable Claude-powered features."
        )
    if _client is None:
        _client = Anthropic(api_key=settings.anthropic_api_key)
    return _client
