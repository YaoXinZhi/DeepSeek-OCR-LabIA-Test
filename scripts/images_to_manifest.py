#!/usr/bin/env python3
"""Create a DeepSeek-OCR image manifest for arbitrary chart or figure images."""

from __future__ import annotations

import argparse
import csv
import re
from pathlib import Path


IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".tif", ".tiff"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-root", default="examples/chart_images")
    parser.add_argument("--manifest", default="outputs/manifests/chart_images.tsv")
    parser.add_argument("--source-label", default="chart_examples")
    parser.add_argument("--recursive", action=argparse.BooleanOptionalAction, default=True)
    return parser.parse_args()


def slugify(value: str) -> str:
    value = re.sub(r"[^A-Za-z0-9._-]+", "_", value.strip())
    value = re.sub(r"_+", "_", value)
    return value.strip("_") or "image"


def image_paths(input_root: Path, recursive: bool) -> list[Path]:
    iterator = input_root.rglob("*") if recursive else input_root.glob("*")
    return sorted(
        path
        for path in iterator
        if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES
    )


def main() -> None:
    args = parse_args()
    input_root = Path(args.input_root)
    manifest_path = Path(args.manifest)
    paths = image_paths(input_root, args.recursive)
    if not paths:
        raise SystemExit(f"No image files found under {input_root}")

    manifest_path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "document_id",
        "year",
        "pdf_path",
        "page_index",
        "page_num",
        "page_count",
        "image_path",
        "dpi",
        "width",
        "height",
    ]

    rows: list[dict[str, str | int]] = []
    for index, path in enumerate(paths, start=1):
        relative_path = path.relative_to(input_root)
        document_id = slugify(relative_path.with_suffix("").as_posix())
        rows.append(
            {
                "document_id": document_id,
                "year": "",
                "pdf_path": f"{args.source_label}/{relative_path.as_posix()}",
                "page_index": 0,
                "page_num": 1,
                "page_count": 1,
                "image_path": str(path),
                "dpi": "",
                "width": "",
                "height": "",
            }
        )

    with manifest_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, delimiter="\t")
        writer.writeheader()
        writer.writerows(rows)

    print(f"Wrote {len(rows)} image records to {manifest_path}")


if __name__ == "__main__":
    main()
