from typing import Dict, Any

from app.knowledge.ownership import require_identifier


def build_chunk_metadata(
    document: Dict[str, Any], chunk_index: int, *, tenant_id: str
) -> Dict[str, Any]:
    tenant_id = require_identifier(tenant_id, "tenant_id")
    if "tenant_id" in document and document["tenant_id"] != tenant_id:
        raise ValueError("Document tenant mismatch")
    return {
        "document_id": document["document_id"],
        "file_name": document["file_name"],
        "file_type": document["file_type"],
        "chunk_index": chunk_index,
        "tenant_id": tenant_id,
    }
