from base64 import b32encode
import hashlib
import json
from typing import Dict, List

import chromadb

from app.knowledge.ownership import require_identifier, require_top_k
from app.knowledge.vector_store.base import VectorStore


class ChromaVectorStore(VectorStore):
    """Separate collection per authenticated tenant; never read legacy shared vectors."""

    def __init__(self, collection_name: str = "supplychainiq_knowledge"):
        self.client = chromadb.PersistentClient(path="./data/chroma")
        self.collection_name = collection_name

    def _tenant_collection(self, tenant_id: str):
        tenant_id = require_identifier(tenant_id, "tenant_id")
        # Stable collision-resistant name within Chroma's legacy 63-char limit.
        namespace = json.dumps(
            [self.collection_name, tenant_id], ensure_ascii=True, separators=(",", ":")
        ).encode("utf-8")
        encoded = (
            b32encode(hashlib.sha256(namespace).digest())
            .decode("ascii")
            .rstrip("=")
            .lower()
        )
        return self.client.get_or_create_collection(name="scq_t_" + encoded)

    def add(
        self,
        documents: List[str],
        embeddings: List[List[float]],
        metadatas: List[Dict],
        ids: List[str],
        *,
        tenant_id: str
    ):
        tenant_id = require_identifier(tenant_id, "tenant_id")
        if not (len(documents) == len(embeddings) == len(metadatas) == len(ids)):
            raise ValueError(
                "Documents, embeddings, metadata and IDs must have equal lengths"
            )
        if not documents:
            return
        owned = []
        for metadata in metadatas:
            if not isinstance(metadata, dict):
                raise ValueError("Document metadata must be an object")
            if "tenant_id" in metadata and metadata["tenant_id"] != tenant_id:
                raise ValueError("Document tenant mismatch")
            owned.append({**metadata, "tenant_id": tenant_id})
        self._tenant_collection(tenant_id).add(
            documents=documents, embeddings=embeddings, metadatas=owned, ids=ids
        )

    def search(self, embedding: List[float], top_k: int = 5, *, tenant_id: str):
        tenant_id = require_identifier(tenant_id, "tenant_id")
        top_k = require_top_k(top_k)
        # Defense in depth: even in an isolated collection, exclude unowned rows.
        return self._tenant_collection(tenant_id).query(
            query_embeddings=[embedding],
            n_results=top_k,
            where={"tenant_id": tenant_id},
        )


vector_store = ChromaVectorStore()
