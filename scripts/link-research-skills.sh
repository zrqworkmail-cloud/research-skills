#!/usr/bin/env bash
set -euo pipefail

repo_dir="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd -P)"
skills_dir="${1:-$HOME/.agents/skills}"

sources=(
  "$repo_dir/skills/research-progress-report"
  "$repo_dir/skills/research-ppt"
)
names=(research-progress-report research-ppt)

for index in "${!names[@]}"; do
  source_dir="${sources[index]}"
  target="$skills_dir/${names[index]}"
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
for index in "${!names[@]}"; do
  target="$skills_dir/${names[index]}"
  if [[ ! -L "$target" ]]; then
    ln -s -- "${sources[index]}" "$target"
  fi
  printf '%s -> %s\n' "$target" "${sources[index]}"
done
