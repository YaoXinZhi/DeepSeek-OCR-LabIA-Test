# Experiment Report: DeepSeek-OCR PDF Table Extraction

Report date: 2026-06-01  
Repository: `YaoXinZhi/DeepSeek-OCR-LabIA-PDF-Table-Pipeline`

## Objective

This pilot evaluates a reproducible workflow for extracting table information
from French phytosanitary PDF reports. The central question is whether
DeepSeek-OCR can convert page images into machine-readable Markdown/HTML tables
that can then be normalized into TSV files.

An additional pilot branch tests whether DeepSeek-OCR can parse standalone
paper chart images, such as line plots or scatter plots, into HTML tables that
can be normalized by the same TSV parser.

The main PDF-table workflow has three stages, with one optional chart branch:

1. Render each PDF page to a high-resolution PNG.
2. Run DeepSeek-OCR on each PNG to produce Markdown/HTML.
3. Parse DeepSeek-OCR table blocks into TSV outputs.
4. Optionally run DeepSeek-OCR in chart mode on selected figure PNGs and parse
   the returned chart tables into TSV.

PDF-to-image conversion is a preprocessing step. DeepSeek-OCR is the step that
recovers text and table structure from the page images.

## Input Data

Input directory in the repository:

```text
Data/pdf_files_2023_2026/
```

Dataset summary:

| Metric | Value |
|---|---:|
| PDF files | 17 |
| Total PDF size | about 17 MB |
| Rendered page PNGs | 382 |
| Rendered PNG size | 153 MB |
| Rendering DPI | 300 |

Per-file page counts:

| PDF | Pages |
|---|---:|
| `2023/2023-240_final.pdf` | 21 |
| `2023/2023-400_final.pdf` | 21 |
| `2024/2024-128_final.pdf` | 23 |
| `2024/2024-186_final.pdf` | 22 |
| `2024/2024-257.pdf` | 22 |
| `2024/2024-352.pdf` | 22 |
| `2024/2024-449.pdf` | 23 |
| `2024/2024-495.pdf` | 24 |
| `2024/2024-537.pdf` | 24 |
| `2024/2024-606_final.pdf` | 24 |
| `2025/2025-233_final.pdf` | 22 |
| `2025/2025-361_final.pdf` | 22 |
| `2025/2025-456_final.pdf` | 22 |
| `2025/2025-606_final.pdf` | 23 |
| `2025/2025-711_final.pdf` | 22 |
| `2025/2025-788_final.pdf` | 23 |
| `2026/2026-72_final.pdf` | 22 |

## Execution Environment

### LabIA preprocessing

LabIA was used as the Slurm environment for PDF rendering. Private hostnames,
usernames, SSH aliases, and absolute paths are intentionally omitted from this
public report. The project layout under the private project directory was:

```text
Data/pdf_files_2023_2026/       input PDFs
outputs/images/                 rendered PNG pages
outputs/manifests/images.tsv    image manifest
scripts/                        pipeline scripts
slurm/                          batch scripts
logs/                           runtime logs
```

Completed Slurm conversion job:

| Field | Value |
|---|---:|
| Job name | `pdf2img` |
| Partition | `all` |
| CPUs | 4 |
| Memory | 16 GB |
| Requested time | 04:00:00 |
| Elapsed time | 00:10:16 |
| Exit code | 0 |

The renderer first tries PyMuPDF. On LabIA, the tested run used the ImageMagick
fallback (`convert` and `identify`) because PyMuPDF could not be installed
cleanly in the lightweight environment.

### DeepSeek-OCR GPU inference

DeepSeek-OCR inference uses a CUDA GPU environment through the repository
driver and Slurm scripts. Hardware-specific private connection details are not
included in the repository.

Configured OCR environment:

| Component | Version / setting |
|---|---|
| GPU | CUDA-capable Slurm GPU allocation |
| Python | 3.10 |
| torch | 2.6.0 CUDA wheel target in `scripts/install_labia_env.sh` |
| transformers | 4.46.3 |
| tokenizers | 0.20.3 |
| attention implementation | `eager` |
| torch dtype | `bfloat16` |
| DeepSeek-OCR model | `deepseek-ai/DeepSeek-OCR` |
| Model revision | `9f30c71f441d010e5429c532364a86705536c53a` |
| Generation cap | 4096 new tokens per page |

The DeepSeek-OCR model cache is about 6.3 GB after download. Model weights and
cache files are not committed to GitHub.

LabIA execution is scripted as:

```bash
bash scripts/install_labia_env.sh deepseek-ocr-tables 3.10
sbatch slurm/04_deepseek_ocr_smoke.sbatch
sbatch slurm/01_deepseek_ocr.sbatch
sbatch slurm/05_deepseek_ocr_charts.sbatch
```

The OCR run was intentionally stopped after a representative subset was
completed. The project objective at this stage was to validate the pipeline and
produce auditable example outputs, not to OCR every rendered page.

## DeepSeek-OCR Configuration

The OCR driver is:

```text
scripts/deepseek_ocr_images.py
```

Prompt:

```text
<image>
<|grounding|>Convert the document to markdown.
```

This shorter prompt gave better table output than a longer custom prompt. On
table pages, DeepSeek-OCR produced HTML `<table>` blocks, often with detectable
row and cell structure. Some dense pages still contain OCR spelling mistakes or
malformed HTML; the parser keeps the output auditable rather than silently
correcting uncertain content.

