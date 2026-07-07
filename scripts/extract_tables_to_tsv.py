#!/usr/bin/env python3
"""Extract markdown/HTML tables from OCR text into TSV files."""

from __future__ import annotations

import argparse
import csv
import re
from pathlib import Path

from bs4 import BeautifulSoup


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ocr-manifest", default="outputs/manifests/ocr.tsv")
    parser.add_argument("--output-root", default="outputs/tables")
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args()


def read_tsv(path: Path) -> list[dict[str, str]]:
    with path.open("r", newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def clean_cell(value: object) -> str:
    text = "" if value is None else str(value)
    text = re.sub(r"<br\s*/?>", " ", text, flags=re.IGNORECASE)
    if "<" in text and ">" in text:
        text = BeautifulSoup(text, "html.parser").get_text(" ")
    text = text.replace("\u00a0", " ")
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def split_markdown_row(line: str) -> list[str]:
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|"):
        stripped = stripped[:-1]
    return [clean_cell(cell.replace(r"\|", "|")) for cell in stripped.split("|")]


def is_markdown_separator(line: str) -> bool:
    cells = split_markdown_row(line)
    if not cells:
        return False
    return all(re.fullmatch(r":?-{3,}:?", cell.strip()) for cell in cells)


def rectangularize(rows: list[list[str]]) -> list[list[str]]:
    width = max((len(row) for row in rows), default=0)
    return [row + [""] * (width - len(row)) for row in rows]


def extract_markdown_tables(text: str) -> list[list[list[str]]]:
    lines = text.splitlines()
    tables: list[list[list[str]]] = []
    i = 0
    while i < len(lines) - 1:
        current = lines[i]
        nxt = lines[i + 1]
        if "|" not in current or not is_markdown_separator(nxt):
            i += 1
            continue

        table_rows = [split_markdown_row(current)]
        i += 2
        while i < len(lines):
            line = lines[i]
            if "|" not in line or not line.strip():
                break
            if is_markdown_separator(line):
                i += 1
                continue
            table_rows.append(split_markdown_row(line))
            i += 1

        if len(table_rows) >= 2:
            tables.append(rectangularize(table_rows))
    return tables


def extract_html_tables(text: str) -> list[list[list[str]]]:
    if "<table" not in text.lower():
        return []

    tables: list[list[list[str]]] = []
    soup = BeautifulSoup(text, "html.parser")
    for table in soup.find_all("table"):
        rows: list[list[str]] = []
        for tr in table.find_all("tr"):
            row: list[str] = []
            pending_text: list[str] = []
            for child in tr.children:
                child_name = getattr(child, "name", None)
                if child_name in {"th", "td"}:
                    if pending_text:
                        row.append(clean_cell(" ".join(pending_text)))
                        pending_text = []
                    row.append(clean_cell(child.get_text(" ")))
                elif child_name is None:
                    text_piece = clean_cell(child)
                    if text_piece:
                        pending_text.append(text_piece)
            if pending_text:
                row.append(clean_cell(" ".join(pending_text)))
            if row:
                rows.append(row)
        if rows:
            tables.append(rectangularize(rows))
    return tables


def write_matrix(path: Path, table: list[list[str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, delimiter="\t")
        writer.writerows(table)


def main() -> None:
    args = parse_args()
    output_root = Path(args.output_root)
    wide_root = output_root / "wide"
    cell_path = output_root / "table_cells.tsv"
    index_path = output_root / "table_index.tsv"
    output_root.mkdir(parents=True, exist_ok=True)

    ocr_rows = read_tsv(Path(args.ocr_manifest))
    cell_rows: list[dict[str, str | int]] = []
    index_rows: list[dict[str, str | int]] = []

    for ocr_row in ocr_rows:
        if ocr_row.get("status") not in {"ok", "skipped"}:
            continue
        markdown_path = Path(ocr_row["ocr_markdown_path"])
        if not markdown_path.exists():
            continue

        text = markdown_path.read_text(encoding="utf-8", errors="replace")
        tables = extract_html_tables(text) + extract_markdown_tables(text)
        document_id = ocr_row["document_id"]
        page_num = int(ocr_row["page_num"])
        year = ocr_row.get("year", "")
        pdf_path = ocr_row.get("pdf_path", "")

        for table_idx, table in enumerate(tables, start=1):
            table_id = f"{document_id}_p{page_num:04d}_t{table_idx:02d}"
            wide_path = wide_root / document_id / f"{table_id}.tsv"
            write_matrix(wide_path, table)

            row_count = len(table)
            col_count = max((len(row) for row in table), default=0)
            index_rows.append(
                {
                    "table_id": table_id,
                    "document_id": document_id,
                    "year": year,
                    "pdf_path": pdf_path,
                    "page_num": page_num,
                    "table_index_on_page": table_idx,
                    "row_count": row_count,
                    "col_count": col_count,
                    "wide_tsv_path": str(wide_path),
                    "ocr_markdown_path": str(markdown_path),
                }
            )

            for row_index, row in enumerate(table):
                for col_index, cell in enumerate(row):
                    cell_rows.append(
                        {
                            "table_id": table_id,
                            "document_id": document_id,
                            "year": year,
                            "pdf_path": pdf_path,
                            "page_num": page_num,
                            "table_index_on_page": table_idx,
                            "row_index": row_index,
                            "col_index": col_index,
                            "cell_text": cell,
                            "wide_tsv_path": str(wide_path),
                            "ocr_markdown_path": str(markdown_path),
                        }
                    )

    with cell_path.open("w", newline="", encoding="utf-8") as handle:
        fieldnames = [
            "table_id",
            "document_id",
            "year",
            "pdf_path",
            "page_num",
            "table_index_on_page",
            "row_index",
            "col_index",
            "cell_text",
            "wide_tsv_path",
            "ocr_markdown_path",
        ]
        writer = csv.DictWriter(handle, fieldnames=fieldnames, delimiter="\t")
        writer.writeheader()
        writer.writerows(cell_rows)

    with index_path.open("w", newline="", encoding="utf-8") as handle:
        fieldnames = [
            "table_id",
            "document_id",
            "year",
            "pdf_path",
            "page_num",
            "table_index_on_page",
            "row_count",
            "col_count",
            "wide_tsv_path",
            "ocr_markdown_path",
        ]
        writer = csv.DictWriter(handle, fieldnames=fieldnames, delimiter="\t")
        writer.writeheader()
        writer.writerows(index_rows)

    print(f"Wrote {len(index_rows)} table records to {index_path}")
    print(f"Wrote {len(cell_rows)} table cells to {cell_path}")


if __name__ == "__main__":
    main()
