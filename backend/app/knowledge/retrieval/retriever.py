from typing import List, Dict, Any

from app.knowledge.embeddings.embedding_service import embedding_service
from app.knowledge.vector_store.chroma_store import vector_store
from app.knowledge.ownership import require_identifier, require_top_k


class KnowledgeRetriever:
    """Retrieve tenant-owned enterprise knowledge only."""

    def search(
        self, query: str, top_k: int = 5, *, tenant_id: str
    ) -> List[Dict[str, Any]]:
        tenant_id = require_identifier(tenant_id, "tenant_id")
        top_k = require_top_k(top_k)
        if not query:
            return []
        query_embedding = embedding_service.embed_text(query)
        results = vector_store.search(
            embedding=query_embedding, top_k=top_k, tenant_id=tenant_id
        )
        documents = (results.get("documents") or [[]])[0] or []
        metadatas = (results.get("metadatas") or [[]])[0] or []
        distances = (results.get("distances") or [[]])[0] or []
        output = []
        for index, document in enumerate(documents):
            metadata = metadatas[index] if index < len(metadatas) else None
            # Never disclose results if a store returns an unowned or foreign row.
            if not isinstance(metadata, dict) or metadata.get("tenant_id") != tenant_id:
                raise RuntimeError("Knowledge result ownership could not be verified")
            output.append(
                {
                    "content": document,
                    "metadata": metadata,
                    "distance": distances[index] if index < len(distances) else None,
                }
            )
        return output


knowledge_retriever = KnowledgeRetriever()
