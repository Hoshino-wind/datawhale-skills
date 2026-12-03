#!/usr/bin/env bash
# 把 shared/ 里的公共文件拷进三个 Skill 的 references/
# 用法（macOS / Linux / Git Bash）：bash sync-shared.sh
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
for s in datawhale-learning-navigation datawhale-community-events datawhale-contribution; do
  mkdir -p "$ROOT/$s/references"
  cp "$ROOT"/shared/*.md "$ROOT/$s/references/"
  echo "已同步到 $s"
done
