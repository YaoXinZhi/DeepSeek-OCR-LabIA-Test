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

for py in \
  /mnt/beegfs/home/yao/anaconda3/envs/xzyao/bin/python \
  /mnt/beegfs/home/yao/anaconda3/envs/unsloth_env/bin/python \
  /mnt/beegfs/home/yao/anaconda3/envs/unsloth_env_bk/bin/python \
  /mnt/beegfs/home/yao/anaconda3/bin/python
do
  [ -x "$py" ] || continue
  echo "=== $py ==="
  "$py" --version || true
  for mod in torch transformers flash_attn tokenizers; do
    printf "%s: " "$mod"
    timeout 90s "$py" -c "import ${mod} as m; print(getattr(m, '__version__', 'ok'))" 2>&1 || echo "MISSING_OR_TIMEOUT"
  done
  timeout 90s "$py" - <<'PY' || true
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
