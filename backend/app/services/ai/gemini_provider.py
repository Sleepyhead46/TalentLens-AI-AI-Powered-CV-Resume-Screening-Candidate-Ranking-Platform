import asyncio
import json
import time
from typing import Optional, Type, TypeVar
from google import genai
from google.genai import types
from pydantic import BaseModel
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from app.core.config import settings
from app.core.logging import get_logger
from app.services.ai.base import BaseLLMProvider, LLMResponse, LLMUsage

logger = get_logger(__name__)
T = TypeVar("T", bound=BaseModel)

# Approximate USD per 1M tokens for cost estimation
GEMINI_PRICING = {
    "gemini-2.5-flash": {"input": 0.15, "output": 0.60},
    "gemini-2.5-pro": {"input": 1.25, "output": 5.00},
    "gemini-2.0-flash": {"input": 0.10, "output": 0.40},
}


class GeminiProvider(BaseLLMProvider):
    provider_name = "gemini"

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or settings.GEMINI_API_KEY
        self._client = genai.Client(api_key=self.api_key) if self.api_key else None

    def _estimate_cost(self, model: str, input_tokens: int, output_tokens: int) -> float:
        pricing = GEMINI_PRICING.get(model, {"input": 0.15, "output": 0.60})
        return round(
            (input_tokens / 1_000_000) * pricing["input"]
            + (output_tokens / 1_000_000) * pricing["output"],
            6,
        )

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=8),
        retry=retry_if_exception_type((TimeoutError, ConnectionError, RuntimeError)),
        reraise=True,
    )
    async def generate_structured(
        self,
        prompt: str,
        response_schema: Type[T],
        system_instruction: Optional[str] = None,
        model: Optional[str] = None,
        temperature: float = 0.1,
    ) -> LLMResponse:
        if not self._client:
            raise RuntimeError("GEMINI_API_KEY is not configured")

        target_model = model or settings.GEMINI_FLASH_MODEL
        start = time.perf_counter()

        config = types.GenerateContentConfig(
            temperature=temperature,
            response_mime_type="application/json",
            response_schema=response_schema,
            system_instruction=system_instruction,
        )

        def _call():
            return self._client.models.generate_content(
                model=target_model,
                contents=prompt,
                config=config,
            )

        resp = await asyncio.wait_for(
            asyncio.to_thread(_call),
            timeout=settings.LLM_REQUEST_TIMEOUT_SECONDS,
        )
        latency_ms = int((time.perf_counter() - start) * 1000)

        raw_text = resp.text or "{}"
        parsed = response_schema.model_validate_json(raw_text)

        usage_meta = getattr(resp, "usage_metadata", None)
        in_tok = getattr(usage_meta, "prompt_token_count", 0) or 0
        out_tok = getattr(usage_meta, "candidates_token_count", 0) or 0
        tot_tok = getattr(usage_meta, "total_token_count", in_tok + out_tok) or (in_tok + out_tok)

        return LLMResponse(
            content=raw_text,
            parsed=parsed,
            model=target_model,
            provider=self.provider_name,
            latency_ms=latency_ms,
            usage=LLMUsage(
                input_tokens=in_tok,
                output_tokens=out_tok,
                total_tokens=tot_tok,
                estimated_cost_usd=self._estimate_cost(target_model, in_tok, out_tok),
            ),
        )

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=8),
        retry=retry_if_exception_type((TimeoutError, ConnectionError, RuntimeError)),
        reraise=True,
    )
    async def generate_text(
        self,
        prompt: str,
        system_instruction: Optional[str] = None,
        model: Optional[str] = None,
        temperature: float = 0.2,
    ) -> LLMResponse:
        if not self._client:
            raise RuntimeError("GEMINI_API_KEY is not configured")

        target_model = model or settings.GEMINI_FLASH_MODEL
        start = time.perf_counter()
        config = types.GenerateContentConfig(
            temperature=temperature,
            system_instruction=system_instruction,
        )

        def _call():
            return self._client.models.generate_content(
                model=target_model,
                contents=prompt,
                config=config,
            )

        resp = await asyncio.wait_for(
            asyncio.to_thread(_call),
            timeout=settings.LLM_REQUEST_TIMEOUT_SECONDS,
        )
        latency_ms = int((time.perf_counter() - start) * 1000)
        usage_meta = getattr(resp, "usage_metadata", None)
        in_tok = getattr(usage_meta, "prompt_token_count", 0) or 0
        out_tok = getattr(usage_meta, "candidates_token_count", 0) or 0

        return LLMResponse(
            content=resp.text or "",
            model=target_model,
            provider=self.provider_name,
            latency_ms=latency_ms,
            usage=LLMUsage(
                input_tokens=in_tok,
                output_tokens=out_tok,
                total_tokens=in_tok + out_tok,
                estimated_cost_usd=self._estimate_cost(target_model, in_tok, out_tok),
            ),
        )
