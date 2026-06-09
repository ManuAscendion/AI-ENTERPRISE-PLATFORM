"""
backend/core/cost_calculator.py
────────────────────────────────
Convert LLM token counts to USD and INR for every model in the system.
Prices sourced from official provider pricing pages (June 2024).
Update PRICING_USD when providers change rates.
"""

from __future__ import annotations

from typing import Dict, Tuple

# USD per 1 000 tokens  {model_id: (input_price, output_price)}
PRICING_USD: Dict[str, Tuple[float, float]] = {
    # Anthropic
    "claude-3-haiku-20240307":          (0.00025, 0.00125),
    "claude-3-5-sonnet-20241022":       (0.003,   0.015),
    "claude-3-opus-20240229":           (0.015,   0.075),
    # OpenAI
    "gpt-4o-mini":                      (0.00015, 0.0006),
    "gpt-4o":                           (0.005,   0.015),
    # Google
    "gemini/gemini-1.5-pro":            (0.00125, 0.005),
    "gemini/gemini-1.5-flash":          (0.000075, 0.0003),
    # Groq (open-source models via Groq cloud)
    "groq/llama3-8b-8192":              (0.00005, 0.00008),
    "groq/llama3-70b-8192":             (0.00059, 0.00079),
    # Cohere
    "cohere/rerank-english-v3.0":       (0.0,     0.0),   # billed per search, not tokens
}

USD_TO_INR = 83.5   # approximate; update as needed


def _get_pricing(model: str) -> Tuple[float, float]:
    """Fuzzy match model name to pricing table."""
    if model in PRICING_USD:
        return PRICING_USD[model]
    # partial match
    for key, price in PRICING_USD.items():
        if key.split("/")[-1] in model or model in key:
            return price
    return (0.001, 0.003)   # safe fallback


def calculate_cost(model: str, prompt_tokens: int, completion_tokens: int) -> Tuple[float, float]:
    """
    Returns (cost_usd, cost_inr).
    """
    input_price, output_price = _get_pricing(model)
    cost_usd = (prompt_tokens / 1000) * input_price + (completion_tokens / 1000) * output_price
    cost_inr = cost_usd * USD_TO_INR
    return round(cost_usd, 6), round(cost_inr, 4)


def extract_tokens_from_litellm(response: dict) -> Dict[str, int]:
    """Pull token counts from a LiteLLM response dict."""
    usage = response.get("usage", {})
    if hasattr(usage, "__dict__"):
        usage = usage.__dict__
    return {
        "prompt": usage.get("prompt_tokens", 0),
        "completion": usage.get("completion_tokens", 0),
        "total": usage.get("total_tokens", 0),
    }
