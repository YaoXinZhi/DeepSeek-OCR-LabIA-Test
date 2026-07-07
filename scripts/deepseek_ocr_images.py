#!/usr/bin/env python3
"""Run DeepSeek-OCR on rendered page images."""

from __future__ import annotations

import argparse
import csv
import json
import os
import shutil
import sys
import time
from pathlib import Path

from tqdm import tqdm


DEFAULT_PROMPT = (
    "<image>\n"
    "<|grounding|>Convert the document to markdown."
)

CHART_PROMPT = (
    "<image>\n"
    "Parse the figure."
)

PROMPTS = {
    "document": DEFAULT_PROMPT,
    "chart": CHART_PROMPT,
}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", default="outputs/manifests/images.tsv")
    parser.add_argument("--output-root", default="outputs/ocr")
    parser.add_argument("--ocr-manifest", default="outputs/manifests/ocr.tsv")
    parser.add_argument("--model-name", default="deepseek-ai/DeepSeek-OCR")
    parser.add_argument("--prompt-mode", choices=sorted(PROMPTS), default="document")
    parser.add_argument("--prompt", default=None)
    parser.add_argument("--prompt-file", default=None)
    parser.add_argument("--base-size", type=int, default=1024)
    parser.add_argument("--image-size", type=int, default=640)
    parser.add_argument("--crop-mode", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--test-compress", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument(
        "--eval-mode",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Use DeepSeek-OCR eval mode so generated text is returned without streaming full OCR text to stdout.",
    )
    parser.add_argument("--attn-implementation", default="eager")
    parser.add_argument(
        "--torch-dtype",
        choices=("bfloat16", "float16", "float32"),
        default="bfloat16",
        help="Model dtype. DeepSeek-OCR remote code works best with bfloat16; use float32 only as a compatibility fallback.",
    )
    parser.add_argument("--device", default="cuda")
    parser.add_argument("--cuda-visible-devices", default=None)
    parser.add_argument("--max-pages", type=int, default=None)
    parser.add_argument("--start-index", type=int, default=0)
    parser.add_argument(
        "--max-new-tokens",
        type=int,
        default=4096,
        help="Cap DeepSeek-OCR generation length. The upstream remote code defaults to 8192.",
    )
    parser.add_argument("--overwrite", action="store_true")
    return parser.parse_args()


def resolve_prompt(args: argparse.Namespace) -> str:
    if args.prompt_file:
        return Path(args.prompt_file).read_text(encoding="utf-8")
    if args.prompt:
        return args.prompt
    return PROMPTS[args.prompt_mode]


def read_manifest(path: Path) -> list[dict[str, str]]:
    with path.open("r", newline="", encoding="utf-8") as handle:
        return list(csv.DictReader(handle, delimiter="\t"))


def write_manifest(path: Path, rows: list[dict[str, str]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "document_id",
        "year",
        "pdf_path",
        "page_num",
        "image_path",
        "ocr_markdown_path",
        "status",
        "seconds",
        "error",
    ]
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, delimiter="\t")
        writer.writeheader()
        writer.writerows(rows)


def newest_text_file(directory: Path) -> Path | None:
    candidates: list[Path] = []
    for suffix in ("*.md", "*.mmd", "*.txt", "*.html"):
        candidates.extend(directory.rglob(suffix))
    if not candidates:
        return None
    return max(candidates, key=lambda path: path.stat().st_mtime)


def copy_visual_outputs(source_dir: Path, dest_dir: Path) -> None:
    for suffix in ("*.jpg", "*.jpeg", "*.png", "*.pdf"):
        for source in source_dir.rglob(suffix):
            if source.is_file():
                target = dest_dir / "artifacts" / source.relative_to(source_dir)
                target.parent.mkdir(parents=True, exist_ok=True)
                if not target.exists():
                    shutil.copy2(source, target)


def load_model(args: argparse.Namespace):
    import torch
    from transformers import AutoModel, AutoTokenizer

    torch_dtype = {
        "bfloat16": torch.bfloat16,
        "float16": torch.float16,
        "float32": torch.float32,
    }[args.torch_dtype]
    tokenizer = AutoTokenizer.from_pretrained(args.model_name, trust_remote_code=True)
    model = AutoModel.from_pretrained(
        args.model_name,
        trust_remote_code=True,
        use_safetensors=True,
        torch_dtype=torch_dtype,
        _attn_implementation=args.attn_implementation,
    )
    if args.max_new_tokens:
        original_generate = model.generate

        def generate_with_cap(*generate_args, **generate_kwargs):
            requested = generate_kwargs.get("max_new_tokens", args.max_new_tokens)
            generate_kwargs["max_new_tokens"] = min(requested, args.max_new_tokens)
            return original_generate(*generate_args, **generate_kwargs)

        model.generate = generate_with_cap
    model = model.eval().to(args.device)
    return model, tokenizer, torch


