"""Utilities for extracting text from uploaded files (PDF, images, text, etc.)."""

import os
from pathlib import Path


def extract_text_from_file(filepath: str) -> str:
    """Extract text content from a file based on its extension."""
    ext = Path(filepath).suffix.lower()

    if ext == ".txt":
        return Path(filepath).read_text(encoding="utf-8", errors="replace")

    if ext == ".csv":
        return Path(filepath).read_text(encoding="utf-8", errors="replace")

    if ext == ".pdf":
        return _extract_pdf(filepath)

    if ext == ".docx":
        return _extract_docx(filepath)

    if ext in {".xlsx", ".xls"}:
        return _extract_excel(filepath)

    if ext in {".png", ".jpg", ".jpeg", ".gif"}:
        return _extract_image(filepath)

    return Path(filepath).read_text(encoding="utf-8", errors="replace")


def _extract_pdf(filepath: str) -> str:
    try:
        import pdfplumber

        texts = []
        with pdfplumber.open(filepath) as pdf:
            for page in pdf.pages:
                text = page.extract_text()
                if text:
                    texts.append(text)

                # Also try to extract tables
                tables = page.extract_tables()
                for table in tables:
                    for row in table:
                        cells = [str(c) if c else "" for c in row]
                        texts.append(" | ".join(cells))

        result = "\n\n".join(texts)
        if result.strip():
            return result
    except ImportError:
        pass

    # Fallback to PyPDF2
    try:
        from PyPDF2 import PdfReader

        reader = PdfReader(filepath)
        texts = []
        for page in reader.pages:
            text = page.extract_text()
            if text:
                texts.append(text)
        return "\n\n".join(texts)
    except ImportError:
        pass

    raise RuntimeError(
        "No PDF library available. Install pdfplumber or PyPDF2: "
        "pip install pdfplumber PyPDF2"
    )


def _extract_docx(filepath: str) -> str:
    try:
        from docx import Document

        doc = Document(filepath)
        texts = [para.text for para in doc.paragraphs if para.text.strip()]

        # Also extract tables
        for table in doc.tables:
            for row in table.rows:
                cells = [cell.text.strip() for cell in row.cells]
                texts.append(" | ".join(cells))

        return "\n\n".join(texts)
    except ImportError:
        raise RuntimeError("python-docx not installed. Run: pip install python-docx")


def _extract_excel(filepath: str) -> str:
    try:
        import openpyxl

        wb = openpyxl.load_workbook(filepath, data_only=True)
        texts = []
        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            texts.append(f"--- Sheet: {sheet_name} ---")
            for row in ws.iter_rows(values_only=True):
                cells = [str(c) if c is not None else "" for c in row]
                if any(cells):
                    texts.append(" | ".join(cells))
        return "\n".join(texts)
    except ImportError:
        raise RuntimeError("openpyxl not installed. Run: pip install openpyxl")


def _extract_image(filepath: str) -> str:
    # Try OCR with pytesseract
    try:
        from PIL import Image
        import pytesseract

        img = Image.open(filepath)
        text = pytesseract.image_to_string(img)
        if text.strip():
            return text
        return "[Image uploaded but no text could be extracted via OCR]"
    except ImportError:
        return (
            "[Image uploaded — OCR not available. "
            "Install Pillow and pytesseract for image text extraction: "
            "pip install Pillow pytesseract]"
        )
