"""Image cleanup: illumination flattening, contrast, paper whitening."""

from __future__ import annotations

from typing import Iterable

import cv2
import numpy as np

from .settings import EraseRect

RED_MODE_THRESHOLD = 0.00035


def red_fraction(image: np.ndarray) -> float:
    """Fraction of pixels that look like a red stamp/seal."""
    hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
    hue, saturation, value = cv2.split(hsv)
    red = ((hue < 10) | (hue > 170)) & (saturation > 90) & (value > 60)
    return float(red.mean())


def _flatten(image: np.ndarray, sigma_divisor: float = 28.0) -> np.ndarray:
    height, width = image.shape[:2]
    sigma = max(width, height) / sigma_divisor
    background = cv2.GaussianBlur(image, (0, 0), sigma, sigma)
    flat = cv2.divide(
        image.astype(np.float32),
        background.astype(np.float32) + 1e-6,
        scale=255.0,
    )
    return np.clip(flat, 0, 255)


def _white_balance(image: np.ndarray) -> np.ndarray:
    percentile = np.percentile(image, 99.2, axis=(0, 1))
    percentile = np.maximum(percentile, 1)
    return np.clip(image * (247.0 / percentile), 0, 255)


def _unsharp(image: np.ndarray, amount: float = 0.28) -> np.ndarray:
    blurred = cv2.GaussianBlur(image, (0, 0), 1.05)
    return cv2.addWeighted(image, 1 + amount, blurred, -amount, 0)


def enhance_color(image: np.ndarray) -> np.ndarray:
    """Colour-preserving scan look; suitable for sealed/signed pages."""
    denoised = cv2.fastNlMeansDenoisingColored(image, None, 4, 4, 7, 21)
    flat = _white_balance(_flatten(denoised, 30))
    flat = np.clip(flat, 0, 255).astype(np.uint8)
    flat = cv2.medianBlur(flat, 3)
    lab = cv2.cvtColor(flat, cv2.COLOR_BGR2LAB)
    lightness, a, b = cv2.split(lab)
    lightness = cv2.createCLAHE(clipLimit=1.25, tileGridSize=(8, 8)).apply(lightness)
    flat = cv2.cvtColor(cv2.merge([lightness, a, b]), cv2.COLOR_LAB2BGR)
    flat = _unsharp(flat, 0.25)
    hsv = cv2.cvtColor(flat, cv2.COLOR_BGR2HSV)
    saturation, value = hsv[:, :, 1], hsv[:, :, 2]
    flat[(saturation < 38) & (value > 230)] = 255
    return flat


def enhance_bw(image: np.ndarray) -> np.ndarray:
    """High-contrast grayscale scan look; best for text-only pages."""
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    gray = cv2.bilateralFilter(gray, 9, 30, 9)
    gray = cv2.fastNlMeansDenoising(gray, None, 7, 7, 21)
    height, width = gray.shape
    sigma = max(width, height) / 28
    background = cv2.GaussianBlur(gray, (0, 0), sigma, sigma)
    flat = cv2.divide(gray, background, scale=255)
    flat = cv2.medianBlur(flat, 3)
    flat = cv2.createCLAHE(clipLimit=1.5, tileGridSize=(8, 8)).apply(flat)
    flat = _unsharp(flat, 0.3)
    lut = np.array(
        [max(0, min(255, int((i - 25) * 255 / 205))) for i in range(256)],
        dtype=np.uint8,
    )
    flat = cv2.LUT(flat, lut)
    flat[flat > 232] = 255
    return flat


def clean_borders(
    image: np.ndarray,
    border: tuple[float, float, float, float],
) -> np.ndarray:
    """Whiten light background/shadow in the outer page bands.

    border = (top, right, bottom, left), each as a fraction of page dimensions.
    """
    top, right, bottom, left = border
    if not any(border):
        return image
    height, width = image.shape[:2]
    bands = [
        (0, int(height * top), 0, width),
        (height - int(height * bottom), height, 0, width),
        (0, height, 0, int(width * left)),
        (0, height, width - int(width * right), width),
    ]
    output = image.copy()
    if output.ndim == 2:
        for y0, y1, x0, x1 in bands:
            roi = output[y0:y1, x0:x1]
            roi[roi > 110] = 255
        return output

    hsv = cv2.cvtColor(output, cv2.COLOR_BGR2HSV)
    hue, saturation, value = cv2.split(hsv)
    light = (value > 110) & (saturation < 105)
    yellow = (hue > 10) & (hue < 45) & (saturation >= 30) & (value > 80)
    mask = light | yellow
    for y0, y1, x0, x1 in bands:
        roi = output[y0:y1, x0:x1]
        roi[mask[y0:y1, x0:x1]] = 255
    return output


def remove_edge_components(image: np.ndarray) -> np.ndarray:
    """Remove dark blobs/bars connected to the page edge.

    This is deliberately conservative: only connected components that touch
    the border are removed. Page numbers and normal text do not touch it.
    """
    height, width = image.shape[:2]
    gray = image if image.ndim == 2 else cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    mask = (gray < 150).astype(np.uint8)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
    output = image.copy()
    for index in range(1, count):
        x, y, w, h, area = stats[index]
        touches_border = x <= 0 or y <= 0 or x + w >= width or y + h >= height
        if touches_border and area >= 20:
            output[labels == index] = 255
    return output


def erase_regions(image: np.ndarray, regions: Iterable[EraseRect]) -> np.ndarray:
    output = image.copy()
    height, width = output.shape[:2]
    for region in regions:
        x0, y0, x1, y1 = region.pixels(width, height)
        output[y0:y1, x0:x1] = 255
    return output


def cleanup(
    image: np.ndarray,
    mode: str,
    border: tuple[float, float, float, float],
    erase: Iterable[EraseRect] = (),
) -> np.ndarray:
    """Run the shared post-processing chain for colour or grayscale pages."""
    result = enhance_color(image) if mode == "color" else enhance_bw(image)
    result = clean_borders(result, border)
    result = remove_edge_components(result)
    return erase_regions(result, erase)
