"""Document edge detection using Apple's Vision framework."""

from __future__ import annotations

import tempfile
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageOps


class DetectionError(RuntimeError):
    """Raised when no usable document quadrilateral is found."""


@dataclass(frozen=True)
class Detection:
    quad: np.ndarray  # 4x2 float32, TL, TR, BR, BL in image pixels
    confidence: float
    width: int
    height: int


def load_upright(path: Path) -> np.ndarray:
    """Read an image, honour EXIF orientation, and return BGR uint8."""
    with Image.open(path) as image:
        image = ImageOps.exif_transpose(image).convert("RGB")
        rgb = np.array(image)
    return cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR)


def detect_document(image: np.ndarray) -> Detection:
    """Find the document rectangle in an upright BGR image.

    The temporary JPEG is only used for Vision; image processing stays in memory.
    """
    try:
        import Quartz
        from Vision import VNImageRequestHandler, VNDetectDocumentSegmentationRequest
    except ImportError as exc:  # pragma: no cover - only exercised off macOS
        raise RuntimeError("docscan 需要 macOS 和 pyobjc-framework-Vision") from exc

    height, width = image.shape[:2]
    with tempfile.TemporaryDirectory(prefix="docscan-vision-") as tmp:
        probe = Path(tmp) / "probe.jpg"
        Image.fromarray(cv2.cvtColor(image, cv2.COLOR_BGR2RGB)).save(
            probe, "JPEG", quality=95, subsampling=0
        )
        encoded = str(probe).encode()
        url = Quartz.CFURLCreateFromFileSystemRepresentation(
            None, encoded, len(encoded), False
        )
        source = Quartz.CGImageSourceCreateWithURL(url, None)
        if source is None:
            raise DetectionError(f"无法读取图片: {probe}")
        cg_image = Quartz.CGImageSourceCreateImageAtIndex(source, 0, None)
        if cg_image is None:
            raise DetectionError("无法解码图片")

        request = VNDetectDocumentSegmentationRequest.alloc().init()
        handler = VNImageRequestHandler.alloc().initWithCGImage_options_(cg_image, None)
        ok, error = handler.performRequests_error_([request], None)
        if not ok:
            raise DetectionError(f"Vision 检测失败: {error}")

    results = request.results()
    if not results:
        raise DetectionError("没有检测到纸张边缘，请尝试 --rotate 或手动调角")

    observation = results[0]
    points = []
    for name in ("topLeft", "topRight", "bottomRight", "bottomLeft"):
        point = getattr(observation, name)()
        points.append([point.x * width, (1.0 - point.y) * height])
    quad = np.asarray(points, dtype=np.float32)

    if cv2.contourArea(quad) < 0.02 * width * height:
        raise DetectionError("检测到的纸张区域过小，可能是误检")

    return Detection(
        quad=quad,
        confidence=float(observation.confidence()),
        width=width,
        height=height,
    )


def draw_detection(image: np.ndarray, detection: Detection) -> np.ndarray:
    """Return a copy with the detected quadrilateral drawn on it."""
    canvas = image.copy()
    pts = detection.quad.astype(np.int32).reshape(-1, 1, 2)
    cv2.polylines(canvas, [pts], True, (0, 0, 255), max(4, min(image.shape[:2]) // 250))
    return canvas
