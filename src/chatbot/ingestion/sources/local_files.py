import os
import logging
from typing import List, Dict, Any
from chatbot.ingestion.sources.base import BaseSource, SourceItem

logger = logging.getLogger(__name__)

class LocalDirectorySource(BaseSource):
    def scan(self) -> List[SourceItem]:
        path = self.config.get("path", "")
        extensions = {
            ext.lower() if ext.startswith(".") else f".{ext.lower()}"
            for ext in self.config.get("extensions", [".txt", ".md", ".pdf", ".html"])
        }
        recursive = self.config.get("recursive", True)

        if not os.path.isdir(path):
            raise FileNotFoundError(f"Source directory not found: {path}")

        items = []
        for root, _, files in os.walk(path):
            for file in files:
                ext = os.path.splitext(file)[1].lower()
                if ext in extensions:
                    file_path = os.path.join(root, file)
                    # Normalize identifier to use forward slashes relative to base path
                    identifier = os.path.relpath(file_path, path).replace("\\", "/")
                    
                    try:
                        content, mime_type = self._read_file(file_path, ext)
                        if content:
                            items.append(SourceItem(
                                identifier=identifier,
                                content=content,
                                mime_type=mime_type,
                                metadata={"filename": file, "extension": ext}
                            ))
                    except Exception as e:
                        logger.warning(f"Failed to read file {file_path}: {e}")
            
            if not recursive:
                break
                
        return items

    def _read_file(self, file_path: str, ext: str) -> tuple[str, str]:
        if ext == ".pdf":
            import fitz  # PyMuPDF

            text = ""
            with fitz.open(file_path) as doc:
                for page in doc:
                    text += page.get_text()
            return text, "application/pdf"
            
        elif ext == ".html":
            from bs4 import BeautifulSoup

            with open(file_path, "r", encoding="utf-8", errors="replace") as f:
                soup = BeautifulSoup(f.read(), "html.parser")
                return soup.get_text(separator=" ", strip=True), "text/html"
                
        else: # txt, md
            with open(file_path, "r", encoding="utf-8", errors="replace") as f:
                return f.read(), "text/plain"

def get_source_instance(source_type: str, config: Dict[str, Any]) -> BaseSource:
    if source_type == "local_directory":
        return LocalDirectorySource(config)
    else:
        raise ValueError(f"Unknown source type: {source_type}")
