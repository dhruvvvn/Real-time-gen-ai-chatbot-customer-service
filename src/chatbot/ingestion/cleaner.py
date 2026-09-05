import re
import unicodedata

class TextCleaner:
    @staticmethod
    def clean(text: str) -> str:
        """
        Cleans and normalizes text for embedding.
        """
        if not text:
            return ""

        # Remove null bytes
        text = text.replace('\x00', '')
        
        # Normalize Unicode characters (e.g., combining characters)
        text = unicodedata.normalize("NFC", text)
        
        # Collapse multiple spaces into one
        text = re.sub(r'[ \t]+', ' ', text)
        
        # Collapse 3+ newlines into 2
        text = re.sub(r'\n{3,}', '\n\n', text)
        
        return text.strip()