Important driver settings:

- `--eval-mode`: uses DeepSeek-OCR's non-streaming return path, avoiding huge
  logs that duplicate OCR text.
- `--max-new-tokens 4096`: caps generation to reduce runaway repetition.
- `--torch-dtype bfloat16`: avoids dtype mismatch in the model's vision branch.
- `--attn-implementation eager`: avoids requiring `flash-attn`.

Chart prompt:

```text
<image>
Parse the figure.
```

This shorter chart prompt produced usable HTML `<table>` output for the tested
line/scatter figure examples. A more verbose chart instruction caused the model
to fall back to layout labels instead of data tables.

## Results

| Output | Value |
|---|---:|
| OCR manifest rows | 254 |
| OCR pages completed or reused | 254 / 382 |
| OCR error rows | 0 |
| Extracted table records | 243 |
| Extracted table cells | 62,158 |
| Wide TSV files | 243 |
| Chart figure examples | 3 |
| Chart OCR pages completed | 3 / 3 |
| Extracted chart table records | 3 |
| Extracted chart table cells | 91 |

These outputs are sufficient to demonstrate that DeepSeek-OCR can produce
Markdown/HTML table structures from the rendered report pages and that the
downstream parser can convert those structures into TSV files.

Main output files:

```text
outputs/manifests/images.tsv
outputs/manifests/ocr.tsv
outputs/ocr/pages/<document_id>/page_XXXX/<document_id>_page_XXXX.md
outputs/tables/table_index.tsv
outputs/tables/table_cells.tsv
outputs/tables/wide/<document_id>/<table_id>.tsv
examples/chart_images/<document_id>.png
outputs/manifests/chart_images.tsv
outputs/manifests/chart_ocr.tsv
outputs/chart_ocr/pages/<document_id>/page_0001/<document_id>_page_0001.md
outputs/chart_tables/wide/<document_id>/<table_id>.tsv
```

`table_cells.tsv` is the most loss-resistant final table output. Each row
contains the document id, year, source PDF, page number, table id, row index,
column index, and cell text.

## Table Extraction

The table parser is:

```text
scripts/extract_tables_to_tsv.py
```

It supports:

- DeepSeek-OCR HTML `<table>` blocks.
- Markdown pipe tables.
- Some malformed DeepSeek-OCR rows where text appears directly inside `<tr>`
  before the first `<td>`.

The parser writes:

```text
outputs/tables/table_index.tsv
outputs/tables/table_cells.tsv
outputs/tables/wide/
```

For chart-mode extraction, the same parser writes:

```text
outputs/chart_tables/table_index.tsv
outputs/chart_tables/table_cells.tsv
outputs/chart_tables/wide/
```

The shared `pdf_path` column is retained for compatibility with the page-table
pipeline. In chart outputs it stores the source label and figure filename.

Chart example summary:

| Source image | Output table | Rows x columns |
|---|---|---:|
| `examples/chart_images/cpt_json_reliability_by_size.png` | `outputs/chart_tables/wide/cpt_json_reliability_by_size/cpt_json_reliability_by_size_p0001_t01.tsv` | 6 x 3 |
| `examples/chart_images/cpt_ppl_tradeoff.png` | `outputs/chart_tables/wide/cpt_ppl_tradeoff/cpt_ppl_tradeoff_p0001_t01.tsv` | 13 x 4 |
| `examples/chart_images/extraction_reliability_tradeoff.png` | `outputs/chart_tables/wide/extraction_reliability_tradeoff/extraction_reliability_tradeoff_p0001_t01.tsv` | 7 x 3 |

## Reproducibility

Install lightweight dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.pipeline.txt
```

Render PDFs:

```bash
python scripts/pdf_to_images.py \
  --input-root Data/pdf_files_2023_2026 \
  --output-root outputs/images \
  --manifest outputs/manifests/images.tsv \
  --dpi 300
```

Run OCR on a GPU machine with the model available:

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

Run chart-to-table examples:

```bash
python scripts/images_to_manifest.py \
  --input-root examples/chart_images \
  --manifest outputs/manifests/chart_images.tsv \
  --source-label paper_chart_examples

python scripts/deepseek_ocr_images.py \
  --manifest outputs/manifests/chart_images.tsv \
  --output-root outputs/chart_ocr \
  --ocr-manifest outputs/manifests/chart_ocr.tsv \
  --prompt-mode chart \
  --attn-implementation eager \
  --torch-dtype bfloat16 \
  --eval-mode \
  --max-new-tokens 4096

python scripts/extract_tables_to_tsv.py \
  --ocr-manifest outputs/manifests/chart_ocr.tsv \
  --output-root outputs/chart_tables
```

LabIA batch scripts are provided in `slurm/` for cluster execution.

## Caveats

This is an OCR pilot, not a manually validated regulatory database. DeepSeek-OCR
successfully recovers table structure on dense scanned pages, but cell text can
contain spelling errors, missing accents, shifted columns, or malformed HTML on
crowded tables. The TSV outputs should therefore be treated as auditable OCR
extractions requiring downstream validation for scientific or regulatory use.

The chart-to-table branch is also an OCR/model-estimation workflow. Numeric
values inferred from plotted marks should be manually checked against the
original figure before being used as scientific measurements.
