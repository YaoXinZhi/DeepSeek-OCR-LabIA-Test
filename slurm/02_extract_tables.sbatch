#!/bin/bash
#SBATCH --job-name=ocr_tables
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
#SBATCH --partition=all
#SBATCH --cpus-per-task=2
#SBATCH --mem=8G
#SBATCH --time=04:00:00

set -euo pipefail

cd "${SLURM_SUBMIT_DIR}"
source .venv/bin/activate

mkdir -p logs outputs/tables
python scripts/extract_tables_to_tsv.py \
  --ocr-manifest outputs/manifests/ocr.tsv \
  --output-root outputs/tables
