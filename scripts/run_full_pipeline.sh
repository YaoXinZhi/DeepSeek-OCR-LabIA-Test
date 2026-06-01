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

python scripts/deepseek_ocr_images.py \
  --manifest "$IMAGE_MANIFEST" \
  --output-root "$OCR_ROOT" \
  --ocr-manifest "$OCR_MANIFEST"

python scripts/extract_tables_to_tsv.py \
  --ocr-manifest "$OCR_MANIFEST" \
  --output-root "$TABLE_ROOT"

echo "Pipeline complete."
echo "Images: $IMAGE_ROOT"
echo "OCR manifest: $OCR_MANIFEST"
echo "Tables: $TABLE_ROOT"
