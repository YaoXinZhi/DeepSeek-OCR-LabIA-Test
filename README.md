# DeepSeek-OCR PDF Table Pipeline

This repository is a reproducible pilot for extracting tabular information from
French phytosanitary PDF reports with DeepSeek-OCR.

DeepSeek-OCR is the core model step. It reads a rendered page image, recognizes
text from the visual page, and returns structured Markdown/HTML. For table-heavy
pages, the useful output is not only plain text: DeepSeek-OCR often preserves
detected tables as HTML `<table>` blocks or Markdown tables. The PDF-to-image
step is only preprocessing; the final TSV files are parsed from the
DeepSeek-OCR Markdown/HTML output.

The same driver also supports a chart/figure mode. With `--prompt-mode chart`,
DeepSeek-OCR is prompted to parse a chart image directly and can return an HTML
table for line plots, scatter plots, or similar figure panels. These chart
values are OCR/model estimates from the visual figure and should be checked
before scientific use.

In this project, DeepSeek-OCR is used to:

- recognize text from page images, including scanned or image-like PDF pages;
- preserve page structure such as headings, paragraphs, lists, and tables;
- convert visual table regions into machine-readable Markdown/HTML tables;
- convert selected chart or figure images into machine-readable HTML tables;
- provide auditable intermediate files that can be traced back to the source
  PDF page and then normalized into TSV.

## Current Results

| Item | Value |
|---|---:|
| Input PDFs | 17 |
| Rendered page PNGs | 382 |
| DeepSeek-OCR page outputs | 254 / 382 pages (validation subset) |
| Extracted table files | 243 |
| Extracted table cells | 62,158 |
| Chart figure examples | 3 |
| Extracted chart tables | 3 |
| Extracted chart cells | 91 |

Included outputs:

```text
outputs/images/                 300-DPI PNG pages used by DeepSeek-OCR
outputs/ocr/pages/              per-page DeepSeek-OCR Markdown/HTML output
outputs/manifests/images.tsv    PDF page to PNG manifest
outputs/manifests/ocr.tsv       PNG page to OCR Markdown manifest
outputs/tables/table_index.tsv  one row per extracted table
outputs/tables/table_cells.tsv  one row per extracted table cell
outputs/tables/wide/            one TSV matrix per extracted table
examples/chart_images/          source chart images for figure parsing examples
outputs/chart_ocr/pages/        DeepSeek-OCR chart-mode HTML output
outputs/chart_tables/wide/      TSV matrices parsed from chart-mode output
```

Model weights and cache files are not committed. A local DeepSeek-OCR model
cache is about 6.3 GB once downloaded.

## Real Example

This example shows one page image and the corresponding extracted table.

Source chain:

```text
source PDF:       Data/pdf_files_2023_2026/2023/2023-400_final.pdf
document_id:      2023-400_final
page image:       outputs/images/2023/2023-400_final/page_0006.png
OCR markdown:     outputs/ocr/pages/2023-400_final/page_0006/2023-400_final_page_0006.md
extracted table:  outputs/tables/wide/2023-400_final/2023-400_final_p0006_t01.tsv
table_id:         2023-400_final_p0006_t01
```

Rendered page image:

![Rendered PDF page with a hazard table](outputs/images/2023/2023-400_final/page_0006.png)

Extracted TSV table, rendered here for readability:

| Classe et catégorie de danger | Mention de danger | Libellé de la mention de danger |
|---|---|---|
| Dangers pour l'environnement |  |  |
| Dangers pour le milieu aquatique – Danger aigu, catégorie 1 | H400* | Très toxique pour les organismes aquatiques. |
| Dangers pour le milieu aquatique – Danger chronique, catégorie 1 | H410* | Très toxique pour les organismes aquatiques, entraîne des effets néfastes à long terme |

## Chart-to-Table Examples

These examples use committed paper-figure PNGs as the source images. The same
naming convention is used for each figure:

```text
source image:     examples/chart_images/<document_id>.png
OCR markdown:     outputs/chart_ocr/pages/<document_id>/page_0001/<document_id>_page_0001.md
extracted table:  outputs/chart_tables/wide/<document_id>/<document_id>_p0001_t01.tsv
table_id:         <document_id>_p0001_t01
```

