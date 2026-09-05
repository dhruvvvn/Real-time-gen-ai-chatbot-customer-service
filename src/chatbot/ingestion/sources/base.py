from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List, Dict, Any

@dataclass
class SourceItem:
    identifier: str
    content: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    mime_type: str = "text/plain"

class BaseSource(ABC):
    def __init__(self, config: Dict[str, Any]):
        self.config = config

    @abstractmethod
    def scan(self) -> List[SourceItem]:
        """
        Scans the source and returns a list of SourceItems.
        Should handle its own errors for individual items and log them, 
        but still return the items it successfully processed.
        """
        pass
