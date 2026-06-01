#!/bin/bash
#SBATCH --job-name=pdf2img
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
#SBATCH --partition=all
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=04:00:00

set -euo pipefail

cd "${SLURM_SUBMIT_DIR}"
source .venv/bin/activate

mkdir -p logs outputs/manifests
python scripts/pdf_to_images.py \
  --input-root Data/pdf_files_2023_2026 \
  --output-root outputs/images \
  --manifest outputs/manifests/images.tsv \
  --dpi 300
