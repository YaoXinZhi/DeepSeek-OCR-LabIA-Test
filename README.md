# DeepSeek-OCR PDF Table Pipeline

This repository is a reproducible pilot for extracting tabular information from
French phytosanitary PDF reports with DeepSeek-OCR.

The important step is DeepSeek-OCR: it reads each rendered page PNG and produces
Markdown/HTML text where detected tables are preserved as `<table>` blocks. The
PDF-to-image step is only preprocessing; the final TSV files are parsed from the
DeepSeek-OCR Markdown/HTML output.

## Current Results

| Item | Value |
|---|---:|
| Input PDFs | 17 |
| Rendered page PNGs | 382 |
| DeepSeek-OCR page outputs | 254 / 382 pages (validation subset) |
| Extracted table files | 243 |
| Extracted table cells | 62,158 |

Included outputs:

```text
outputs/images/                 300-DPI PNG pages used by DeepSeek-OCR
outputs/ocr/pages/              per-page DeepSeek-OCR Markdown/HTML output
outputs/manifests/images.tsv    PDF page to PNG manifest
outputs/manifests/ocr.tsv       PNG page to OCR Markdown manifest
outputs/tables/table_index.tsv  one row per extracted table
outputs/tables/table_cells.tsv  one row per extracted table cell
outputs/tables/wide/            one TSV matrix per extracted table
```

Model weights and cache files are not committed. A local DeepSeek-OCR model
cache is about 6.3 GB once downloaded.

## Pipeline

```mermaid
flowchart LR
  A["PDF reports"] --> B["Render pages to PNG"]
  B --> C["DeepSeek-OCR image inference"]
  C --> D["Markdown/HTML with table blocks"]
  D --> E["Parse tables to TSV"]
```

## Quick Use

Create the lightweight CPU environment for PDF rendering and table parsing:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.pipeline.txt
```

Render PDFs to page images:

```bash
python scripts/pdf_to_images.py \
  --input-root Data/pdf_files_2023_2026 \
  --output-root outputs/images \
  --manifest outputs/manifests/images.tsv \
  --dpi 300
```

Run DeepSeek-OCR after preparing a CUDA GPU environment:

```bash
python scripts/deepseek_ocr_images.py \
  --manifest outputs/manifests/images.tsv \
  --output-root outputs/ocr \
  --ocr-manifest outputs/manifests/ocr.tsv \
  --attn-implementation eager \
  --torch-dtype bfloat16 \
  --eval-mode \
  --max-new-tokens 4096
```

Extract TSV tables:

```bash
python scripts/extract_tables_to_tsv.py \
  --ocr-manifest outputs/manifests/ocr.tsv \
  --output-root outputs/tables
```

## LabIA Notes

LabIA is the intended Slurm environment for this pipeline. The tested PDF
conversion job used:

```text
partition: all
cpus: 4
memory: 16 GB
time: 00:10:16 elapsed
output: 382 PNG files, 153 MB
```

DeepSeek-OCR LabIA setup is scripted with:

```bash
bash scripts/install_labia_env.sh deepseek-ocr-tables 3.10
sbatch slurm/04_deepseek_ocr_smoke.sbatch
sbatch slurm/01_deepseek_ocr.sbatch
```

The committed OCR outputs are a representative validation subset, which is
sufficient to show that the end-to-end image-to-TSV pipeline works.
The public repository intentionally omits private hostnames, usernames, SSH
aliases, and absolute server paths.

## More Detail

See [docs/EXPERIMENT_REPORT.md](docs/EXPERIMENT_REPORT.md) for the full run
report, resource notes, environment details, and caveats.
