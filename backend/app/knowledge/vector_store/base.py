from abc import ABC, abstractmethod
from typing import Dict, List


class VectorStore(ABC):
    @abstractmethod
    def add(
        self,
        documents: List[str],
        embeddings: List[List[float]],
        metadatas: List[Dict],
        ids: List[str],
        *,
        tenant_id: str
    ):
        pass

    @abstractmethod
    def search(self, embedding: List[float], top_k: int = 5, *, tenant_id: str):
        pass
