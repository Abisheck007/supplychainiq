from pathlib import Path
from typing import Dict


class DocumentLoader:
    """
    Loads enterprise knowledge documents.
    """

    SUPPORTED_EXTENSIONS = {
        ".txt",
        ".md",
        ".csv",
        ".json",
    }

    def load(self, file_path: str) -> Dict:
        path = Path(file_path)

        if not path.exists():
            raise FileNotFoundError(f"Document not found: {file_path}")

        extension = path.suffix.lower()

        if extension not in self.SUPPORTED_EXTENSIONS:
            raise ValueError(f"Unsupported document type: {extension}")

        if extension in {".txt", ".md", ".csv"}:
            content = path.read_text(encoding="utf-8")

        elif extension == ".json":
            content = path.read_text(encoding="utf-8")

        else:
            raise ValueError(f"Unsupported document type: {extension}")

        return {
            "document_id": path.stem,
            "file_name": path.name,
            "file_type": extension,
            "content": content,
        }


document_loader = DocumentLoader()
