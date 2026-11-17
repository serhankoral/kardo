"""Versioned, source-backed token price estimates (USD per million tokens)."""

from __future__ import annotations

from decimal import Decimal


PRICE_SCHEDULE_VERSION = "openai-standard-2026-11-17-v1"
LUNA_BENCHMARK_VERSION = "openai-gpt-6-luna-benchmark-2026-11-17-v1"
PRICE_SOURCE = "https://developers.openai.com/api/docs/pricing"

# Standard, short-context text rates. Cached input, cache writes, tool calls,
# regional uplifts, and non-standard service tiers need separate telemetry.
OPENAI_STANDARD_RATES: dict[str, tuple[Decimal, Decimal]] = {
    "gpt-6-luna": (Decimal("0.10"), Decimal("0.50")),
    "gpt-6.1-terra": (Decimal("1.00"), Decimal("5.00")),
    "gpt-6.1-sol": (Decimal("2.00"), Decimal("10.00")),
    "gpt-6-astra": (Decimal("10.00"), Decimal("50.00")),
}
_USD_PER_MILLION = Decimal("1000000")
_LONG_CONTEXT_LIMIT = 272_000
_LUNA_RATE = (Decimal("0.10"), Decimal("0.50"))


def estimate_token_cost(
    provider: str | None,
    model: str | None,
    input_tokens: int | None,
    output_tokens: int | None,
) -> tuple[str | None, str | None, str | None]:
    """Return actual-provider tariff math or an explicit GPT-6 Luna benchmark."""
    if not model or input_tokens is None or output_tokens is None:
        return None, None, None
    normalized_model = model.casefold().rsplit("/", 1)[-1]
    if normalized_model == "unknown" or input_tokens < 0 or output_tokens < 0:
        return None, None, None
    if input_tokens > _LONG_CONTEXT_LIMIT:
        return None, None, None
    is_openai = provider is not None and provider.casefold() in {"openai", "openai-api"}
    rates = OPENAI_STANDARD_RATES.get(normalized_model) if is_openai else None
    if rates is not None:
        version = PRICE_SCHEDULE_VERSION
        basis = "official_openai_model_rate_uncached_input"
    else:
        # The user requested Luna-equivalent comparison rates for other models.
        # This is a benchmark, never an assertion about their provider's invoice.
        rates = _LUNA_RATE
        version = LUNA_BENCHMARK_VERSION
        basis = "gpt_6_luna_reference_uncached_input"
    input_rate, output_rate = rates
    amount = (
        Decimal(input_tokens) * input_rate + Decimal(output_tokens) * output_rate
    ) / _USD_PER_MILLION
    return format(amount, ".12f"), version, basis
