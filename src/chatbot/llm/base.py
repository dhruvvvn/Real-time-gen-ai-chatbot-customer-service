from abc import ABC, abstractmethod
from typing import Any, Dict

class BaseLLMClient(ABC):
    @abstractmethod
    def generate(self, prompt: str, system: str = None, **kwargs) -> str:
        """
        Generate text based on the given prompt and optional system instruction.
        """
        pass
