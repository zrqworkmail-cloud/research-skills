#!/usr/bin/env python3
"""Cross-platform installer for research-skills (Linux / macOS / WSL / Windows).

Links (or copies with --copy / Windows fallback) every skill under `skills/` into
`~/.agents/skills` (or a custom `--target` directory). Safe & idempotent: never
overwrites an existing unrelated skill directory unless `--force` is passed.
"""

from __future__ import annotations

import argparse
import filecmp
import os
import shutil
import sys
from pathlib import Path


def discover_repo_skills(repo_dir: Path) -> list[Path]:
    skills_root = repo_dir / "skills"
    return sorted(p for p in skills_root.iterdir() if p.is_dir() and (p / "SKILL.md").is_file())


def identical_copy(src: Path, dst: Path) -> bool:
    """Compare names and bytes; never count an extra, missing or linked entry as a copy."""
    if src.is_symlink() or dst.is_symlink():
        return False
    if src.is_file():
        return dst.is_file() and filecmp.cmp(src, dst, shallow=False)
    if not src.is_dir() or not dst.is_dir():
        return False
    names = {p.name for p in src.iterdir()}
    return names == {p.name for p in dst.iterdir()} and all(
        identical_copy(src / name, dst / name) for name in names
    )


def preflight(src: Path, dst: Path, *, copy_mode: bool, force: bool) -> str | None:
    """A message means no action is needed; None means install after all checks pass."""
    if not (dst.exists() or dst.is_symlink()):
        return None
    if dst.is_symlink() and dst.resolve() == src.resolve():
        return f"ok (linked)  {dst} -> {src}"
    if (copy_mode or os.name == "nt") and identical_copy(src, dst):
        return f"ok (copied)  {dst} <- {src}"
    if not force:
        raise FileExistsError(
            f"target already exists and differs: {dst} (inspect first or pass --force)"
        )
    return None


def install_skill(src: Path, dst: Path, *, copy_mode: bool, force: bool) -> str:
    # Recheck pending targets immediately before writing, not only during batch planning.
    ready = preflight(src, dst, copy_mode=copy_mode, force=force)
    if ready is not None:
        return ready
    if force and (dst.exists() or dst.is_symlink()):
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
    parser.add_argument(
        "--dry-run", action="store_true", help="Check all targets and preview without writing."
    )
    args = parser.parse_args()

    repo_dir = Path(__file__).resolve().parent.parent
    target_dir = Path(args.target).expanduser().resolve()
    skills = discover_repo_skills(repo_dir)
    if not skills:
        print(f"No skills found under {repo_dir / 'skills'}", file=sys.stderr)
        return 1

    source_root = (repo_dir / "skills").resolve()
    if target_dir == source_root or source_root in target_dir.parents:
        print("ERROR: choose a target outside the source skills directory", file=sys.stderr)
        return 1

    try:
        if target_dir.exists() and not target_dir.is_dir():
            raise NotADirectoryError(f"target is not a directory: {target_dir}")
        plan = []
        for src in skills:
            dst = target_dir / src.name
            ready = preflight(src, dst, copy_mode=args.copy, force=args.force)
            plan.append((src, dst, ready))
        if not args.dry_run:
            target_dir.mkdir(parents=True, exist_ok=True)
        for src, dst, ready in plan:
            if ready is not None:
                print(ready)
            elif args.dry_run:
                operation = "copy" if args.copy else "link (copy on Windows if needed)"
                if dst.exists() or dst.is_symlink():
                    operation = f"replace (--force) and {operation}"
                print(f"would {operation}: {src} -> {dst}")
            else:
                print(install_skill(src, dst, copy_mode=args.copy, force=args.force))
    except OSError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
