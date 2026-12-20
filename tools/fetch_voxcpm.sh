#!/bin/bash
# SPDX-License-Identifier: Apache-2.0
# Set up VoxCPM2 (OpenBMB, Apache-2.0 code and weights) for CPU inference
# in a project-local Python 3.12 environment, cache/voxcpm-venv, with
# CPU-only PyTorch. The model weights download on first use into
# cache/hf (HF_HOME). Used by tools/voxcpm_voices.py. Debian ships only
# Python 3.14, which VoxCPM does not support yet, so uv provides 3.12.
set -euo pipefail
cd "$(dirname "$0")/.."
cache=$PWD/cache
if [ ! -x "$cache/uv-venv/bin/uv" ]; then
	python3 -m venv "$cache/uv-venv"
	"$cache/uv-venv/bin/pip" install --quiet uv
fi
uv=$cache/uv-venv/bin/uv
export UV_PYTHON_INSTALL_DIR=$cache/uv-python
[ -x "$cache/voxcpm-venv/bin/python" ] || "$uv" venv --quiet --python 3.12 "$cache/voxcpm-venv"
# Pinned: newer PyTorch dropped torch.jit.script, which VoxCPM's audio
# codec still uses; torchaudio and torchcodec must match the torch version.
"$uv" pip install --quiet --python "$cache/voxcpm-venv/bin/python" \
	--index-url https://download.pytorch.org/whl/cpu \
	torch==2.8.0 torchaudio==2.8.0
"$uv" pip install --quiet --python "$cache/voxcpm-venv/bin/python" \
	voxcpm==2.0.3 soundfile torchcodec==0.7.0 \
	--override <(printf 'torch==2.8.0\ntorchaudio==2.8.0\n')
"$cache/voxcpm-venv/bin/python" -c "import voxcpm, torch; print('voxcpm ok, torch', torch.__version__)"
