from typing import List

from sentence_transformers import SentenceTransformer

from app.observability.embedding import observe_embedding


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

        with observe_embedding(self.model_name, "query", 1):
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

        with observe_embedding(self.model_name, "documents", len(documents)):
            embeddings = self.model.encode(
                documents,
                normalize_embeddings=True,
            )
            return embeddings.tolist()


embedding_service = EmbeddingService()
