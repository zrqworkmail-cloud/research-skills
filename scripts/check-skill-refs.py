#!/usr/bin/env python3
"""Verify skill references, single-point external bindings, and symlinks."""

from __future__ import annotations

import argparse
import re
import sys
from collections import defaultdict
from pathlib import Path

BACKTICK_RE = re.compile(r"`([^`]+)`")
SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{2,}$")
ROUTING_SEG_RE = re.compile(
    r"(?:→|调用|转交给?|加载|交给|联动|渲染技能)\s*`([a-z0-9][a-z0-9_-]{2,})`"
    r"(?:\s*/\s*`([a-z0-9][a-z0-9_-]{2,})`)*"
)
NON_SKILL_SLUGS = {
    "tfb-native",
    "tfb-rolling",
    "warmup-cosine",
    "dry-run",
    "drop_last",
    "weight_decay",
    "num_layers",
    "d_model",
    "d_state",
    "d_conv",
    "e_layers",
    "batch_size",
    "seq_len",
    "pred_len",
    "best_epoch",
    "val_diagnostics",
    "metrics",
    "legacy",
}


def parse_skill_name(skill_md: Path) -> str:
    text = skill_md.read_text(encoding="utf-8", errors="ignore")
    if text.startswith("---"):
        parts = text.split("---", 2)
        if len(parts) >= 3:
            for line in parts[1].splitlines():
                m = re.match(r"^\s*name:\s*['\"]?([^'\"\s]+)['\"]?\s*$", line)
                if m:
                    return m.group(1)
    return skill_md.parent.name


def scan_skill_glob(base: Path, pattern: str) -> dict[str, Path]:
    found: dict[str, Path] = {}
    if not base.exists():
        return found
    for skill_md in sorted(base.glob(pattern)):
        if skill_md.is_file():
            found[parse_skill_name(skill_md)] = skill_md.parent
    return found


def discover_skills(repo_dir: Path, home: Path) -> tuple[dict[str, Path], dict[str, Path], dict[str, Path]]:
    repo_skills = scan_skill_glob(repo_dir / "skills", "*/SKILL.md")

    active: dict[str, Path] = {}
    for base, pattern in [
        (home / ".agents" / "skills", "*/SKILL.md"),
        (home / ".codex" / "skills", "*/SKILL.md"),
        (home / ".gemini" / "antigravity" / "builtin" / "skills", "*/SKILL.md"),
        (home / ".gemini" / "config" / "plugins", "*/skills/*/SKILL.md"),
    ]:
        active.update(scan_skill_glob(base, pattern))

    disabled: dict[str, Path] = {}
    for base, pattern in [
        (home / ".agents" / "skills-disabled", "*/SKILL.md"),
        (home / ".gemini" / "config" / "plugins", "*/skills-disabled/*/SKILL.md"),
    ]:
        disabled.update(scan_skill_glob(base, pattern))

    return repo_skills, active, disabled


def extract_skill_refs(md_path: Path, known_skills: set[str]) -> list[tuple[int, str]]:
    refs: list[tuple[int, str]] = []
    lines = md_path.read_text(encoding="utf-8").splitlines()
    in_frontmatter = len(lines) > 0 and lines[0].strip() == "---"
    in_fence = False

    for idx, line in enumerate(lines, start=1):
        stripped = line.strip()
        if idx == 1 and in_frontmatter:
            continue
        if in_frontmatter:
            if stripped == "---":
                in_frontmatter = False
            continue
        if stripped.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue

        line_hits: set[str] = set()
        for token in BACKTICK_RE.findall(line):
            if token in known_skills:
                line_hits.add(token)

        for match in ROUTING_SEG_RE.finditer(line):
            seg = match.group(0)
            for token in BACKTICK_RE.findall(seg):
                if SLUG_RE.match(token) and token not in NON_SKILL_SLUGS:
                    line_hits.add(token)

        for token in sorted(line_hits):
            refs.append((idx, token))
    return refs


def check_installer_script(repo_dir: Path, repo_skills: dict[str, Path]) -> list[str]:
    errors: list[str] = []
    script = repo_dir / "scripts" / "link-research-skills.sh"
    if not script.exists():
        return [f"missing installer script: {script}"]
    content = script.read_text(encoding="utf-8")
    m = re.search(r"names=\((.*?)\)", content, re.S)
    if not m:
        return [f"could not parse names=(...) in {script}"]
    listed = set(m.group(1).split())
    actual = set(repo_skills.keys())
    for missing in sorted(actual - listed):
        errors.append(f"repo skill `{missing}` missing from scripts/link-research-skills.sh")
    for extra in sorted(listed - actual):
        errors.append(f"scripts/link-research-skills.sh lists non-existent skill `{extra}`")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description="Check research-skills references and bindings.")
    parser.add_argument(
        "--no-symlink-check",
        action="store_true",
        help="Skip checking ~/.agents/skills symlinks (useful in fresh CI clones).",
    )
    args = parser.parse_args()

    repo_dir = Path(__file__).resolve().parent.parent
    home = Path.home()
    repo_skills, active, disabled = discover_skills(repo_dir, home)
    effective_active = dict(active)
    if args.no_symlink_check:
        effective_active.update(repo_skills)

    known_skills = set(effective_active) | set(disabled) | set(repo_skills)
    errors: list[str] = []

    # 1. Installer & symlink sync
    errors.extend(check_installer_script(repo_dir, repo_skills))
    if not args.no_symlink_check:
        skills_root = home / ".agents" / "skills"
        for name, src in sorted(repo_skills.items()):
            link = skills_root / name
            if not link.exists():
                errors.append(f"repo skill `{name}` is not linked at {link}")
            elif link.resolve() != src.resolve():
                errors.append(f"symlink mismatch for `{name}`: {link} -> {link.resolve()} (expected {src.resolve()})")

    # 2. Scan all skill markdown files
    external_usage: dict[str, set[Path]] = defaultdict(set)
    md_files = sorted((repo_dir / "skills").rglob("*.md"))
    total_refs = 0

    for md_path in md_files:
        rel = md_path.relative_to(repo_dir)
        for lineno, ref in extract_skill_refs(md_path, known_skills):
            total_refs += 1
            if ref not in effective_active:
                if ref in disabled:
                    errors.append(
                        f"BROKEN REF {rel}:{lineno} -> `{ref}` is DISABLED ({disabled[ref]})"
                    )
                else:
                    errors.append(
                        f"BROKEN REF {rel}:{lineno} -> `{ref}` NOT FOUND in active skills"
                    )
            if ref not in repo_skills:
                external_usage[ref].add(rel)

    # 3. Single-point binding check for external skills
    for ext_skill, files in sorted(external_usage.items()):
        if len(files) > 1:
            file_list = ", ".join(str(p) for p in sorted(files))
            errors.append(
                f"DUPLICATE EXTERNAL BINDING `{ext_skill}` appears in {len(files)} files: {file_list}"
            )

    print(f"Scanned {len(md_files)} markdown files ({total_refs} skill refs across {len(repo_skills)} repo skills).")
    print(f"Active skills discovered: {len(effective_active)} | Disabled skills discovered: {len(disabled)}")
    print("External single-point bindings:")
    for ext_skill, files in sorted(external_usage.items()):
        only_file = ", ".join(str(p) for p in sorted(files))
        status = "OK" if ext_skill in effective_active and len(files) == 1 else "FAIL"
        print(f"  [{status}] {ext_skill} -> {only_file}")

    if errors:
        print("\nFAILURES:")
        for err in errors:
            print(f"  - {err}")
        return 1

    print("\nPASS: All skill references active, external bindings single-point, symlinks synced.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
