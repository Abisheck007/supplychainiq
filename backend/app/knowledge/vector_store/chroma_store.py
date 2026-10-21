from typing import Dict, List

import chromadb

from app.knowledge.vector_store.base import VectorStore


class ChromaVectorStore(VectorStore):
    """
    ChromaDB implementation of the vector store.
    """

    def __init__(
        self,
        collection_name: str = "supplychainiq_knowledge",
    ):

        self.client = chromadb.PersistentClient(path="./data/chroma")

        self.collection = self.client.get_or_create_collection(name=collection_name)

    def add(
        self,
        documents: List[str],
        embeddings: List[List[float]],
        metadatas: List[Dict],
        ids: List[str],
    ):

        self.collection.add(
            documents=documents,
            embeddings=embeddings,
            metadatas=metadatas,
            ids=ids,
        )

    def search(
        self,
        embedding: List[float],
        top_k: int = 5,
    ):

        return self.collection.query(
            query_embeddings=[embedding],
            n_results=top_k,
        )


vector_store = ChromaVectorStore()
