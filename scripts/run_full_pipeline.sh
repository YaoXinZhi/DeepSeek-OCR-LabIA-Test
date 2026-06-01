#!/usr/bin/env bash
set -euo pipefail

PDF_ROOT="${PDF_ROOT:-Data/pdf_files_2023_2026}"
IMAGE_ROOT="${IMAGE_ROOT:-outputs/images}"
IMAGE_MANIFEST="${IMAGE_MANIFEST:-outputs/manifests/images.tsv}"
OCR_ROOT="${OCR_ROOT:-outputs/ocr}"
OCR_MANIFEST="${OCR_MANIFEST:-outputs/manifests/ocr.tsv}"
TABLE_ROOT="${TABLE_ROOT:-outputs/tables}"
DPI="${DPI:-300}"

mkdir -p outputs/manifests logs

python scripts/pdf_to_images.py \
  --input-root "$PDF_ROOT" \
  --output-root "$IMAGE_ROOT" \
  --manifest "$IMAGE_MANIFEST" \
  --dpi "$DPI"

ocr_page_args=()
if [[ -n "${OCR_MAX_PAGES:-}" ]]; then
  ocr_page_args+=(--max-pages "$OCR_MAX_PAGES")
fi

python scripts/deepseek_ocr_images.py \
  --manifest "$IMAGE_MANIFEST" \
  --output-root "$OCR_ROOT" \
  --ocr-manifest "$OCR_MANIFEST" \
  --attn-implementation "${OCR_ATTN_IMPLEMENTATION:-eager}" \
  --torch-dtype "${OCR_TORCH_DTYPE:-bfloat16}" \
  --eval-mode \
  --max-new-tokens "${OCR_MAX_NEW_TOKENS:-4096}" \
  "${ocr_page_args[@]}"

python scripts/extract_tables_to_tsv.py \
  --ocr-manifest "$OCR_MANIFEST" \
  --output-root "$TABLE_ROOT"

echo "Pipeline complete."
echo "Images: $IMAGE_ROOT"
echo "OCR manifest: $OCR_MANIFEST"
echo "Tables: $TABLE_ROOT"
