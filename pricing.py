"""Published standard text rates for OpenAI models used by the game."""

DEFAULT_OPENAI_MODEL = "gpt-4.1-mini"
OPENAI_PRICE_URL = "https://developers.openai.com/api/docs/models/gpt-4.1-mini"
OPENAI_RATES = {
    DEFAULT_OPENAI_MODEL: (0.40, 0.10, 1.60),
    "gpt-4.1-mini-2025-04-14": (0.40, 0.10, 1.60),
}


def openai_cost(
    model: str | None, usage: dict, service_tier: str | None
) -> float | None:
    """Estimate USD from uncached input, cached input and all completion tokens."""
    rates = OPENAI_RATES.get(model)
    if rates is None or service_tier not in (None, "default"):
        return None
    inputs = usage.get("prompt_tokens")
    outputs = usage.get("completion_tokens")
    cached = (usage.get("prompt_tokens_details") or {}).get("cached_tokens", 0)
    if any(type(n) is not int or n < 0 for n in (inputs, outputs, cached)):
        return None
    if cached > inputs:
        return None
    return ((inputs - cached) * rates[0] + cached * rates[1] + outputs * rates[2]) / 1e6
