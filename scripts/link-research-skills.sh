#!/usr/bin/env bash
set -euo pipefail

repo_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
skills_dir="${1:-$HOME/.agents/skills}"

names=(
  dl-architecture-audit
  experiment-monitoring
  gemini-research-figure
  gpt-research-figure
  long-running-experiments
  ltsf-research
  paper-reading
  research-experiment-design
  research-model-implementation
  research-ppt
  research-progress-report
  research-result-audit
  research-router
)

for name in "${names[@]}"; do
  source_dir="$repo_dir/skills/$name"
  target="$skills_dir/$name"
  if [[ ! -f "$source_dir/SKILL.md" ]]; then
    printf '找不到技能文件 %s\n' "$source_dir/SKILL.md" >&2
    exit 1
  fi
  if [[ -e "$target" || -L "$target" ]]; then
    if [[ ! -L "$target" || "$(readlink -- "$target")" != "$source_dir" ]]; then
      printf '已有技能 %s，请先核对并保留旧版本。\n' "$target" >&2
      exit 1
    fi
  fi
done

mkdir -p -- "$skills_dir"
for name in "${names[@]}"; do
  source_dir="$repo_dir/skills/$name"
  target="$skills_dir/$name"
  if [[ ! -L "$target" ]]; then
    ln -s -- "$source_dir" "$target"
  fi
  printf '%s -> %s\n' "$target" "$source_dir"
done