def infer_page(
    model,
    tokenizer,
    torch,
    args: argparse.Namespace,
    row: dict[str, str],
    prompt: str,
) -> dict[str, str]:
    image_path = Path(row["image_path"])
    doc_id = row["document_id"]
    page_num = int(row["page_num"])
    page_dir = Path(args.output_root) / "pages" / doc_id / f"page_{page_num:04d}"
    scratch_dir = page_dir / "deepseek_raw"
    markdown_path = page_dir / f"{doc_id}_page_{page_num:04d}.md"
    meta_path = page_dir / "metadata.json"
    page_dir.mkdir(parents=True, exist_ok=True)
    scratch_dir.mkdir(parents=True, exist_ok=True)

    if markdown_path.exists() and markdown_path.stat().st_size > 0 and not args.overwrite:
        return {
            "document_id": row["document_id"],
            "year": row.get("year", ""),
            "pdf_path": row.get("pdf_path", ""),
            "page_num": row["page_num"],
            "image_path": row["image_path"],
            "ocr_markdown_path": str(markdown_path),
            "status": "skipped",
            "seconds": "0.000",
            "error": "",
        }

    start = time.time()
    result_text = ""
    error = ""
    status = "ok"
    try:
        result = model.infer(
            tokenizer,
            prompt=prompt,
            image_file=str(image_path),
            output_path=str(scratch_dir),
            base_size=args.base_size,
            image_size=args.image_size,
            crop_mode=args.crop_mode,
            save_results=not args.eval_mode,
            test_compress=args.test_compress,
            eval_mode=args.eval_mode,
        )
        if isinstance(result, str):
            result_text = result

        if not result_text.strip():
            raw_path = newest_text_file(scratch_dir)
            if raw_path is not None:
                result_text = raw_path.read_text(encoding="utf-8", errors="replace")

        markdown_path.write_text(result_text, encoding="utf-8")
        copy_visual_outputs(scratch_dir, page_dir)

        meta = {
            "document_id": doc_id,
            "page_num": page_num,
            "image_path": str(image_path),
            "model_name": args.model_name,
            "base_size": args.base_size,
            "image_size": args.image_size,
            "crop_mode": args.crop_mode,
            "test_compress": args.test_compress,
            "torch_dtype": args.torch_dtype,
            "eval_mode": args.eval_mode,
            "max_new_tokens": args.max_new_tokens,
            "prompt_mode": args.prompt_mode,
            "prompt": prompt,
        }
        meta_path.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception as exc:
        status = "error"
        error = repr(exc)
        markdown_path.write_text("", encoding="utf-8")
    finally:
        if hasattr(torch, "cuda") and torch.cuda.is_available():
            torch.cuda.empty_cache()

    seconds = time.time() - start
    return {
        "document_id": row["document_id"],
        "year": row.get("year", ""),
        "pdf_path": row.get("pdf_path", ""),
        "page_num": row["page_num"],
        "image_path": row["image_path"],
        "ocr_markdown_path": str(markdown_path),
        "status": status,
        "seconds": f"{seconds:.3f}",
        "error": error,
    }


def main() -> None:
    args = parse_args()
    if args.cuda_visible_devices is not None:
        os.environ["CUDA_VISIBLE_DEVICES"] = args.cuda_visible_devices

    rows = read_manifest(Path(args.manifest))
    rows = rows[args.start_index :]
    if args.max_pages is not None:
        rows = rows[: args.max_pages]

    if not rows:
        print("No image rows found.", file=sys.stderr)
        sys.exit(1)

    prompt = resolve_prompt(args)
    model, tokenizer, torch = load_model(args)
    out_rows: list[dict[str, str]] = []
    for row in tqdm(rows, desc="DeepSeek-OCR pages"):
        out_rows.append(infer_page(model, tokenizer, torch, args, row, prompt))
        write_manifest(Path(args.ocr_manifest), out_rows)

    ok = sum(1 for row in out_rows if row["status"] in {"ok", "skipped"})
    print(f"Wrote OCR manifest to {args.ocr_manifest}: {ok}/{len(out_rows)} pages completed")


if __name__ == "__main__":
    main()
