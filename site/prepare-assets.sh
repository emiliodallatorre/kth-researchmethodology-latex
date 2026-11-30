#!/usr/bin/env bash
# Copies the report figures, the showcase videos and, optionally, compiled
# PDFs into the Jekyll source before the build. The copies are not committed.
# Usage: site/prepare-assets.sh [pdf-directory]
set -euo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
site="$root/site"
pdfs="${1:-}"

rm -rf "$site/figures" "$site/videos" "$site/documents"
mkdir -p "$site/figures" "$site/videos" "$site/documents"

cp "$root"/simulator/results/report-figures/*.png "$site/figures/"

for video in "$root"/simulator/results/showcase/*.mp4 \
  "$root"/simulator/results/showcase-harsh/comparison-multiple40-n20-seed0-station20.mp4; do
  if [ ! -f "$video" ]; then
    echo "error: $video is missing" >&2
    exit 1
  fi
  if head -c 100 "$video" | grep -q "git-lfs"; then
    echo "warning: $(basename "$video") is a Git LFS pointer; run git lfs pull" >&2
  else
    cp "$video" "$site/videos/"
  fi
done

if [ -n "$pdfs" ]; then
  cp "$pdfs"/*.pdf "$site/documents/"
fi
