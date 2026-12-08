from pathlib import Path

import pytest
from pypdf import PdfReader

from docscan.pipeline import process_directory
from docscan.settings import PageSettings
from synthetic import make_document_photo


def test_pipeline_processes_photo_and_writes_pdf(tmp_path):
    source_dir = tmp_path / "input"
    source_dir.mkdir()
    make_document_photo(source_dir / "page-01.jpg", red_stamp=True)

    output = tmp_path / "scan.pdf"
    preview = tmp_path / "scan_preview.jpg"
    results = process_directory(
        source_dir,
        output,
        defaults=PageSettings(border=(0.05, 0.13, 0.05, 0.04)),
        overrides={},
        contact_sheet=preview,
    )

    assert len(results) == 1
    assert results[0].mode == "color"
    assert results[0].landscape is False
    assert results[0].confidence > 0.5
    assert output.exists() and output.stat().st_size > 10_000
    assert preview.exists()

    reader = PdfReader(str(output))
    assert len(reader.pages) == 1
    assert float(reader.pages[0].mediabox.width) == pytest.approx(595.3, abs=0.2)
    assert float(reader.pages[0].mediabox.height) == pytest.approx(841.9, abs=0.2)
