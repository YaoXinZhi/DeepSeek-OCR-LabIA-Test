#!/bin/bash
#SBATCH --job-name=ds_ocr_charts
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
#SBATCH --partition=pcie
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=4
#SBATCH --mem=48G
#SBATCH --time=08:00:00

set -euo pipefail

cd "${SLURM_SUBMIT_DIR}"
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate "${OCR_CONDA_ENV:-deepseek-ocr-tables}"

export HF_HOME="${SLURM_SUBMIT_DIR}/models/hf_cache"
export TRANSFORMERS_CACHE="${HF_HOME}/transformers"
export HF_ENDPOINT="${HF_ENDPOINT:-https://huggingface.co}"

mkdir -p logs outputs/manifests outputs/chart_ocr outputs/chart_tables
nvidia-smi || true

python scripts/images_to_manifest.py \
  --input-root "${CHART_IMAGE_ROOT:-examples/chart_images}" \
  --manifest outputs/manifests/chart_images.tsv \
  --source-label "${CHART_SOURCE_LABEL:-chart_examples}"

ocr_args=(
  scripts/deepseek_ocr_images.py
  --manifest outputs/manifests/chart_images.tsv
  --output-root outputs/chart_ocr
  --ocr-manifest outputs/manifests/chart_ocr.tsv
  --prompt-mode chart
  --attn-implementation eager
  --torch-dtype bfloat16
  --eval-mode
  --max-new-tokens "${OCR_MAX_NEW_TOKENS:-4096}"
)
if [[ "${CHART_OCR_OVERWRITE:-0}" == "1" ]]; then
  ocr_args+=(--overwrite)
fi
python "${ocr_args[@]}"

python scripts/extract_tables_to_tsv.py \
  --ocr-manifest outputs/manifests/chart_ocr.tsv \
  --output-root outputs/chart_tables
