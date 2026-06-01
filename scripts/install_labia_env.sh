#!/usr/bin/env bash
set -euo pipefail

ENV_NAME="${1:-deepseek-ocr-tables}"
PYTHON_VERSION="${2:-3.12.9}"

if ! command -v conda >/dev/null 2>&1; then
  if [[ -f "$HOME/anaconda3/etc/profile.d/conda.sh" ]]; then
    # shellcheck disable=SC1091
    source "$HOME/anaconda3/etc/profile.d/conda.sh"
  elif [[ -f "$HOME/miniconda3/etc/profile.d/conda.sh" ]]; then
    # shellcheck disable=SC1091
    source "$HOME/miniconda3/etc/profile.d/conda.sh"
  else
    echo "conda was not found on this host." >&2
    exit 1
  fi
fi

if conda info --envs | awk '{print $1}' | grep -qx "$ENV_NAME"; then
  echo "Conda env already exists: $ENV_NAME"
else
  conda create -y -n "$ENV_NAME" "python=$PYTHON_VERSION"
fi

conda activate "$ENV_NAME"
python -m pip install --upgrade pip setuptools wheel packaging ninja

# DeepSeek-OCR official Transformers route uses CUDA 11.8 + torch 2.6.0.
python -m pip install \
  torch==2.6.0 torchvision==0.21.0 torchaudio==2.6.0 \
  --index-url https://download.pytorch.org/whl/cu118

python -m pip install -r requirements.deepseek-ocr.txt --no-build-isolation

python - <<'PY'
import sys
import torch
import transformers

print("python", sys.version)
print("torch", torch.__version__)
print("cuda available", torch.cuda.is_available())
print("transformers", transformers.__version__)
PY

cat > activate_env.sh <<EOF
source "\$(conda info --base)/etc/profile.d/conda.sh"
conda activate "$ENV_NAME"
EOF
chmod +x activate_env.sh

echo "Environment ready: $ENV_NAME"
echo "Activate with: source activate_env.sh"
