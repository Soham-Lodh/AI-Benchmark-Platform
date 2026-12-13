from typing import Literal
from pydantic import BaseModel, Field, ConfigDict, SecretStr, model_validator
from .catalog import CATEGORIES, DIFFICULTY
from .providers import MODEL_ID, safe_id


class Typed(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", allow_inf_nan=False)


Provider = Literal["openai", "anthropic", "gemini", "groq"]


class Connect(Typed):
    provider: Provider
    key: SecretStr = Field(min_length=8, max_length=512)
    allow_manual: bool = False


class TokenRates(Typed):
    input: float = Field(gt=0, le=1000000)
    output: float = Field(gt=0, le=1000000)


class Model(Typed):
    provider: Provider
    id: str = Field(pattern=MODEL_ID)

    free_tier_confirmed: bool = Field(default=False, strict=True)

    rates: TokenRates | None = None

    @model_validator(mode="after")
    def no_conflicting_prices(self):
        if self.rates and self.free_tier_confirmed:
            raise ValueError("Choose one source of pricing.")
        return self

    @property
    def key(self):
        return self.provider + "/" + self.id


class Config(Typed):
    models: list[Model] = Field(min_length=1, max_length=6)
    categories: list[str] = Field(
        default_factory=lambda: list(CATEGORIES), min_length=1, max_length=15
    )
    difficulties: list[str] = Field(
        default_factory=lambda: DIFFICULTY.copy(), min_length=1, max_length=4
    )
    mode: Literal["mixed", "models", "agents", "rubric", "context"] = "mixed"
    count: int = Field(default=15, ge=1, le=300)
    repetitions: int = Field(default=1, ge=1, le=5)
    budget: float = Field(default=1, ge=0, le=100000)
    policy: Literal["strict", "free", "uncapped"] = "strict"
    per_model: float | None = Field(default=None, ge=0, le=100000)
    minimum: float | None = Field(default=None, ge=0, le=100000)
    timeout: int = Field(default=60, ge=5, le=300)
    max_output: int = Field(default=1024, ge=64, le=8192)
    max_requests: int = Field(default=600, ge=1, le=5000)
    turns: int = Field(default=7, ge=1, le=10)
    seed: int = Field(default=42, ge=0, le=2147483647)
    temperature: float | None = Field(default=None, ge=0, le=1)
    judge: Model | None = None

    @model_validator(mode="after")
    def validate_options(self):
        if (
            self.policy == "strict"
            and self.minimum is not None
            and self.minimum > self.budget
        ):
            raise ValueError("Preferred minimum exceeds budget")
        if len(set(self.categories)) != len(self.categories) or len(
            set(self.difficulties)
        ) != len(self.difficulties):
            raise ValueError("Repeated selection")
        if not set(self.categories) <= set(CATEGORIES) or not set(
            self.difficulties
        ) <= set(DIFFICULTY):
            raise ValueError("Unknown category")
        if len({m.key for m in self.models}) != len(self.models) or not all(
            safe_id(m.id) for m in self.models
        ):
            raise ValueError("Invalid model selection")
        if self.count * self.repetitions * len(self.models) > 1800:
            raise ValueError("Task quota")
        if self.judge and (
            self.mode != "rubric"
            or not safe_id(self.judge.id)
            or self.judge.key in (m.key for m in self.models)
        ):
            raise ValueError("Judge must be independent")
        if self.mode == "context" and self.categories != ["evidence"]:
            raise ValueError("Select evidence for context mode")
        if self.mode == "rubric" and set(self.categories) & {
            "agents",
            "sql",
            "coding",
            "data",
        }:
            raise ValueError("Use text categories for rubrics")
        return self


class Lookup(Typed):
    q: str = Field(default="", max_length=140)
    feature: Literal["all", "text", "tools", "image", "structured"] = "all"
    offset: int = Field(default=0, ge=0, le=2000)
    limit: int = Field(default=50, ge=1, le=200)
    manual: str = Field(default="", max_length=140)


class Review(Typed):
    task: str = Field(max_length=100)
    score: float = Field(ge=0, le=1)
    reason: str = Field(min_length=2, max_length=500)


class Probe(Typed):
    id: str = Field(pattern=MODEL_ID)
    budget: float = Field(ge=0, le=5)
    uncapped: bool = False
    confirmed: bool

    @model_validator(mode="after")
    def check_confirmation(self):
        if not self.confirmed or not safe_id(self.id):
            raise ValueError("Confirmation required")
        return self
