"""Google Gemini API service with structured JSON output and deterministic fallback."""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, Optional, Type, TypeVar

from pydantic import BaseModel

from app.config import Settings, get_settings

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)


class GeminiService:
    """Wraps Google Gemini SDK with schema validation and resilient mock fallback."""

    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or get_settings()
        self._client = None
        if self.settings.has_gemini_key:
            try:
                from google import genai  # type: ignore

                self._client = genai.Client(api_key=self.settings.gemini_api_key)
                logger.info("Gemini client initialized (model=%s)", self.settings.gemini_model)
            except Exception as exc:
                logger.warning("Failed to initialize Gemini client, using fallback: %s", exc)
                self._client = None

    @property
    def is_live(self) -> bool:
        return self._client is not None and not self.settings.demo_mode

    def generate_structured(
        self,
        prompt: str,
        response_model: Type[T],
        fallback_factory: Any,
        system_instruction: str = "",
    ) -> tuple[T, str]:
        """
        Attempt Gemini structured JSON generation and validate via Pydantic.
        Falls back cleanly to deterministic logic if API key is unavailable or call fails.
        """
        if self._client is not None and self.settings.has_gemini_key:
            try:
                from google.genai import types  # type: ignore

                config = types.GenerateContentConfig(
                    system_instruction=system_instruction or (
                        "You are an emergency operations AI agent. Respond strictly with valid JSON "
                        "matching the requested schema. Never invent non-existent resources."
                    ),
                    response_mime_type="application/json",
                    response_schema=response_model,
                    temperature=0.2,
                )
                response = self._client.models.generate_content(
                    model=self.settings.gemini_model,
                    contents=prompt,
                    config=config,
                )
                raw_text = getattr(response, "text", None) or ""
                parsed_json = json.loads(raw_text)
                validated = response_model.model_validate(parsed_json)
                return validated, f"gemini:{self.settings.gemini_model}"
            except Exception as exc:
                logger.warning("Gemini structured generation fallback triggered: %s", exc)

        result: T = fallback_factory()
        return result, "simulated-deterministic"

    def summarize_plan(self, context: Dict[str, Any], fallback_text: str) -> tuple[str, str]:
        """Generate a concise human-readable explanation for an approval plan."""
        if self._client is not None and self.settings.has_gemini_key:
            try:
                prompt = (
                    "Summarize this emergency relief plan concisely (3-4 sentences) for a human "
                    "command supervisor reviewing dispatch approval. Highlight severity priorities, "
                    "resource allocation coverage, and route adaptations:\n"
                    f"{json.dumps(context, default=str)}"
                )
                response = self._client.models.generate_content(
                    model=self.settings.gemini_model,
                    contents=prompt,
                )
                text = (getattr(response, "text", None) or "").strip()
                if text:
                    return text, f"gemini:{self.settings.gemini_model}"
            except Exception as exc:
                logger.warning("Gemini summary fallback triggered: %s", exc)

        return fallback_text, "simulated-deterministic"
