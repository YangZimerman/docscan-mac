"""Command-line interface."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .pipeline import PipelineError, process_directory
from .settings import (
    DEFAULT_BORDER,
    DEFAULT_CROP,
    SettingsError,
    discover_images,
    load_config,
    merge_page_overrides,
    parse_csv4,
    parse_erase_specs,
    parse_rotate_specs,
)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="docscan",
        description="把一叠文档照片切成纸边、拉正透视、增强并合并为一个 A4 PDF。",
    )
    parser.add_argument("input_dir", type=Path, help="图片目录")
    parser.add_argument("-o", "--output", required=True, type=Path, help="输出 PDF 路径")
    parser.add_argument("--config", type=Path, help="JSON 配置（默认参数 + 单页覆盖）")
    parser.add_argument(
        "--mode",
        choices=["auto", "color", "bw"],
        help="全局模式；auto 会按红色印章自动选彩色或黑白",
    )
    parser.add_argument(
        "--border",
        metavar="T,R,B,L",
        help=f"页边清理比例，默认 {','.join(str(v) for v in DEFAULT_BORDER)}",
    )
    parser.add_argument(
        "--crop",
        metavar="T,R,B,L",
        help=f"裁切比例，默认 {','.join(str(v) for v in DEFAULT_CROP)}",
    )
    parser.add_argument(
        "--rotate-all",
        type=int,
        choices=[0, 90, 180, 270],
        help="所有页面先按此角度顺时针旋转；单页 --rotate/配置会覆盖",
    )
    parser.add_argument(
        "--rotate",
        action="append",
        default=[],
        metavar="NAME=DEG",
        help="单页旋转，例如 page-02.jpg=90；可重复",
    )
    parser.add_argument(
        "--erase",
        action="append",
        default=[],
        metavar="NAME=x,y,w,h",
        help="单页擦白区域（0~1 相对坐标），例如 page-01.jpg=0,0,0.2,0.08",
    )
    parser.add_argument("--dpi", type=int, default=300, help="输出 DPI，默认 300")
    parser.add_argument("--quality", type=int, default=92, help="JPEG 质量 50~100，默认 92")
    parser.add_argument("--keep-pages", type=Path, help="保留逐页 JPEG 到此目录")
    parser.add_argument("--contact-sheet", type=Path, help="预览图输出路径")
    parser.add_argument("--no-contact-sheet", action="store_true", help="不生成预览图")
    parser.add_argument("--debug", action="store_true", help="保存检测框调试图")
    parser.add_argument("--recursive", action="store_true", help="递归查找子目录")
    parser.add_argument("--reverse", action="store_true", help="反向排序")
    parser.add_argument("--force", action="store_true", help="允许覆盖已有 PDF")
    parser.add_argument("--dry-run", action="store_true", help="只列出图片，不处理")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if not args.input_dir.is_dir():
            raise SettingsError(f"输入目录不存在: {args.input_dir}")
        if args.output.suffix.lower() != ".pdf":
            raise SettingsError("输出文件必须以 .pdf 结尾")
        if args.output.exists() and not args.force:
            raise SettingsError(f"输出已存在，加 --force 覆盖: {args.output}")

        sources = discover_images(
            args.input_dir,
            recursive=args.recursive,
            reverse=args.reverse,
        )
        if not sources:
            raise SettingsError(f"目录里没有 jpg/jpeg/png/tif/tiff: {args.input_dir}")
        if args.dry_run:
            for index, source in enumerate(sources, 1):
                print(f"{index:03d}  {source}")
            return 0

        defaults, page_config = load_config(args.config)
        default_changes = {}
        if args.mode:
            default_changes["mode"] = args.mode
        if args.rotate_all is not None:
            default_changes["rotate"] = args.rotate_all
        if args.border:
            default_changes["border"] = parse_csv4(args.border, "--border")
        if args.crop:
            default_changes["crop"] = parse_csv4(args.crop, "--crop")
        if default_changes:
            defaults = defaults.merged(default_changes)

        cli_overrides = merge_page_overrides(
            parse_rotate_specs(args.rotate),
            parse_erase_specs(args.erase),
        )
        overrides = merge_page_overrides(page_config, cli_overrides)

        contact_sheet = None
        if not args.no_contact_sheet:
            contact_sheet = args.contact_sheet or args.output.with_name(
                f"{args.output.stem}_preview.jpg"
            )
        debug_dir = args.output.with_name(f"{args.output.stem}_debug") if args.debug else None

        results = process_directory(
            args.input_dir,
            args.output,
            sources=sources,
            defaults=defaults,
            overrides=overrides,
            dpi=args.dpi,
            quality=args.quality,
            keep_pages=args.keep_pages,
            contact_sheet=contact_sheet,
            debug_dir=debug_dir,
        )

        colour_pages = sum(1 for result in results if result.mode == "color")
        landscape_pages = sum(1 for result in results if result.landscape)
        print(
            f"\n完成: {len(results)} 页 -> {args.output}\n"
            f"彩色页 {colour_pages}，横向页 {landscape_pages}"
        )
        if contact_sheet:
            print(f"预览: {contact_sheet}")
        return 0
    except (SettingsError, PipelineError, ValueError, RuntimeError) as exc:
        print(f"错误: {exc}", file=sys.stderr)
        return 2
    except KeyboardInterrupt:
        print("\n已取消", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
