import re


class MultimodalEvaluator:
    def evaluate_ambiguity(self, query: str, image_desc: str | None = None) -> str | None:
        text = (image_desc or "").lower()
        if image_desc is None and re.search(r"\b(what is this|identify|shown|in this image)\b", query.lower()):
            return "Please upload an image so I can identify or inspect it."
        if any(term in text for term in ("blurry", "unclear", "cannot see", "can't see")):
            return "The image is unclear. Please upload a sharper, better-lit image."
        return None

    def detect_conflict(self, query: str, image_desc: str | None) -> str | None:
        if not image_desc:
            return None
        query_brands = set(re.findall(r"\bbrand\s+([a-z0-9_-]+)", query.lower()))
        image_brands = set(re.findall(r"\bbrand\s+([a-z0-9_-]+)", image_desc.lower()))
        if query_brands and image_brands and query_brands.isdisjoint(image_brands):
            return "The image description and your stated brand appear to differ; I will treat the image evidence as uncertain."
        return None
