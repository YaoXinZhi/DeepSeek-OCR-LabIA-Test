#!/bin/bash
#SBATCH --job-name=ds_ocr_full
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
#SBATCH --partition=pcie
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=8
#SBATCH --mem=64G
#SBATCH --time=48:00:00

set -euo pipefail

cd "${SLURM_SUBMIT_DIR}"
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate "${OCR_CONDA_ENV:-deepseek-ocr-tables}"

mkdir -p logs outputs/manifests outputs/tables
nvidia-smi || true

bash scripts/run_full_pipeline.sh
