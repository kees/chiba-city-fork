#!/bin/bash
# SPDX-License-Identifier: Apache-2.0
# Set up Whisper (OpenAI, MIT) for CPU in a project-local Python 3.12
# environment, cache/whisper-venv. tools/voxcpm_voices.py uses it to
# audition candidate voices: it keeps the take Whisper hears most
# exactly. Debian ships only Python 3.14, which Whisper's dependencies do
# not support yet, so uv provides 3.12.
set -euo pipefail
cd "$(dirname "$0")/.."
cache=$PWD/cache
if [ ! -x "$cache/uv-venv/bin/uv" ]; then
	python3 -m venv "$cache/uv-venv"
	"$cache/uv-venv/bin/pip" install --quiet uv
fi
uv=$cache/uv-venv/bin/uv
export UV_PYTHON_INSTALL_DIR=$cache/uv-python
[ -x "$cache/whisper-venv/bin/python" ] || "$uv" venv --quiet --python 3.12 "$cache/whisper-venv"
"$uv" pip install --quiet --python "$cache/whisper-venv/bin/python" \
	--index-url https://download.pytorch.org/whl/cpu torch
"$uv" pip install --quiet --python "$cache/whisper-venv/bin/python" openai-whisper numpy
# Forced alignment of each line's own text, for sentence pauses
# (tools/voxcpm_voices.py loads facebook/wav2vec2-base-960h on first use).
"$uv" pip install --quiet --python "$cache/whisper-venv/bin/python" transformers
"$cache/whisper-venv/bin/python" -c "import whisper, numpy; print('whisper ok')"
