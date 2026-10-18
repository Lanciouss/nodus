#!/bin/sh
set -eu

project_dir=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
output_dir=${1:-/tmp/power-control-web-export}
mkdir -p "$project_dir/public"
cp "$project_dir/assets/images/power-control-icon.png" "$project_dir/public/power-control-icon.png"
cd "$project_dir"
npx expo export --platform web --output-dir "$output_dir"
