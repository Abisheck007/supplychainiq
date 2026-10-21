from typing import List

from sentence_transformers import SentenceTransformer


class EmbeddingService:
    """
    Generates embeddings for SupplyChainIQ knowledge.
    """

    def __init__(
        self,
        model_name: str = "all-MiniLM-L6-v2",
    ):
        self.model_name = model_name
        self.model = SentenceTransformer(model_name)

    def embed_text(self, text: str) -> List[float]:

        if not text:
            raise ValueError("Text cannot be empty.")

        embedding = self.model.encode(
            text,
            normalize_embeddings=True,
        )

        return embedding.tolist()

    def embed_documents(
        self,
        documents: List[str],
    ) -> List[List[float]]:

        if not documents:
            return []

        embeddings = self.model.encode(
            documents,
            normalize_embeddings=True,
        )

        return embeddings.tolist()


embedding_service = EmbeddingService()
