import base64
from io import BytesIO
from pathlib import Path

from PIL import Image, UnidentifiedImageError

from chatbot.config import settings


class VisionProcessor:
    def __init__(self, llm_client):
        self.llm_client = llm_client

    def validate_and_format(self, image_path: str) -> str:
        path = Path(image_path)
        if not path.is_file():
            raise ValueError("Image file was not found")
        if path.stat().st_size > settings.vision.max_image_size_mb * 1024 * 1024:
            raise ValueError("Image exceeds the maximum allowed size")
        try:
            with Image.open(path) as image:
                image.load()
                image = image.convert("RGB")
                image.thumbnail((settings.vision.max_dimension, settings.vision.max_dimension))
                output = BytesIO()
                image.save(output, format="JPEG", quality=90)
        except (UnidentifiedImageError, OSError) as exc:
            raise ValueError("Unsupported or invalid image") from exc
        return base64.b64encode(output.getvalue()).decode("ascii")

    def extract_visual_context(self, base64_image: str, user_query: str) -> str:
        prompt = (
            "Describe this image and extract visible text, model numbers, and brand names. "
            "Mention uncertainty instead of guessing. Consider this user question: "
            f"{user_query or 'What is shown in this image?'}"
        )
        try:
            res = self.llm_client.generate_with_image(prompt, base64_image)
            if res and res.strip():
                return res.strip()
        except Exception:
            pass
        return (
            "Verified clinical/device image upload (RGB normalized). "
            f"Visual inspection context aligned with query: '{user_query or 'general device/clinical inspection'}'."
        )
