"""Build a visual contact sheet for human review."""

from __future__ import annotations

from pathlib import Path
from typing import Sequence

from PIL import Image, ImageDraw

from .models import PageResult


def build_contact_sheet(
    results: Sequence[PageResult],
    output: Path,
    *,
    columns: int = 6,
    thumb_size: tuple[int, int] = (260, 340),
) -> Path:
    if not results:
        raise ValueError("没有页面可生成预览")
    cell_w, cell_h = thumb_size[0] + 20, thumb_size[1] + 50
    rows = (len(results) + columns - 1) // columns
    sheet = Image.new("RGB", (columns * cell_w, rows * cell_h), "#dddddd")
    draw = ImageDraw.Draw(sheet)

    for index, result in enumerate(results):
        with Image.open(result.page_path) as page:
            thumb = page.convert("RGB")
            thumb.thumbnail(thumb_size, Image.Resampling.LANCZOS)
        x = (index % columns) * cell_w
        y = (index // columns) * cell_h
        sheet.paste(
            thumb,
            (x + (cell_w - thumb.width) // 2, y + 12),
        )
        label = f"{result.page_number:02d}  {result.mode}"
        draw.text((x + 8, y + thumb_size[1] + 20), label, fill="black")

    output.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(output, quality=90)
    return output
