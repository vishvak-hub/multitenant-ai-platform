import io
from pathlib import Path

import pandas as pd
import pymupdf
import pytesseract
from bs4 import BeautifulSoup
from docx import Document
from PIL import Image


def parse(path):
    """Return a list of (text, metadata) pairs."""
    path = Path(path)
    kind = path.suffix.lower()
    if kind == ".pdf":
        pages = []
        with pymupdf.open(path) as pdf:
            for number, page in enumerate(pdf, 1):
                content, ocr = page.get_text().strip(), False
                if not content:
                    png = page.get_pixmap(dpi=200).tobytes("png")
                    content, ocr = pytesseract.image_to_string(Image.open(io.BytesIO(png))), True
                pages.append((content, {"page": number, "ocr": ocr}))
        return pages
    if kind == ".docx":
        doc = Document(path)
        lines = [
            f"# {p.text}" if p.style.name.startswith("Heading") else p.text for p in doc.paragraphs
        ]
        for table in doc.tables:
            lines += [" | ".join(cell.text for cell in row.cells) for row in table.rows]
        return [("\n".join(lines), {"type": "word"})]
    if kind == ".xlsx":
        sheets = pd.read_excel(path, sheet_name=None)
        return [(df.to_csv(index=False), {"sheet": name}) for name, df in sheets.items()]
    if kind == ".csv":
        return [(pd.read_csv(path).to_csv(index=False), {"type": "csv"})]
    if kind == ".html":
        soup = BeautifulSoup(path.read_text(encoding="utf-8", errors="ignore"), "html.parser")
        for tag in soup(["script", "style"]):
            tag.decompose()
        return [(soup.get_text("\n", strip=True), {"type": "html"})]
    raise ValueError(f"Unsupported file type: {kind}")
