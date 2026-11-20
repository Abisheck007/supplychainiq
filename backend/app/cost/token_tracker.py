from __future__ import annotations

from typing import Any, Dict
from app.cost.money import whole_tokens


class TokenTracker:
    def track(
        self, *, input_tokens: int = 0, output_tokens: int = 0,
        cached_tokens: int = 0,
    ) -> Dict[str, Any]:
        input_tokens = whole_tokens(input_tokens, name="input_tokens")
        output_tokens = whole_tokens(output_tokens, name="output_tokens")
        cached_tokens = whole_tokens(cached_tokens, name="cached_tokens")
        if cached_tokens > input_tokens:
            raise ValueError("cached_tokens cannot exceed input_tokens")
        return {
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "cached_tokens": cached_tokens,
            "uncached_input_tokens": input_tokens - cached_tokens,
            "total_tokens": input_tokens + output_tokens,
        }


token_tracker = TokenTracker()
