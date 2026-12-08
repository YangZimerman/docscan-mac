"""Shared result models."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class PageResult:
    source: Path
    page_path: Path
    page_number: int
    mode: str
    landscape: bool
    confidence: float
    red_fraction: float
    rotation: int
