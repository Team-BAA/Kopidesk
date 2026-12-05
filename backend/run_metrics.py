"""Estimate daily-run API spend from SDK response usage and newly generated audio."""

from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from time import monotonic

from agents import AgentHooks

from backend.models import RunMetrics

# Standard short-context USD per million tokens, input / cached input / output.
# https://developers.openai.com/api/docs/pricing (5 December 2026).
TOKEN_RATES = {
    "gpt-6-luna": (0.10, 0.01, 0.50),
    "gpt-6.1-terra": (1.00, 0.05, 5.00),
    "gpt-6.2-sol": (2.00, 0.10, 10.00),
}
SEARCH_USD = 10 / 1000
SPEECH_USD_PER_MINUTE = 0.015  # gpt-4o-mini-tts estimated output-minute cost.


@dataclass
class Meter:
    started: float = field(default_factory=monotonic)
    pending: int = 0
    missing_usage: bool = False
    input_tokens: int = 0
    cached: int = 0
    output_tokens: int = 0
    searches: int = 0
    audio_seconds: float = 0
    token_usd: float = 0

    def snapshot(self, completed: bool) -> RunMetrics:
        estimate = self.token_usd + self.searches * SEARCH_USD + self.audio_seconds / 60 * SPEECH_USD_PER_MINUTE
        return RunMetrics(elapsed_seconds=round(monotonic() - self.started, 3),
                          input_tokens=self.input_tokens, cached_input_tokens=self.cached,
                          output_tokens=self.output_tokens, web_search_calls=self.searches,
                          audio_seconds=round(self.audio_seconds, 3), estimated_usd=round(estimate, 8),
                          partial=self.missing_usage or self.pending > 0, completed=completed)


_active: ContextVar[Meter | None] = ContextVar("daily_run_meter", default=None)


@contextmanager
def measure() -> Iterator[Meter]:
    meter = Meter()
    token = _active.set(meter)
    try:
        yield meter
    finally:
        _active.reset(token)


class UsageHooks(AgentHooks):
    async def on_llm_start(self, context, agent, system_prompt, input_items):
        if meter := _active.get():
            meter.pending += 1

    async def on_llm_end(self, context, agent, response):
        if not (meter := _active.get()):
            return
        meter.pending -= 1
        usage = response.usage
        meter.searches += sum(item.type == "web_search_call" for item in response.output)
        meter.input_tokens += usage.input_tokens
        meter.output_tokens += usage.output_tokens
        cached = usage.input_tokens_details.cached_tokens
        meter.cached += cached
        rates = TOKEN_RATES.get(agent.model)
        if rates is None or not (usage.input_tokens or usage.output_tokens):
            meter.missing_usage = True
            return
        written = getattr(usage.input_tokens_details, "cache_write_tokens", 0) or 0
        # The SDK normalizes cache writes into one count. Use the provider split when available.
        details = (response.raw_usage or {}).get("input_tokens_details", {})
        retention = details.get("cache_write_tokens_details") or {}
        if written and not retention:
            meter.missing_usage = True
        long_writes = retention.get("ttl_12h_tokens", 0)
        standard, read, output = rates
        meter.token_usd += ((usage.input_tokens - cached - written) * standard + cached * read
                            + (written - long_writes) * standard * 1.25 + long_writes * standard * 2.5
                            + usage.output_tokens * output) / 1_000_000


hooks = UsageHooks()


def speech_started() -> None:
    if meter := _active.get():
        meter.pending += 1


def speech_received(seconds: float) -> None:
    if meter := _active.get():
        meter.pending -= 1
        meter.audio_seconds += seconds
