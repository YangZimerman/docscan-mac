"""Geometry: rotation, perspective correction, crop."""

from __future__ import annotations

import cv2
import numpy as np

# A4 is 210 x 297 mm, i.e. 8.2677 x 11.6929 inches.
A4_MM = (210.0, 297.0)


def page_pixels(dpi: int, landscape: bool = False) -> tuple[int, int]:
    """Return (width, height) for an A4 page at the requested DPI."""
    width = round(A4_MM[0] / 25.4 * dpi)
    height = round(A4_MM[1] / 25.4 * dpi)
    return (height, width) if landscape else (width, height)


def rotate_image(image: np.ndarray, degrees: int) -> np.ndarray:
    """Rotate clockwise by 0/90/180/270 degrees."""
    if degrees == 0:
        return image
    if degrees == 90:
        return cv2.rotate(image, cv2.ROTATE_90_CLOCKWISE)
    if degrees == 180:
        return cv2.rotate(image, cv2.ROTATE_180)
    if degrees == 270:
        return cv2.rotate(image, cv2.ROTATE_90_COUNTERCLOCKWISE)
    raise ValueError("degrees must be 0/90/180/270")


def warp_document(
    image: np.ndarray,
    quad: np.ndarray,
    output_size: tuple[int, int],
) -> np.ndarray:
    """Map a four-point document quad to a rectangle."""
    width, height = output_size
    destination = np.array(
        [[0, 0], [width - 1, 0], [width - 1, height - 1], [0, height - 1]],
        dtype=np.float32,
    )
    matrix = cv2.getPerspectiveTransform(quad.astype(np.float32), destination)
    return cv2.warpPerspective(
        image,
        matrix,
        (width, height),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_REPLICATE,
    )


def crop_fractions(
    image: np.ndarray,
    crop: tuple[float, float, float, float],
) -> np.ndarray:
    """Crop top/right/bottom/left fractions from the page."""
    top, right, bottom, left = crop
    if not any(crop):
        return image
    height, width = image.shape[:2]
    y0, y1 = round(top * height), round(height - bottom * height)
    x0, x1 = round(left * width), round(width - right * width)
    if x1 <= x0 or y1 <= y0:
        raise ValueError("crop 过大，页面没有剩余区域")
    return image[y0:y1, x0:x1]
