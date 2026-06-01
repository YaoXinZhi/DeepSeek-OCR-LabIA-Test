#!/usr/bin/env python3
"""Render PDF pages to images and write a page manifest."""

from __future__ import annotations

import argparse
import csv
import shutil
import subprocess
from pathlib import Path

try:
    import fitz
except ImportError:  # pragma: no cover - depends on remote environment
    fitz = None

try:
    from tqdm import tqdm
except ImportError:  # pragma: no cover - depends on remote environment
    def tqdm(iterable, **_: object):
        return iterable


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-root", default="Data/pdf_files_2023_2026")
    parser.add_argument("--output-root", default="outputs/images")
    parser.add_argument("--manifest", default="outputs/manifests/images.tsv")
    parser.add_argument("--dpi", type=int, default=300)
    parser.add_argument("--format", choices=["png", "jpg"], default="png")
    parser.add_argument("--overwrite", action="store_true")
    parser.add_argument("--max-pdfs", type=int, default=None)
    parser.add_argument("--max-pages", type=int, default=None)
    return parser.parse_args()


def doc_id_for(pdf_path: Path) -> str:
    return pdf_path.stem.replace(" ", "_")


def year_for(pdf_path: Path) -> str:
    parent = pdf_path.parent.name
    return parent if parent.isdigit() else ""


def render_pdf(
    pdf_path: Path,
    input_root: Path,
    output_root: Path,
    dpi: int,
    image_format: str,
    overwrite: bool,
    max_pages: int | None,
) -> list[dict[str, str | int]]:
    if fitz is None:
        return render_pdf_with_convert(
            pdf_path=pdf_path,
            input_root=input_root,
            output_root=output_root,
            dpi=dpi,
            image_format=image_format,
            overwrite=overwrite,
            max_pages=max_pages,
        )

    rows: list[dict[str, str | int]] = []
    document_id = doc_id_for(pdf_path)
    year = year_for(pdf_path)
    relative_pdf = pdf_path.relative_to(input_root)
    document = fitz.open(pdf_path)
    zoom = dpi / 72.0
    matrix = fitz.Matrix(zoom, zoom)

    page_count = len(document)
    if max_pages is not None:
        page_count = min(page_count, max_pages)

    for page_index in range(page_count):
        page_num = page_index + 1
        page = document.load_page(page_index)
        page_dir = output_root / year / document_id
        image_path = page_dir / f"page_{page_num:04d}.{image_format}"
        image_path.parent.mkdir(parents=True, exist_ok=True)

        if overwrite or not image_path.exists():
            pixmap = page.get_pixmap(matrix=matrix, alpha=False)
            pixmap.save(image_path)
            width = pixmap.width
            height = pixmap.height
        else:
            with fitz.open(image_path) as img_doc:
                rect = img_doc[0].rect
                width = int(rect.width)
                height = int(rect.height)

        rows.append(
            {
                "document_id": document_id,
                "year": year,
                "pdf_path": str(relative_pdf),
                "page_index": page_index,
                "page_num": page_num,
                "page_count": len(document),
                "image_path": str(image_path),
                "dpi": dpi,
                "width": width,
                "height": height,
            }
        )

    document.close()
    return rows


def run_text(command: list[str]) -> str:
    return subprocess.check_output(command, text=True, stderr=subprocess.DEVNULL).strip()


def pdf_page_count_with_identify(pdf_path: Path) -> int:
    output = run_text(["identify", "-format", "%n\n", str(pdf_path)])
    first = output.splitlines()[0]
    return int(first)


def image_size_with_identify(image_path: Path) -> tuple[int, int]:
    output = run_text(["identify", "-format", "%w %h", str(image_path)])
    width, height = output.split()
    return int(width), int(height)


def render_pdf_with_convert(
    pdf_path: Path,
    input_root: Path,
    output_root: Path,
    dpi: int,
    image_format: str,
    overwrite: bool,
    max_pages: int | None,
) -> list[dict[str, str | int]]:
    if shutil.which("convert") is None or shutil.which("identify") is None:
        raise RuntimeError("PyMuPDF is unavailable and ImageMagick convert/identify were not found.")

    rows: list[dict[str, str | int]] = []
    document_id = doc_id_for(pdf_path)
    year = year_for(pdf_path)
    relative_pdf = pdf_path.relative_to(input_root)
    total_pages = pdf_page_count_with_identify(pdf_path)
    page_count = total_pages if max_pages is None else min(total_pages, max_pages)

    for page_index in range(page_count):
        page_num = page_index + 1
        page_dir = output_root / year / document_id
        image_path = page_dir / f"page_{page_num:04d}.{image_format}"
        image_path.parent.mkdir(parents=True, exist_ok=True)

        if overwrite or not image_path.exists():
            subprocess.run(
                [
                    "convert",
                    "-density",
                    str(dpi),
                    f"{pdf_path}[{page_index}]",
                    "-alpha",
                    "remove",
                    "-alpha",
                    "off",
                    str(image_path),
                ],
                check=True,
            )

        width, height = image_size_with_identify(image_path)
        rows.append(
            {
                "document_id": document_id,
                "year": year,
                "pdf_path": str(relative_pdf),
                "page_index": page_index,
                "page_num": page_num,
                "page_count": total_pages,
                "image_path": str(image_path),
                "dpi": dpi,
                "width": width,
                "height": height,
            }
        )

    return rows


def main() -> None:
    args = parse_args()
    input_root = Path(args.input_root)
    output_root = Path(args.output_root)
    manifest_path = Path(args.manifest)

    pdf_paths = sorted(input_root.rglob("*.pdf"))
    if args.max_pdfs is not None:
        pdf_paths = pdf_paths[: args.max_pdfs]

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

    all_rows: list[dict[str, str | int]] = []
    for pdf_path in tqdm(pdf_paths, desc="Rendering PDFs"):
        all_rows.extend(
            render_pdf(
                pdf_path=pdf_path,
                input_root=input_root,
                output_root=output_root,
                dpi=args.dpi,
                image_format=args.format,
                overwrite=args.overwrite,
                max_pages=args.max_pages,
            )
        )

    with manifest_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, delimiter="\t")
        writer.writeheader()
        writer.writerows(all_rows)

    print(f"Wrote {len(all_rows)} image records to {manifest_path}")


if __name__ == "__main__":
    main()
