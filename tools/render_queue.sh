#!/bin/bash
# SPDX-License-Identifier: Apache-2.0
# The render queue: run a command once no other queued command is running.
# Usage: tools/render_queue.sh COMMAND [ARGS...]
#
# A Cycles render already uses every thread on the machine, so two at once
# only fight, and capping each to a share of the threads leaves the last
# one clamped once the others finish. Every Blender call in the pipeline
# goes through here instead: renders run one after another at full width,
# in the order they arrive, whatever make's -j.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
mkdir -p "$root/build"
exec flock "$root/build/blender.lock" "$@"
