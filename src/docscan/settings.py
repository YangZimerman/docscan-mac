"""Configuration and per-page overrides."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any, Iterable, Sequence

DEFAULT_BORDER = (0.04, 0.08, 0.04, 0.03)  # top, right, bottom, left
DEFAULT_CROP = (0.0, 0.0, 0.0, 0.0)
VALID_MODES = {"auto", "color", "bw"}
VALID_ROTATIONS = {0, 90, 180, 270}


class SettingsError(ValueError):
    """Raised for invalid CLI/config settings."""


def natural_key(path: Path) -> list[object]:
    """Sort IMG_2 before IMG_10, independent of directory traversal order."""
    return [
        int(part) if part.isdigit() else part.casefold()
        for part in re.split(r"(\d+)", path.name)
    ]


def discover_images(
    input_dir: Path,
    *,
    recursive: bool = False,
    reverse: bool = False,
) -> list[Path]:
    suffixes = {".jpg", ".jpeg", ".png", ".tif", ".tiff"}
    iterator: Iterable[Path] = input_dir.rglob("*") if recursive else input_dir.glob("*")
    files = [p for p in iterator if p.is_file() and p.suffix.lower() in suffixes]
    files.sort(key=natural_key, reverse=reverse)
    return files


def _fractions(value: Any, name: str) -> tuple[float, float, float, float]:
    if not isinstance(value, (list, tuple)) or len(value) != 4:
        raise SettingsError(f"{name} 必须是 4 个 0~1 之间的小数")
    try:
        result = tuple(float(v) for v in value)
    except (TypeError, ValueError) as exc:
        raise SettingsError(f"{name} 必须是 4 个数字") from exc
    if any(v < 0 or v > 1 for v in result):
        raise SettingsError(f"{name} 的每个值必须在 0~1 之间")
    return result  # type: ignore[return-value]


def parse_csv4(value: str, name: str) -> tuple[float, float, float, float]:
    parts = [part.strip() for part in value.split(",")]
    if len(parts) != 4:
        raise SettingsError(f"{name} 需要 4 个用逗号分隔的数字")
    try:
        parsed = tuple(float(part) for part in parts)
    except ValueError as exc:
        raise SettingsError(f"{name} 需要 4 个数字") from exc
    if any(v < 0 or v > 1 for v in parsed):
        raise SettingsError(f"{name} 的每个值必须在 0~1 之间")
    return parsed  # type: ignore[return-value]


@dataclass(frozen=True)
class EraseRect:
    """A white-out rectangle in page-relative coordinates."""

    x: float
    y: float
    w: float
    h: float

    def __post_init__(self) -> None:
        if not (0 <= self.x <= 1 and 0 <= self.y <= 1):
            raise SettingsError("erase 的 x/y 必须在 0~1 之间")
        if self.w <= 0 or self.h <= 0:
            raise SettingsError("erase 的 w/h 必须大于 0")
        if self.x + self.w > 1.000001 or self.y + self.h > 1.000001:
            raise SettingsError("erase 超出页面范围")

    @classmethod
    def from_value(cls, value: Any) -> "EraseRect":
        if isinstance(value, dict):
            try:
                return cls(
                    float(value["x"]),
                    float(value["y"]),
                    float(value["w"]),
                    float(value["h"]),
                )
            except (KeyError, TypeError, ValueError) as exc:
                raise SettingsError("erase 对象需要 x/y/w/h") from exc
        if isinstance(value, (list, tuple)) and len(value) == 4:
            try:
                return cls(*(float(v) for v in value))
            except (TypeError, ValueError) as exc:
                raise SettingsError("erase 需要 4 个数字") from exc
        raise SettingsError("erase 需要 [x,y,w,h] 或 {x,y,w,h}")

    def pixels(self, width: int, height: int) -> tuple[int, int, int, int]:
        x0 = max(0, min(width, round(self.x * width)))
        y0 = max(0, min(height, round(self.y * height)))
        x1 = max(0, min(width, round((self.x + self.w) * width)))
        y1 = max(0, min(height, round((self.y + self.h) * height)))
        return x0, y0, x1, y1


@dataclass(frozen=True)
class PageSettings:
    mode: str = "auto"
    rotate: int = 0
    border: tuple[float, float, float, float] = DEFAULT_BORDER
    crop: tuple[float, float, float, float] = DEFAULT_CROP
    erase: tuple[EraseRect, ...] = field(default_factory=tuple)

    def __post_init__(self) -> None:
        if self.mode not in VALID_MODES:
            raise SettingsError(f"mode 必须是 {sorted(VALID_MODES)} 之一")
        if self.rotate not in VALID_ROTATIONS:
            raise SettingsError("rotate 必须是 0/90/180/270")

    def merged(self, raw: dict[str, Any] | None) -> "PageSettings":
        if not raw:
            return self
        unknown = set(raw) - {"mode", "rotate", "border", "crop", "erase"}
        if unknown:
            raise SettingsError(f"未知页面配置项: {', '.join(sorted(unknown))}")
        changes: dict[str, Any] = {}
        if "mode" in raw:
            changes["mode"] = str(raw["mode"])
        if "rotate" in raw:
            changes["rotate"] = int(raw["rotate"])
        if "border" in raw:
            changes["border"] = _fractions(raw["border"], "border")
        if "crop" in raw:
            changes["crop"] = _fractions(raw["crop"], "crop")
        if "erase" in raw:
            if not isinstance(raw["erase"], (list, tuple)):
                raise SettingsError("erase 必须是数组")
            changes["erase"] = tuple(EraseRect.from_value(v) for v in raw["erase"])
        return replace(self, **changes)


def load_config(
    path: Path | None,
) -> tuple[PageSettings, dict[str, dict[str, Any]]]:
    """Load a JSON config.

    Shape:
      {
        "defaults": {"mode": "auto", "border": [0.05, 0.13, 0.05, 0.04]},
        "pages": {
          "page-02.jpg": {"rotate": 90, "border": [0.05, 0.08, 0.05, 0.04]},
          "page-01.jpg": {"mode": "color", "erase": [[0, 0, 0.2, 0.08]]}
        }
      }
    """
    if path is None:
        return PageSettings(), {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise SettingsError(f"无法读取配置文件 {path}: {exc}") from exc
    except json.JSONDecodeError as exc:
        raise SettingsError(f"配置文件不是合法 JSON: {exc}") from exc
    if not isinstance(raw, dict):
        raise SettingsError("配置文件顶层必须是对象")
    unknown = set(raw) - {"defaults", "pages"}
    if unknown:
        raise SettingsError(f"未知配置项: {', '.join(sorted(unknown))}")
    defaults_raw = raw.get("defaults") or {}
    if not isinstance(defaults_raw, dict):
        raise SettingsError("defaults 必须是对象")
    defaults = PageSettings().merged(defaults_raw)
    pages_raw = raw.get("pages") or {}
    if not isinstance(pages_raw, dict):
        raise SettingsError("pages 必须是对象")
    pages: dict[str, dict[str, Any]] = {}
    for key, value in pages_raw.items():
        if not isinstance(value, dict):
            raise SettingsError(f"pages.{key} 必须是对象")
        # Validate eagerly so a typo fails before any images are processed.
        defaults.merged(value)
        pages[str(key)] = value
    return defaults, pages


def settings_for(
    path: Path,
    defaults: PageSettings,
    pages: dict[str, dict[str, Any]],
) -> PageSettings:
    for key in (path.name, path.stem):
        if key in pages:
            return defaults.merged(pages[key])
    return defaults


def parse_rotate_specs(specs: Sequence[str]) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for spec in specs:
        if "=" not in spec:
            raise SettingsError("--rotate 格式应为 NAME=90")
        name, value = spec.split("=", 1)
        try:
            rotation = int(value)
        except ValueError as exc:
            raise SettingsError("旋转角度必须是 0/90/180/270") from exc
        if rotation not in VALID_ROTATIONS:
            raise SettingsError("旋转角度必须是 0/90/180/270")
        result.setdefault(name.strip(), {})["rotate"] = rotation
    return result


def parse_erase_specs(specs: Sequence[str]) -> dict[str, dict[str, Any]]:
    result: dict[str, dict[str, Any]] = {}
    for spec in specs:
        if "=" not in spec:
            raise SettingsError("--erase 格式应为 NAME=x,y,w,h")
        name, value = spec.split("=", 1)
        try:
            rect = EraseRect.from_value([float(v) for v in value.split(",")])
        except ValueError as exc:
            raise SettingsError("--erase 格式应为 NAME=x,y,w,h") from exc
        entry = result.setdefault(name.strip(), {})
        entry.setdefault("erase", []).append([rect.x, rect.y, rect.w, rect.h])
    return result


def merge_page_overrides(
    base: dict[str, dict[str, Any]],
    extra: dict[str, dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    merged = {k: dict(v) for k, v in base.items()}
    for key, value in extra.items():
        merged.setdefault(key, {}).update(value)
    return merged
