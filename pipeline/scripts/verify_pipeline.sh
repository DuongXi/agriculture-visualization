#!/usr/bin/env bash
set -euo pipefail
export COMPOSE_PROFILES=streaming
script_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
bash "$script_dir/stack.sh" config --quiet
bash "$script_dir/stack.sh" up -d --build --wait --wait-timeout 300
bash "$script_dir/stack.sh" run --rm --use-aliases pipeline-check
bash "$script_dir/stack.sh" restart streaming
bash "$script_dir/stack.sh" up -d --wait --wait-timeout 180 streaming
bash "$script_dir/stack.sh" run --rm --use-aliases pipeline-check python -m e2e.streaming --replay-only
