import os
from typing import List, Union
import numpy as np
from chatbot.config import settings

class EmbeddingEncoder:
    _instance = None
    _model = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(EmbeddingEncoder, cls).__new__(cls)
        return cls._instance

    def _get_model(self):
        if self._model is None:
            from sentence_transformers import SentenceTransformer
            model_name = settings.embeddings.model_name
            try:
                self._model = SentenceTransformer(
                    model_name,
                    local_files_only=os.getenv("HF_HUB_OFFLINE", "0") == "1",
                )
            except Exception:
                self._model = SentenceTransformer(model_name, local_files_only=True)
        return self._model

    def encode(self, texts: Union[str, List[str]]) -> np.ndarray:
        """
        Encodes a single string or a list of strings into embeddings.
        Output vectors are L2-normalized if settings.embeddings.normalize is True.
        """
        model = self._get_model()
        
        # If single string, wrap in list and extract single embedding at the end
        is_single = isinstance(texts, str)
        if is_single:
            texts = [texts]

        embeddings = model.encode(
            texts, 
            normalize_embeddings=settings.embeddings.normalize,
            convert_to_numpy=True
        )
        
        # Ensure correct type (float32 is standard for FAISS)
        embeddings = embeddings.astype(np.float32)
        
        if is_single:
            return embeddings[0]
        return embeddings

encoder = EmbeddingEncoder()
