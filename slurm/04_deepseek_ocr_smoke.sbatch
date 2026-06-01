#!/bin/bash
#SBATCH --job-name=ds_ocr_smoke
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
#SBATCH --partition=all
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=48G
#SBATCH --time=02:00:00

set -euo pipefail

cd "${SLURM_SUBMIT_DIR}"
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate "${OCR_CONDA_ENV:-deepseek-ocr-tables}"

export HF_HOME="${SLURM_SUBMIT_DIR}/models/hf_cache"
export TRANSFORMERS_CACHE="${HF_HOME}/transformers"
export HF_ENDPOINT="${HF_ENDPOINT:-https://huggingface.co}"

mkdir -p logs outputs/manifests outputs/ocr
nvidia-smi || true

python scripts/deepseek_ocr_images.py \
  --manifest outputs/manifests/images.tsv \
  --output-root outputs/ocr_smoke \
  --ocr-manifest outputs/manifests/ocr_smoke.tsv \
  --max-pages "${OCR_SMOKE_PAGES:-2}" \
  --overwrite \
  --attn-implementation eager \
  --torch-dtype bfloat16 \
  --eval-mode \
  --max-new-tokens "${OCR_MAX_NEW_TOKENS:-4096}"
