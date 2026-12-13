"""USD estimates in integer nano-dollars. All ledger operations are synchronous on one event loop."""

import math
from .providers import Failure

SOURCES = {
    "openai": "https://developers.openai.com/api/docs/models/gpt-4.1-mini",
    "anthropic": "https://platform.claude.com/docs/en/about-claude/pricing",
    "groq": "https://console.groq.com/docs/models",
    "gemini": "https://ai.google.dev/gemini-api/docs/pricing",
}
# Prices per million input, output and cached input tokens. Omit models without verified rates.
RATES = {
    "openai": {
        "gpt-4.1-mini": (0.40, 1.60, 0.10),
        "gpt-4.1-mini-2025-04-14": (0.40, 1.60, 0.10),
    },
    "anthropic": {
        "claude-sonnet-4-6": (3, 15, 0.30),
        "claude-opus-4-6": (5, 25, 0.50),
        "claude-opus-4-8": (5, 25, 0.50),
        "claude-sonnet-5": (2, 10, 0.20),
    },
    "gemini": {"gemini-3.1-flash-lite": (0.25, 1.50, 0.025)},
    "groq": {
        "openai/gpt-oss-120b": (0.33, 0.71, 0.33),
        "openai/gpt-oss-20b": (0.17, 0.36, 0.17),
    },
}


def pricing(provider, name):
    rates = RATES.get(provider, {}).get(name)
    return dict(
        date="2026-12-12",
        source=SOURCES.get(provider),
        usd_per_million=rates,
        status=("paid" if rates else "unknown"),
    )


def charge(price, usage):
    rates = price["usd_per_million"]
    if rates is None or not usage:
        return None
    i, o, c = rates
    return math.ceil(
        1000
        * (
            (usage["input"] - usage["cached"]) * i
            + usage["cached"] * c
            + usage["output"] * o
            + usage.get("cache_write", 0) * i
        )
    )


class BudgetError(Failure):
    pass


class Ledger:
    def __init__(self, cfg):
        self.cfg = cfg
        self.held = 0
        self.paid = 0
        self.models = {}
        self.unknown = False
        self.count = 0
        self.over = False

    def reserve(self, key, price, inputs, limit):
        cap = charge(price, dict(input=inputs, output=limit, cached=0))
        if self.count >= self.cfg.max_requests or self.over:
            raise BudgetError("Request or budget limit reached.")
        if self.cfg.policy == "free" and cap != 0:
            raise BudgetError("Free tier not confirmed for this model.")
        if cap is None and self.cfg.policy != "uncapped":
            raise BudgetError("Price unknown. Strict budget blocked this call.")
        amount = cap or 0
        if self.cfg.policy != "uncapped" and (
            self.paid + self.held + amount > int(self.cfg.budget * 1e9)
            or self.cfg.per_model is not None
            and self.models.get(key, 0) + amount > int(self.cfg.per_model * 1e9)
        ):
            raise BudgetError("Insufficient budget for the next reservation.")
        self.count += 1
        self.held += amount
        self.models[key] = self.models.get(key, 0) + amount
        if cap is None:
            self.unknown = True
        return cap

    def settle(self, key, cap, actual):
        if cap is None or actual is None:
            self.unknown = True
            return
        self.paid += actual
        self.held -= cap
        self.models[key] += actual - cap
        if actual > cap:
            self.over = True

    def info(self):
        return dict(
            requests=self.count,
            cost=None if self.unknown else self.paid / 1e9,
            known=self.paid / 1e9,
            reserved=self.held / 1e9,
            unknown=self.unknown,
            over=self.over,
        )
