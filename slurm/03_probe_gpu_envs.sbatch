#!/bin/bash
#SBATCH --job-name=probe_envs
#SBATCH --output=logs/%x-%j.out
#SBATCH --error=logs/%x-%j.err
#SBATCH --partition=all
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=2
#SBATCH --mem=16G
#SBATCH --time=00:30:00

set -euo pipefail

cd "${SLURM_SUBMIT_DIR}"
echo "Node: $(hostname)"
nvidia-smi || true

if ! command -v conda >/dev/null 2>&1; then
  if [[ -f "$HOME/anaconda3/etc/profile.d/conda.sh" ]]; then
    # shellcheck disable=SC1091
    source "$HOME/anaconda3/etc/profile.d/conda.sh"
  elif [[ -f "$HOME/miniconda3/etc/profile.d/conda.sh" ]]; then
    # shellcheck disable=SC1091
    source "$HOME/miniconda3/etc/profile.d/conda.sh"
  fi
fi

if command -v conda >/dev/null 2>&1; then
  mapfile -t envs < <(conda env list | awk 'NF && $1 !~ /^#/ {print $1}')
else
  envs=("base")
fi

for env_name in "${envs[@]}"; do
  echo "=== conda env: ${env_name} ==="
  conda run -n "$env_name" python --version || true
  for mod in torch transformers flash_attn tokenizers; do
    printf "%s: " "$mod"
    timeout 90s conda run -n "$env_name" python -c "import ${mod} as m; print(getattr(m, '__version__', 'ok'))" 2>&1 || echo "MISSING_OR_TIMEOUT"
  done
  timeout 90s conda run -n "$env_name" python - <<'PY' || true
try:
    import torch
    print("cuda_available:", torch.cuda.is_available())
    print("cuda_version:", torch.version.cuda)
    print("device_count:", torch.cuda.device_count())
    if torch.cuda.is_available():
        print("device0:", torch.cuda.get_device_name(0))
except Exception as exc:
    print("torch_cuda_probe_error:", repr(exc))
PY
done
