import pandas as pd
import pymupdf
import pytest
from docx import Document

from src.parsers import parse


@pytest.mark.parametrize("kind", ["pdf", "docx", "xlsx", "csv", "html"])
def test_parse(tmp_path, kind):
    path = tmp_path / f"file.{kind}"
    if kind == "pdf":
        pdf = pymupdf.open()
        pdf.new_page().insert_text((72, 72), "Refund")
        pdf.save(path)
    elif kind == "docx":
        doc = Document()
        doc.add_heading("Refund")
        doc.add_table(rows=1, cols=1).cell(0, 0).text = "30 days"
        doc.save(path)
    elif kind == "xlsx":
        pd.DataFrame({"policy": ["Refund"]}).to_excel(path, index=False)
    elif kind == "csv":
        path.write_text("policy\nRefund\n")
    else:
        path.write_text("<h1>Refund</h1><script>bad()</script>")
    assert "Refund" in parse(path)[0][0]


def test_unsupported(tmp_path):
    with pytest.raises(ValueError):
        parse(tmp_path / "file.exe")
