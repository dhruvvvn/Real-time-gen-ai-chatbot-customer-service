"""Thin wrapper around the existing OllamaClient (Dependency Inversion: the
domain bots depend on BaseLLMClient behaviour, not on Ollama details).

Adds: availability check (cached), longer timeout, token budget, and a
`None` return instead of an exception so callers can fall back to
extractive answers when the LLM is down.
"""
import logging
import os
import time
from typing import Optional

import httpx

from chatbot.config import settings
from chatbot.llm.ollama import OllamaClient

logger = logging.getLogger(__name__)

DOMAIN_LLM_TIMEOUT = float(os.getenv("DOMAIN_LLM_TIMEOUT", "240"))


class DomainLLM:
    def __init__(self):
        self.client = OllamaClient()
        self.client.timeout = httpx.Timeout(DOMAIN_LLM_TIMEOUT)
        self._available: Optional[bool] = None
        self._checked_at = 0.0

    @property
    def model(self) -> str:
        return self.client.model

    def available(self) -> bool:
        if self._available is True and time.time() - self._checked_at < 30:
            return True
        try:
            url = settings.llm.base_url.rstrip("/").replace("localhost", "127.0.0.1", 1)
            with httpx.Client(timeout=6.0) as c:
                models = [m.get("name", "") for m in c.get(f"{url}/api/tags").json().get("models", [])]
            self._available = any(m.split(":")[0] == self.model.split(":")[0] for m in models)
        except Exception:
            self._available = False
        self._checked_at = time.time()
        return self._available

    def generate(self, prompt: str, system: Optional[str] = None, max_tokens: int = 350,
                 temperature: float = 0.2, num_ctx: int = 3072) -> Optional[str]:
        if not self.available():
            return None
        for attempt in range(2):
            try:
                text = self.client.generate(
                    prompt, system=system,
                    options={"num_predict": max_tokens, "num_ctx": num_ctx, "temperature": temperature},
                )
                if text and text.strip():
                    return text.strip()
            except Exception as e:
                logger.warning("LLM generation attempt %d failed: %s", attempt + 1, e)
                self._available = None
                time.sleep(0.5)
        return None


llm = DomainLLM()
