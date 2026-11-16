import httpx
import logging
from typing import Any, Dict
from chatbot.llm.base import BaseLLMClient
from chatbot.config import settings

logger = logging.getLogger(__name__)

class OllamaClient(BaseLLMClient):
    def __init__(self):
        self.base_url = settings.llm.base_url.rstrip("/").replace("localhost", "127.0.0.1", 1)
        self.model = settings.llm.model_name
        self.timeout = httpx.Timeout(180.0, connect=10.0)

    def generate(self, prompt: str, system: str = None, **kwargs) -> str:
        url = f"{self.base_url}/api/generate"
        
        payload = {
            "model": self.model,
            "prompt": prompt,
            "stream": False,
            "keep_alive": "30m",
            "options": {"num_predict": 220, "num_ctx": 2048},
        }
        
        if system:
            payload["system"] = system
            
        payload.update(kwargs)

        try:
            with httpx.Client(timeout=self.timeout) as client:
                response = client.post(url, json=payload)
                response.raise_for_status()
                data = response.json()
                return data.get("response", "")
        except Exception as e:
            logger.error(f"Ollama API error: {e}")
            raise RuntimeError(f"Failed to communicate with local LLM: {e}") from e

    def generate_with_image(self, prompt: str, base64_image: str) -> str:
        payload = {
            "model": settings.vision.vlm_model,
            "prompt": prompt,
            "images": [base64_image],
            "stream": False,
        }
        try:
            with httpx.Client(timeout=120.0) as client:
                response = client.post(f"{self.base_url}/api/generate", json=payload)
                response.raise_for_status()
                return response.json().get("response", "")
        except Exception as e:
            logger.error(f"Ollama vision API error: {e}")
            raise RuntimeError(f"Failed to communicate with local vision model: {e}") from e
