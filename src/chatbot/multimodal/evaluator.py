import re
from chatbot.multilingual.context import localized_clarification


class MultimodalEvaluator:
    def evaluate_ambiguity(self, query: str, image_desc: str | None = None, lang: str = "en") -> str | None:
        text = (image_desc or "").lower()
        if image_desc is None and re.search(r"\b(what is this|identify|shown|in this image)\b", query.lower()):
            return localized_clarification("missing_image", lang)
        if any(term in text for term in ("blurry", "unclear", "cannot see", "can't see")):
            return localized_clarification("unclear_image", lang)
        return None

    def detect_conflict(self, query: str, image_desc: str | None) -> str | None:
        if not image_desc:
            return None
        query_brands = set(re.findall(r"\bbrand\s+([a-z0-9_-]+)", query.lower()))
        image_brands = set(re.findall(r"\bbrand\s+([a-z0-9_-]+)", image_desc.lower()))
        if query_brands and image_brands and query_brands.isdisjoint(image_brands):
            return "The image description and your stated brand appear to differ; I will treat the image evidence as uncertain."
        return None
