# Experiment Report: DeepSeek-OCR Pipeline on LabIA

Report date: 2026-06-01  
Repository: `YaoXinZhi/DeepSeek-OCR-LabIA-PDF-Table-Pipeline`  
Tested LabIA deployment: `/mnt/beegfs/home/yao/deepseek_ocr_tables`

## Objective

The goal of this pilot is to build a reproducible pipeline for extracting table
information from INRAE PDF reports:

1. Convert each PDF page into a high-resolution image.
2. Run DeepSeek-OCR on the page images and preserve tables in Markdown or HTML.
3. Parse OCR tables into TSV files.
4. Keep enough metadata to audit document, page, table, row, and cell provenance.

## Input Data

Input directory:

```text
Data/pdf_files_2023_2026/
```

LabIA deployment directory:

```text
/mnt/beegfs/home/yao/deepseek_ocr_tables/Data/pdf_files_2023_2026/
```

Dataset summary:

| Metric | Value |
|---|---:|
| PDF files | 17 |
| Total PDF size | 17 MB |
| Rendered pages | 382 |
| Rendered PNG files | 382 |
| Rendered PNG size on LabIA | 152 MB |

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

## LabIA Configuration

LabIA was used as a Slurm cluster. Heavy work was submitted through Slurm jobs.

Observed resources during the test:

```text
Partitions: all, testing, pcie, nvlink
GPU resource shapes: gpu:2, gpu:3, gpu:4
Example CPU counts: 32, 56, 80
Example memory sizes: 128 GB, 176 GB, 368 GB
Operational job time limit used in scripts: 48:00:00
```

The project was deployed under:

```text
/mnt/beegfs/home/yao/deepseek_ocr_tables
```

The BeegFS project contents after the completed conversion step were:

```text
Data/                    17 MB
outputs/images/          152 MB
outputs/manifests/       42 KB
.venv/                   21 MB
```

## Environment Setup

A project-local virtual environment was created:

```text
/mnt/beegfs/home/yao/deepseek_ocr_tables/.venv
```

Runtime:

```text
Python 3.12.9
pip 26.1.1
```

Installed lightweight dependencies:

```text
beautifulsoup4 4.14.3
tqdm 4.67.3
tabulate 0.10.0
```

The original plan was to create a conda environment named
`deepseek-ocr-tables`. On this LabIA session, both `conda create` and
`conda create --clone` were too slow or timed out. Therefore, the completed CPU
pipeline uses a small `.venv` created from an existing Python 3.12.9
interpreter.

## PDF-to-Image Conversion

Command used:

```bash
cd /mnt/beegfs/home/yao/deepseek_ocr_tables
sbatch slurm/00_convert_pdfs.sbatch
```

Completed Slurm job:

```text
JobID: 921087
JobName: pdf2img
Partition: all
Requested resources: 4 CPUs, 16 GB RAM, 04:00:00
State: COMPLETED
Elapsed: 00:10:16
ExitCode: 0:0
```

Outputs:

```text
outputs/images/
outputs/manifests/images.tsv
```

`images.tsv` contains:

```text
382 image records + 1 header = 383 lines
```

The conversion used 300 DPI PNG output. Example A4 pages were rendered to about
2480 x 3508 pixels.

### Implementation note

The first version used PyMuPDF. On LabIA, pip attempted to build PyMuPDF from
source, which failed because the system compiler is too old for the package
build requirements. The renderer was therefore updated to use a fallback:

1. Try PyMuPDF if available.
2. Otherwise use ImageMagick `convert` and `identify`.

LabIA provided:

```text
/usr/bin/convert
/usr/bin/identify
```

This fallback completed the conversion successfully.

## DeepSeek-OCR Status

DeepSeek-OCR was checked against the official sources on 2026-06-01:

- <https://github.com/deepseek-ai/DeepSeek-OCR>
- <https://huggingface.co/deepseek-ai/DeepSeek-OCR>

The official Transformers path recommends:

```text
Python 3.12.9
CUDA 11.8
torch 2.6.0
transformers 4.46.3
tokenizers 0.20.3
flash-attn 2.7.3
```

Implemented script:

```text
scripts/deepseek_ocr_images.py
```

Expected input:

```text
outputs/manifests/images.tsv
```

Expected OCR outputs:

```text
outputs/ocr/pages/<document_id>/page_XXXX/*.md
outputs/manifests/ocr.tsv
```

Default OCR prompt:

```text
<image>
<|grounding|>Convert the document to markdown. Preserve all tables completely as markdown or HTML tables. Do not omit table rows or cells.
```

### Current blocker

Full DeepSeek-OCR inference has not yet been completed. The blocker is the GPU
Python environment, not the input data or the pipeline code.

Observed issues:

1. `conda create -n deepseek-ocr-tables python=3.12.9` stalled or timed out.
2. `conda create --clone xzyao` also timed out.
3. pip attempted source builds for some packages on CentOS 7.
4. Source builds failed with old compiler errors, including GCC version
   requirements for NumPy/Pandas and C++17/C++20 requirements for PyMuPDF.
5. A GPU environment probe job could not be run immediately due to pending
   Slurm allocation and was cancelled to avoid leaving an idle queued job.

## Table Extraction Status

Implemented script:

```text
scripts/extract_tables_to_tsv.py
```

Supported OCR table formats:

- Markdown pipe tables
- HTML `<table>` elements

Expected outputs after OCR:

```text
outputs/tables/table_index.tsv
outputs/tables/table_cells.tsv
outputs/tables/wide/<document_id>/<table_id>.tsv
```

The parser was smoke-tested with a temporary OCR Markdown file containing one
HTML table and one Markdown table. It produced:

```text
2 table records
8 table cells
```

Real OCR-derived TSV tables are not yet available because the DeepSeek-OCR
inference step has not yet been completed.

## Included Results

Included in this GitHub repository:

- 17 input PDFs
- Page-image manifest: `outputs/manifests/images.tsv`
- Slurm conversion logs: `logs/pdf2img-921087.out` and
  `logs/pdf2img-921087.err`
- Pipeline scripts and Slurm scripts
- This experiment report

Not included:

- Rendered PNG files, because they are 152 MB and reproducible from the PDFs.
- Real OCR Markdown outputs, because OCR inference is pending.
- Real final table TSVs, because they depend on OCR inference.

## Reproducibility Commands

### Rebuild page images

```bash
cd /mnt/beegfs/home/yao/deepseek_ocr_tables
sbatch slurm/00_convert_pdfs.sbatch
```

### Probe GPU environments

```bash
sbatch slurm/03_probe_gpu_envs.sbatch
```

### Run OCR smoke test

After a working DeepSeek-OCR environment is available:

```bash
python scripts/deepseek_ocr_images.py \
  --manifest outputs/manifests/images.tsv \
  --output-root outputs/ocr \
  --ocr-manifest outputs/manifests/ocr.tsv \
  --max-pages 2 \
  --overwrite
```

### Extract TSV tables after OCR

```bash
source .venv/bin/activate
python scripts/extract_tables_to_tsv.py \
  --ocr-manifest outputs/manifests/ocr.tsv \
  --output-root outputs/tables
```

## Next Steps

1. Allocate a GPU node and run `slurm/03_probe_gpu_envs.sbatch`.
2. Complete the DeepSeek-OCR environment using the official Transformers
   dependency versions.
3. Run a 2-page OCR smoke test.
4. Run OCR on all 382 page images.
5. Generate final TSV outputs with `scripts/extract_tables_to_tsv.py`.
6. Manually inspect several tables across years to evaluate OCR quality and
   table completeness.

## Conclusion

The data preparation part of the pipeline is complete: 17 PDFs were converted
into 382 high-resolution page images, and the manifest is available for direct
OCR continuation. The code for OCR and table-to-TSV extraction is in place. The
remaining work is to finalize the DeepSeek-OCR GPU environment on LabIA and run
the OCR inference step.
