"""Synthetic document photos for tests. No real documents are stored here."""

from __future__ import annotations

from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont


def _page(width: int, height: int, *, red_stamp: bool = False) -> Image.Image:
    image = Image.new("RGB", (width, height), "#fbfaf5")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(size=max(12, width // 50))
    margin = width // 10
    y = margin
    draw.text((margin, y), "DOCUMENT SCAN TEST", font=font, fill="black")
    y += max(40, height // 20)
    for i in range(18):
        line = f"{i + 1:02d}  This is a synthetic document line for edge detection."
        draw.text((margin, y), line, font=font, fill="#202020")
        y += max(26, height // 42)
    if red_stamp:
        radius = width // 9
        cx, cy = int(width * 0.72), int(height * 0.78)
        draw.ellipse(
            (cx - radius, cy - radius, cx + radius, cy + radius),
            outline=(180, 20, 20),
            width=max(4, width // 150),
        )
        draw.text((cx - radius // 2, cy - 10), "SEAL", font=font, fill=(180, 20, 20))
    return image


def make_document_photo(
    output: Path,
    *,
    landscape: bool = False,
    red_stamp: bool = False,
) -> Path:
    page_w, page_h = (1500, 1060) if landscape else (1060, 1500)
    page = _page(page_w, page_h, red_stamp=red_stamp)
    canvas_w, canvas_h = (2000, 1500) if landscape else (1500, 2000)
    canvas = np.full((canvas_h, canvas_w, 3), (60, 185, 220), dtype=np.uint8)  # BGR yellow
    margin_x, margin_y = canvas_w // 12, canvas_h // 14
    dst = np.array(
        [
            [margin_x, margin_y + 20],
            [canvas_w - margin_x - 20, margin_y],
            [canvas_w - margin_x, canvas_h - margin_y],
            [margin_x + 10, canvas_h - margin_y - 20],
        ],
        dtype=np.float32,
    )
    src = np.array(
        [[0, 0], [page_w - 1, 0], [page_w - 1, page_h - 1], [0, page_h - 1]],
        dtype=np.float32,
    )
    matrix = cv2.getPerspectiveTransform(src, dst)
    warped = cv2.warpPerspective(
        cv2.cvtColor(np.array(page), cv2.COLOR_RGB2BGR),
        matrix,
        (canvas_w, canvas_h),
    )
    mask = cv2.warpPerspective(
        np.full((page_h, page_w), 255, dtype=np.uint8),
        matrix,
        (canvas_w, canvas_h),
    )
    canvas[mask > 0] = warped[mask > 0]
    output.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(cv2.cvtColor(canvas, cv2.COLOR_BGR2RGB)).save(
        output, "JPEG", quality=94
    )
    return output
