"""End-to-end photo-to-PDF pipeline."""

from __future__ import annotations

import tempfile
from collections.abc import Callable
from pathlib import Path
import cv2
from PIL import Image

from .contactsheet import build_contact_sheet
from .detect import DetectionError, detect_document, draw_detection, load_upright
from .enhance import RED_MODE_THRESHOLD, cleanup, red_fraction
from .models import PageResult
from .pdf import write_pdf
from .rectify import crop_fractions, page_pixels, rotate_image, warp_document
from .settings import (
    PageSettings,
    discover_images,
    settings_for,
)


class PipelineError(RuntimeError):
    """Raised when a page cannot be processed."""


def process_directory(
    input_dir: Path,
    output_pdf: Path,
    *,
    sources: list[Path] | None = None,
    defaults: PageSettings,
    overrides: dict[str, dict],
    dpi: int = 300,
    quality: int = 92,
    keep_pages: Path | None = None,
    contact_sheet: Path | None = None,
    debug_dir: Path | None = None,
) -> list[PageResult]:
    if not input_dir.is_dir():
        raise PipelineError(f"输入目录不存在: {input_dir}")
    if not 72 <= dpi <= 600:
        raise PipelineError("dpi 必须在 72~600 之间")
    if not 50 <= quality <= 100:
        raise PipelineError("quality 必须在 50~100 之间")

    if sources is None:
        sources = discover_images(input_dir)
    if not sources:
        raise PipelineError(f"目录里没有支持的图片: {input_dir}")

    input_ids = set()
    for source in sources:
        info = source.stat()
        input_ids.add((info.st_dev, info.st_ino))

    def protect_input(path: Path) -> None:
        try:
            info = path.stat()
        except FileNotFoundError:
            return
        if (info.st_dev, info.st_ino) in input_ids:
            raise PipelineError(f"输出路径与输入图片重合，请更换输出位置: {path}")

    protect_input(output_pdf)
    if contact_sheet is not None:
        protect_input(contact_sheet)
    if keep_pages is not None:
        work_dir = keep_pages
        work_dir.mkdir(parents=True, exist_ok=True)
        cleanup_ctx = None
    else:
        cleanup_ctx = tempfile.TemporaryDirectory(prefix="docscan-pages-")
        work_dir = Path(cleanup_ctx.name)

    if debug_dir is not None:
        debug_dir.mkdir(parents=True, exist_ok=True)

    results: list[PageResult] = []
    try:
        total = len(sources)
        for index, source in enumerate(sources, start=1):
            page_settings = settings_for(source, defaults, overrides)
            print(f"[{index:02d}/{total}] {source.name} ...", flush=True)
            try:
                results.append(
                    _process_one(
                        source=source,
                        index=index,
                        settings=page_settings,
                        work_dir=work_dir,
                        dpi=dpi,
                        quality=quality,
                        debug_dir=debug_dir,
                        protect_input=protect_input,
                    )
                )
            except (DetectionError, ValueError, cv2.error) as exc:
                raise PipelineError(f"处理 {source.name} 失败: {exc}") from exc

        if contact_sheet is not None:
            build_contact_sheet(results, contact_sheet)
        write_pdf(
            [result.page_path for result in results],
            output_pdf,
            title=output_pdf.stem,
        )
        return results
    finally:
        if cleanup_ctx is not None:
            cleanup_ctx.cleanup()


def _process_one(
    *,
    source: Path,
    index: int,
    settings: PageSettings,
    work_dir: Path,
    dpi: int,
    quality: int,
    debug_dir: Path | None,
    protect_input: Callable[[Path], None],
) -> PageResult:
    image = load_upright(source)
    image = rotate_image(image, settings.rotate)
    detection = detect_document(image)

    if debug_dir is not None:
        debug_path = debug_dir / f"{index:02d}_{source.stem}_detect.jpg"
        protect_input(debug_path)
        overlay = draw_detection(image, detection)
        cv2.imwrite(
            str(debug_path),
            overlay,
            [cv2.IMWRITE_JPEG_QUALITY, 85],
        )

    landscape = image.shape[1] > image.shape[0]
    target_size = page_pixels(dpi, landscape=landscape)
    corrected = warp_document(image, detection.quad, target_size)

    red = red_fraction(corrected)
    if settings.mode == "auto":
        mode = "color" if red >= RED_MODE_THRESHOLD else "bw"
    else:
        mode = settings.mode

    cleaned = cleanup(
        corrected,
        mode=mode,
        border=settings.border,
        erase=settings.erase,
    )
    if any(settings.crop):
        cleaned = crop_fractions(cleaned, settings.crop)
        cleaned = cv2.resize(cleaned, target_size, interpolation=cv2.INTER_CUBIC)

    page_path = work_dir / f"{index:03d}_{source.stem}_{mode}.jpg"
    protect_input(page_path)
    Image.fromarray(cv2.cvtColor(cleaned, cv2.COLOR_BGR2RGB)).save(
        page_path,
        "JPEG",
        quality=quality,
        subsampling=0,
        dpi=(dpi, dpi),
    )

    print(
        f"      mode={mode} rotate={settings.rotate} "
        f"landscape={str(landscape).lower()} red={red * 100:.3f}%",
        flush=True,
    )
    return PageResult(
        source=source,
        page_path=page_path,
        page_number=index,
        mode=mode,
        landscape=landscape,
        confidence=detection.confidence,
        red_fraction=red,
        rotation=settings.rotate,
    )
