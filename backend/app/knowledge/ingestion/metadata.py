from typing import Dict, Any


def build_chunk_metadata(
    document: Dict[str, Any],
    chunk_index: int,
) -> Dict[str, Any]:

    return {
        "document_id": document["document_id"],
        "file_name": document["file_name"],
        "file_type": document["file_type"],
        "chunk_index": chunk_index,
    }
