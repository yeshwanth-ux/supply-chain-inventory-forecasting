#!/bin/sh
set -eu

input_dir="${SUPPLY_CHAIN_INPUT_DIR:-/app/data/synthetic}"
output_dir="${SUPPLY_CHAIN_OUTPUT_DIR:-/app/data/processed/docker/etl}"
staging_dir="${SUPPLY_CHAIN_STAGING_DIR:-/app/data/processed/docker/staging}"

if [ ! -d "$input_dir" ]; then
    echo "Input directory does not exist: $input_dir" >&2
    exit 1
fi

mkdir -p "$output_dir" "$staging_dir" /app/reports

exec "$@"
