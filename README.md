# DeepSeek-OCR LabIA PDF Table Extraction Pilot

Reproducible pilot pipeline for converting INRAE PDF reports into page images,
preparing DeepSeek-OCR inference on the LabIA Slurm cluster, and extracting OCR
tables into TSV files.

This repository is intended as a transparent technical handover: it includes the
input PDFs, the conversion/OCR/table-extraction code, Slurm job scripts, a page
image manifest, and the current experiment report.

## Current Status

| Component | Status |
|---|---|
| PDF data upload | Complete |
| LabIA project deployment | Complete |
| CPU helper environment | Complete |
| PDF-to-image conversion | Complete |
| Image manifest | Complete |
| DeepSeek-OCR inference code | Implemented |
| Table-to-TSV parser | Implemented and smoke-tested |
| Full DeepSeek-OCR inference | Pending GPU/OCR environment validation |
| Final OCR-derived TSV tables | Pending OCR inference |

The main completed result is:

```text
outputs/manifests/images.tsv
```

It contains 382 page-image records generated from 17 PDF files at 300 DPI.

Rendered PNG images are not committed to GitHub to keep the repository compact.
They were generated on LabIA under:

```text
/mnt/beegfs/home/yao/deepseek_ocr_tables/outputs/images/
```

## Repository Layout

```text
Data/pdf_files_2023_2026/      Input PDFs used in this pilot
docs/EXPERIMENT_REPORT.md      Detailed experiment report and run notes
logs/                          Slurm logs for completed jobs
outputs/manifests/images.tsv   Manifest of rendered page images
scripts/pdf_to_images.py       PDF page renderer
scripts/deepseek_ocr_images.py DeepSeek-OCR image inference driver
scripts/extract_tables_to_tsv.py
                                Markdown/HTML table extraction to TSV
scripts/install_labia_env.sh   DeepSeek-OCR environment setup helper
scripts/run_full_pipeline.sh   Convenience wrapper for all steps
slurm/*.sbatch                 LabIA Slurm job scripts
requirements.pipeline.txt      Lightweight CPU pipeline dependencies
requirements.deepseek-ocr.txt  DeepSeek-OCR Python dependencies
```

## Data Summary

| Metric | Value |
|---|---:|
| PDF files | 17 |
| Total PDF size | 17 MB |
| Rendered pages | 382 |
| Rendered PNG files on LabIA | 382 |
| Rendered PNG size on LabIA | 152 MB |
| Image manifest lines | 383 including header |

The per-PDF page counts are listed in
[docs/EXPERIMENT_REPORT.md](docs/EXPERIMENT_REPORT.md).

## LabIA Deployment

The tested LabIA deployment path is:

```text
/mnt/beegfs/home/yao/deepseek_ocr_tables
```

The LabIA entry point is a Slurm login node. Long-running or GPU work should be
submitted through Slurm rather than run directly on the login node.

Observed Slurm resources during this pilot:

```text
Partitions: all, testing, pcie, nvlink
GPU resource shapes: gpu:2, gpu:3, gpu:4
Example CPU counts: 32, 56, 80
Example memory sizes: 128 GB, 176 GB, 368 GB
Operational job time limit used here: 48:00:00
```

Completed conversion job:

```text
JobID: 921087
Job name: pdf2img
Partition: all
Requested resources: 4 CPUs, 16 GB RAM, 04:00:00
State: COMPLETED
Elapsed: 00:10:16
ExitCode: 0:0
```

## Installation

### Lightweight CPU pipeline

The CPU pipeline covers PDF-to-image conversion and table extraction from OCR
Markdown/HTML output.

On LabIA:

```bash
cd /mnt/beegfs/home/yao/deepseek_ocr_tables

# The tested environment used an existing Python 3.12.9 interpreter to create
# a project-local venv.
/mnt/beegfs/home/yao/anaconda3/envs/xzyao/bin/python -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip setuptools wheel
python -m pip install -r requirements.pipeline.txt
```

