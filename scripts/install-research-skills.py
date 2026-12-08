#!/usr/bin/env python3
"""Cross-platform installer for research-skills (Linux / macOS / WSL / Windows).

Links (or copies with --copy / Windows fallback) every skill under `skills/` into
`~/.agents/skills` (or a custom `--target` directory). Safe & idempotent: never
overwrites an existing unrelated skill directory unless `--force` is passed.
"""

from __future__ import annotations

import argparse
import os
import shutil
import sys
from pathlib import Path


def discover_repo_skills(repo_dir: Path) -> list[Path]:
    skills_root = repo_dir / "skills"
    return sorted(p for p in skills_root.iterdir() if p.is_dir() and (p / "SKILL.md").is_file())


def install_skill(src: Path, dst: Path, *, copy_mode: bool, force: bool) -> str:
    if dst.exists() or dst.is_symlink():
        if dst.is_symlink() and dst.resolve() == src.resolve():
            return f"ok (linked)  {dst} -> {src}"
        if not force:
            raise FileExistsError(
                f"target already exists and differs: {dst} (inspect first or pass --force)"
            )
        if dst.is_symlink() or dst.is_file():
            dst.unlink()
        else:
            shutil.rmtree(dst)

    if not copy_mode:
        try:
            dst.symlink_to(src, target_is_directory=True)
            return f"linked       {dst} -> {src}"
        except OSError:
            if os.name != "nt":
                raise
            # Windows without Developer Mode / symlink privilege: fall back to copy.

    shutil.copytree(src, dst)
    return f"copied       {dst} <- {src}"


def main() -> int:
    parser = argparse.ArgumentParser(description="Install research-skills into an agent skills directory.")
    parser.add_argument(
        "--target",
        default=str(Path.home() / ".agents" / "skills"),
        help="Target skills directory (default: ~/.agents/skills).",
    )
    parser.add_argument(
        "--copy",
        action="store_true",
        help="Copy skill directories instead of creating symlinks (useful on restricted Windows).",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite existing differing target directories.",
    )
    args = parser.parse_args()

    repo_dir = Path(__file__).resolve().parent.parent
    target_dir = Path(args.target).expanduser().resolve()
    skills = discover_repo_skills(repo_dir)
    if not skills:
        print(f"No skills found under {repo_dir / 'skills'}", file=sys.stderr)
        return 1

    target_dir.mkdir(parents=True, exist_ok=True)
    for src in skills:
        dst = target_dir / src.name
        try:
            msg = install_skill(src, dst, copy_mode=args.copy, force=args.force)
        except FileExistsError as exc:
            print(f"ERROR: {exc}", file=sys.stderr)
            return 1
        print(msg)
    return 0


if __name__ == "__main__":
    sys.exit(main())
