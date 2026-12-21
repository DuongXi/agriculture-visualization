#!/usr/bin/env bash
set -euo pipefail
repository_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
deploy_dir="$repository_dir/deploy"
pipeline_env="${PIPELINE_ENV_FILE:-$deploy_dir/.env}"
if [[ ! -f "$pipeline_env" ]]; then
  if [[ -n "${PIPELINE_ENV_FILE:-}" ]]; then
    echo "Configured PIPELINE_ENV_FILE does not exist: $pipeline_env" >&2
    exit 1
  fi
  pipeline_env="$deploy_dir/.env.example"
fi
exec docker compose --env-file "$pipeline_env" -f "$deploy_dir/compose.yaml" "$@"
