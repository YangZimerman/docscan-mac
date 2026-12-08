from pathlib import Path

import pytest
from PIL import Image
from pypdf import PdfReader

from docscan.pdf import write_pdf


def _page(path: Path, size: tuple[int, int]) -> Path:
    Image.new("RGB", size, "white").save(path, "JPEG", quality=90, dpi=(300, 300))
    return path


def test_pdf_keeps_page_count_and_orientation(tmp_path):
    portrait = _page(tmp_path / "portrait.jpg", (1240, 1754))
    landscape = _page(tmp_path / "landscape.jpg", (1754, 1240))
    output = write_pdf([portrait, landscape], tmp_path / "out.pdf", title="test")

    reader = PdfReader(str(output))
    assert len(reader.pages) == 2
    assert float(reader.pages[0].mediabox.width) == pytest.approx(595.3, abs=0.2)
    assert float(reader.pages[0].mediabox.height) == pytest.approx(841.9, abs=0.2)
    assert float(reader.pages[1].mediabox.width) == pytest.approx(841.9, abs=0.2)
    assert float(reader.pages[1].mediabox.height) == pytest.approx(595.3, abs=0.2)
    assert reader.metadata.title == "test"