For a different account or machine, any recent Python 3.10+ environment should
work for the lightweight steps:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.pipeline.txt
```

### DeepSeek-OCR environment

DeepSeek-OCR was checked against the official sources on 2026-06-01:

- <https://github.com/deepseek-ai/DeepSeek-OCR>
- <https://huggingface.co/deepseek-ai/DeepSeek-OCR>

The official Transformers route recommends:

```text
Python 3.12.9
CUDA 11.8
torch 2.6.0
transformers 4.46.3
tokenizers 0.20.3
flash-attn 2.7.3
```

The helper script is:

```bash
bash scripts/install_labia_env.sh deepseek-ocr-tables 3.12.9
```

In this pilot, the full DeepSeek-OCR environment was not completed on LabIA.
`conda create` and `conda create --clone` were very slow or timed out, and some
pip packages attempted source builds on CentOS 7 with an old system GCC. The
CPU pipeline was adjusted to avoid those compiled dependencies.

## Usage

### 1. Convert PDFs to images

Recommended on LabIA:

```bash
cd /mnt/beegfs/home/yao/deepseek_ocr_tables
sbatch slurm/00_convert_pdfs.sbatch
```

Direct execution:

```bash
source .venv/bin/activate
python scripts/pdf_to_images.py \
  --input-root Data/pdf_files_2023_2026 \
  --output-root outputs/images \
  --manifest outputs/manifests/images.tsv \
  --dpi 300
```

The renderer first tries PyMuPDF. If PyMuPDF is unavailable, it automatically
falls back to ImageMagick `convert` and `identify`, which are available on
LabIA.

### 2. Run DeepSeek-OCR on page images

After a working GPU/OCR environment is available:

```bash
sbatch slurm/01_deepseek_ocr.sbatch
```

For a small smoke test:

```bash
python scripts/deepseek_ocr_images.py \
  --manifest outputs/manifests/images.tsv \
  --output-root outputs/ocr \
  --ocr-manifest outputs/manifests/ocr.tsv \
  --max-pages 2 \
  --overwrite
```

Expected OCR outputs:

```text
outputs/ocr/pages/<document_id>/page_XXXX/*.md
outputs/manifests/ocr.tsv
```

### 3. Extract OCR tables to TSV

After OCR Markdown/HTML exists:

```bash
sbatch slurm/02_extract_tables.sbatch
```

Direct execution:

```bash
source .venv/bin/activate
python scripts/extract_tables_to_tsv.py \
  --ocr-manifest outputs/manifests/ocr.tsv \
  --output-root outputs/tables
```

Expected table outputs:

```text
outputs/tables/table_index.tsv
outputs/tables/table_cells.tsv
outputs/tables/wide/<document_id>/<table_id>.tsv
```

`table_cells.tsv` is the most loss-resistant output: each row is one table cell
with document, page, table, row, and column coordinates.

## Results Included in This Repository

Included:

- Input PDF files
- PDF-to-image code
- DeepSeek-OCR driver code
- Table extraction code
- Slurm scripts
- `outputs/manifests/images.tsv`
- `logs/pdf2img-921087.out`
- `logs/pdf2img-921087.err`
- Experiment report

Not included:

- Rendered PNG page images, because they take 152 MB and are reproducible from
  the included PDFs and scripts.
- Real DeepSeek-OCR Markdown outputs, because the GPU/OCR environment was not
  fully validated yet.
- Real final table TSVs, because they depend on the OCR outputs.

## Next Steps

1. Re-run `slurm/03_probe_gpu_envs.sbatch` when a GPU can be allocated, to
   check whether existing LabIA environments already contain working
   `torch`, `transformers`, and `flash_attn`.
2. Complete or repair the DeepSeek-OCR environment using the official
   Transformers dependency versions.
3. Run `scripts/deepseek_ocr_images.py --max-pages 2` as a smoke test.
4. Submit full OCR inference with `slurm/01_deepseek_ocr.sbatch`.
5. Run `slurm/02_extract_tables.sbatch` and manually inspect tables from at
   least a few PDFs across years.

## Notes on Public Sharing

This public repository intentionally excludes private SSH configuration files,
API keys, local Codex state, and private helper notes. The LabIA deployment path
and Slurm resource notes are included only as reproducibility metadata for this
experiment.
