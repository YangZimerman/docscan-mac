"""PDF assembly."""

from __future__ import annotations

from pathlib import Path
from typing import Sequence

import img2pdf


def write_pdf(
    pages: Sequence[Path],
    output: Path,
    *,
    title: str | None = None,
) -> Path:
    """Embed the JPEG pages losslessly into an A4 PDF.

    `auto_orient=True` gives landscape A4 pages to landscape images while
    keeping portrait images as portrait A4 pages.
    """
    if not pages:
        raise ValueError("没有可写入 PDF 的页面")
    output.parent.mkdir(parents=True, exist_ok=True)
    layout = img2pdf.get_layout_fun(
        pagesize=img2pdf.parse_pagesize_rectarg("A4"),
        fit=img2pdf.FitMode.into,
        auto_orient=True,
    )
    data = img2pdf.convert(
        *[str(page) for page in pages],
        layout_fun=layout,
        title=title or "Scanned document",
        creator="docscan-mac",
    )
    output.write_bytes(data)
    return output
