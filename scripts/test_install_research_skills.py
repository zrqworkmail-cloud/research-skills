"""Exercise the real installer CLI in temporary directories, never in a user's home."""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


class InstallerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        self.repo = base / "test repo"
        self.target = base / "skills copy"
        self.cli = self.repo / "scripts/install-research-skills.py"
        self.cli.parent.mkdir(parents=True)
        shutil.copyfile(Path(__file__).with_name(self.cli.name), self.cli)
        for name in ("alpha", "zeta"):
            path = self.repo / "skills" / name
            (path / "refs").mkdir(parents=True)
            (path / "SKILL.md").write_text(name, encoding="utf-8")
            (path / "refs/example.dat").write_bytes(b"abcd")
        (self.repo / "skills" / "metadata-only").mkdir()

    def invoke(self, *flags, expected=0):
        result = subprocess.run(
            [sys.executable, "-B", str(self.cli), "--target", str(self.target), *flags],
            capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        return result

    def test_preview_makes_no_directories(self):
        self.assertEqual(self.invoke("--copy", "--dry-run").stdout.count("would copy"), 2)
        self.assertFalse(self.target.exists())
        existing = self.target / "zeta" / "preserve.txt"
        existing.parent.mkdir(parents=True)
        existing.write_bytes(b"unchanged")
        preview = self.invoke("--copy", "--dry-run", "--force")
        self.assertIn("would replace (--force) and copy", preview.stdout)
        self.assertEqual(existing.read_bytes(), b"unchanged")
        self.assertFalse((self.target / "alpha").exists())

    def test_copy_is_idempotent_and_does_not_rewrite_files(self):
        self.invoke("--copy")
        f = self.target / "alpha/refs/example.dat"
        os.utime(f, (1000000000, 1000000000))
        before = f.stat().st_mtime_ns
        self.assertEqual(self.invoke("--copy").stdout.count("ok (copied)"), 2)
        self.assertEqual(f.stat().st_mtime_ns, before)
        self.assertFalse((self.target / "metadata-only").exists())

    def test_copy_detects_changed_bytes_even_if_stat_matches(self):
        self.invoke("--copy")
        dst = self.target / "zeta/refs/example.dat"
        dst.write_bytes(b"dcba")
        shutil.copystat(self.repo / "skills/zeta/refs/example.dat", dst)
        self.invoke("--copy", expected=1)
        self.assertEqual(dst.read_bytes(), b"dcba")

    def test_conflict_in_later_target_blocks_whole_plan(self):
        f = self.target / "zeta/keep.txt"
        f.parent.mkdir(parents=True)
        f.write_bytes(b"keep")
        for options in (("--copy", "--dry-run"), ("--copy",), ()):
            run = self.invoke(*options, expected=1)
            self.assertIn("target already exists", run.stderr)
            self.assertFalse((self.target / "alpha").exists())
            self.assertEqual(f.read_bytes(), b"keep")

    def test_extra_and_missing_entries_are_not_identical(self):
        self.invoke("--copy")
        extra = self.target / "alpha/extra"
        extra.mkdir()
        self.invoke("--copy", expected=1)
        extra.rmdir()
        (self.target / "alpha/refs/example.dat").unlink()
        self.invoke("--copy", expected=1)

    def test_link_or_windows_fallback_is_idempotent(self):
        self.invoke()
        self.assertEqual(self.invoke().stdout.count("ok ("), 2)
        if os.name != "nt":
            self.assertTrue((self.target / "alpha").is_symlink())

    def test_preview_rejects_source_as_destination(self):
        self.target = self.repo / "skills"
        self.assertIn("outside the source", self.invoke("--dry-run", expected=1).stderr)


if __name__ == "__main__":
    unittest.main()
