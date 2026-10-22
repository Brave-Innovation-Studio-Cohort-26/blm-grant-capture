"""Extracts selectable text from PDF files using PyMuPDF.

Scanned PDFs have no selectable text and come back empty; OCR is out of scope.
"""

import pymupdf


def extract_pdf_text(data: bytes) -> str:
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        return "\n".join(page.get_text() for page in doc).strip()