### Example A: JSON validity and relation F1

![Chart image: JSON validity and relation F1](examples/chart_images/cpt_json_reliability_by_size.png)

Output TSV: `outputs/chart_tables/wide/cpt_json_reliability_by_size/cpt_json_reliability_by_size_p0001_t01.tsv`

| Model variant | Valid JSON outputs (%) | End-to-end relation F1 |
|---|---:|---:|
| Original | 100 | 0.35 |
| 200M | 50 | 0.21 |
| 500M | 5 | 0.10 |
| 1B | 0 | 0.04 |
| CPT+IFT | 0 | 0.04 |

### Example B: CPT budget and perplexity

![Chart image: CPT budget and perplexity](examples/chart_images/cpt_ppl_tradeoff.png)

Output TSV: `outputs/chart_tables/wide/cpt_ppl_tradeoff/cpt_ppl_tradeoff_p0001_t01.tsv`

| Chart | Category | CPT budget | Perplexity |
|---|---|---|---:|
| a | Original | 1M | 9.4 |
| a | 200M | 1M | 14.8 |
| a | 500M | 1M | 9.9 |
| a | 1B | 1M | 9.2 |
| b | 500M | 1M | 11.8 |
| c | 1B | 1M | 11.8 |

### Example C: JSON reliability versus relation F1

![Chart image: JSON reliability versus relation F1](examples/chart_images/extraction_reliability_tradeoff.png)

Output TSV: `outputs/chart_tables/wide/extraction_reliability_tradeoff/extraction_reliability_tradeoff_p0001_t01.tsv`

| Model | Valid JSON outputs (%) | Relation F1 |
|---|---:|---:|
| CPT+IFT | 88 | 0.44 |
| EPOP+DP+BB4 | 88 | 0.43 |
| IFT | 88 | 0.34 |
| Original | 88 | 0.33 |
| CPT-200M only | 38 | 0.32 |

## Pipeline

```mermaid
flowchart LR
  A["PDF reports"] --> B["Render pages to PNG"]
  B --> C["DeepSeek-OCR image inference"]
  C --> D["Markdown/HTML with table blocks"]
  D --> E["Parse tables to TSV"]
  F["Chart PNGs"] --> G["DeepSeek-OCR chart mode"]
  G --> H["HTML table"]
  H --> E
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

Run the chart-to-table branch on standalone chart images:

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

## File Naming

The outputs are intentionally named so that each table can be traced back to the
original PDF page.

1. Start from the source PDF path, for example
   `Data/pdf_files_2023_2026/2023/2023-400_final.pdf`.
2. The `document_id` is the PDF filename without `.pdf`: `2023-400_final`.
3. The rendered image for page 6 is
   `outputs/images/2023/2023-400_final/page_0006.png`.
4. The OCR output for the same page is
   `outputs/ocr/pages/2023-400_final/page_0006/2023-400_final_page_0006.md`.
5. Extracted tables are named with page and table number:
   `2023-400_final_p0006_t01.tsv`.

For programmatic lookup:

- `outputs/manifests/images.tsv` maps each PDF page to its rendered PNG.
- `outputs/manifests/ocr.tsv` maps each PNG to its DeepSeek-OCR Markdown file.
- `outputs/tables/table_index.tsv` maps each `table_id` to its source PDF,
  page number, OCR Markdown file, and wide TSV file.
- `outputs/tables/table_cells.tsv` stores one cell per row for downstream
  analysis.
- `outputs/manifests/chart_images.tsv` maps each chart PNG to a `document_id`.
- `outputs/chart_tables/table_index.tsv` maps each chart `table_id` to the
  source chart image, chart OCR Markdown file, and wide TSV file.
  The shared `pdf_path` column is retained for compatibility; in chart outputs
  it stores the source label plus figure filename.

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
sbatch slurm/05_deepseek_ocr_charts.sbatch
```

The committed OCR outputs are a representative validation subset, which is
sufficient to show that the end-to-end image-to-TSV pipeline works.
The public repository intentionally omits private hostnames, usernames, SSH
aliases, and absolute server paths.

## More Detail

See [docs/EXPERIMENT_REPORT.md](docs/EXPERIMENT_REPORT.md) for the full run
report, resource notes, environment details, and caveats.
