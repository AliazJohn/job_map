import os
from typing import Optional

# PDF parsing using pdfminer.six
from pdfminer.high_level import extract_text as pdf_extract_text
# DOCX parsing using python-docx
from docx import Document


def parse_file(file_path: str) -> Optional[str]:
    """Extract plain text from a PDF or DOCX file.
    Returns None if the file type is unsupported.
    """
    ext = os.path.splitext(file_path)[1].lower()
    if ext == ".pdf":
        try:
            return pdf_extract_text(file_path)
        except Exception as e:
            raise RuntimeError(f"Failed to extract PDF {file_path}: {e}")
    elif ext == ".docx":
        try:
            doc = Document(file_path)
            return "\n".join([para.text for para in doc.paragraphs])
        except Exception as e:
            raise RuntimeError(f"Failed to extract DOCX {file_path}: {e}")
    else:
        raise ValueError(f"Unsupported file extension: {ext}. Only .pdf and .docx are allowed.")
