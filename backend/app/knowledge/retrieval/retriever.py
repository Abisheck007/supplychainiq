from typing import List, Dict, Any

from app.knowledge.embeddings.embedding_service import (
    embedding_service,
)

from app.knowledge.vector_store.chroma_store import (
    vector_store,
)


class KnowledgeRetriever:
    """
    Retrieves relevant enterprise knowledge.
    """

    def search(
        self,
        query: str,
        top_k: int = 5,
    ) -> List[Dict[str, Any]]:

        if not query:
            return []

        query_embedding = embedding_service.embed_text(query)

        results = vector_store.search(
            embedding=query_embedding,
            top_k=top_k,
        )

        documents = results.get("documents", [[]])[0]

        metadatas = results.get("metadatas", [[]])[0]

        distances = results.get("distances", [[]])[0]

        output = []

        for index, document in enumerate(documents):

            output.append(
                {
                    "content": document,
                    "metadata": (metadatas[index] if index < len(metadatas) else {}),
                    "distance": (distances[index] if index < len(distances) else None),
                }
            )

        return output


knowledge_retriever = KnowledgeRetriever()
