from __future__ import annotations

import time
from typing import Literal

from app.schemas.app_blueprint import TelemetrySummary

# Pricing per 1M tokens (USD) — conservative estimates for Gemini 3.5 / 3.8 Flash
MODEL_PRICING_USD_PER_1M: dict[str, tuple[float, float]] = {
    "gemini-3.5-flash-lite": (0.10, 0.40),
    "gemini-3.8-flash": (0.30, 1.20),
}
USD_TO_EUR = 0.92


class TelemetryTracker:
    def __init__(
        self,
        session_id: str,
        gemini_mode: Literal["live", "mock_fallback"] = "mock_fallback",
    ) -> None:
        self.session_id = session_id
        self.gemini_mode: Literal["live", "mock_fallback"] = gemini_mode
        self.total_input_tokens: int = 0
        self.total_output_tokens: int = 0
        self.estimated_cost_usd: float = 0.0
        self.models_used: list[str] = []
        self._start_ts: float = time.perf_counter()
        self._duration_ms: int = 0

    def record_call(
        self,
        model: str,
        input_tokens: int,
        output_tokens: int,
        mode: Literal["live", "mock_fallback"] | None = None,
    ) -> None:
        if mode is not None:
            self.gemini_mode = mode
        self.total_input_tokens += max(0, input_tokens)
        self.total_output_tokens += max(0, output_tokens)
        if model not in self.models_used:
            self.models_used.append(model)
        in_rate, out_rate = MODEL_PRICING_USD_PER_1M.get(model, (0.20, 0.80))
        self.estimated_cost_usd += (
            (input_tokens / 1_000_000.0) * in_rate
            + (output_tokens / 1_000_000.0) * out_rate
        )
        self._duration_ms = int((time.perf_counter() - self._start_ts) * 1000)

    def finish(self) -> TelemetrySummary:
        self._duration_ms = max(
            self._duration_ms, int((time.perf_counter() - self._start_ts) * 1000)
        )
        return self.to_summary()

    def to_summary(self) -> TelemetrySummary:
        cost_usd = round(self.estimated_cost_usd, 6)
        cost_eur = round(cost_usd * USD_TO_EUR, 6)
        return TelemetrySummary(
            session_id=self.session_id,
            total_input_tokens=self.total_input_tokens,
            total_output_tokens=self.total_output_tokens,
            estimated_cost_usd=cost_usd,
            estimated_cost_eur=cost_eur,
            generation_duration_ms=self._duration_ms,
            models_used=list(self.models_used),
            gemini_mode=self.gemini_mode,
        )
