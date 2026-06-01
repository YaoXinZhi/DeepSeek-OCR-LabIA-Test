#!/bin/bash
#SBATCH --job-name=ds_ocr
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
conda activate "${OCR_CONDA_ENV:-unsloth_env}"

export HF_HOME="${SLURM_SUBMIT_DIR}/models/hf_cache"
export TRANSFORMERS_CACHE="${HF_HOME}/transformers"
export HF_ENDPOINT="${HF_ENDPOINT:-https://huggingface.co}"

mkdir -p logs outputs/manifests
nvidia-smi || true

python scripts/deepseek_ocr_images.py \
  --manifest outputs/manifests/images.tsv \
  --output-root outputs/ocr \
  --ocr-manifest outputs/manifests/ocr.tsv \
  --attn-implementation eager \
  --torch-dtype bfloat16
