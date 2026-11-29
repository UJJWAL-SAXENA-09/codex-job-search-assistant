"""Compiler launch failures should produce a normal CLI error."""

from contextlib import redirect_stderr
import importlib.util
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("compile_latex", ROOT / "tools" / "compile_latex.py")
compile_latex = importlib.util.module_from_spec(spec)
spec.loader.exec_module(compile_latex)


class CompilerLaunchTests(unittest.TestCase):
    def assert_launch_failure(self, error):
        with tempfile.TemporaryDirectory() as folder:
            tex = Path(folder) / "example.tex"
            tex.write_text("\\documentclass{article}\n", encoding="utf-8")
            stderr = io.StringIO()
            with patch.object(sys, "argv", ["compile_latex.py", str(tex), "--engine", "lualatex"]), patch.object(
                compile_latex.shutil, "which", return_value="/tools/lualatex"
            ), patch.object(compile_latex.subprocess, "run", side_effect=error), redirect_stderr(stderr):
                code = compile_latex.main()
        self.assertEqual(code, 3)
        self.assertIn("could not start lualatex", stderr.getvalue())
        self.assertNotIn("Traceback", stderr.getvalue())

    def test_a_nonexecutable_engine_is_reported(self):
        self.assert_launch_failure(PermissionError("not executable"))

    def test_an_engine_removed_after_detection_is_reported(self):
        self.assert_launch_failure(FileNotFoundError("engine disappeared"))

    @unittest.skipIf(os.name == "nt", "POSIX invalid executable fixture")
    def test_cli_reports_a_broken_engine_without_a_traceback(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            tex = root / "example.tex"
            tex.write_text("\\documentclass{article}\n", encoding="utf-8")
            engine = root / "lualatex"
            engine.write_text("invalid executable format\n", encoding="utf-8")
            engine.chmod(0o755)
            result = subprocess.run(
                [sys.executable, str(ROOT / "tools" / "compile_latex.py"), str(tex), "--engine", "lualatex"],
                env={**os.environ, "PATH": folder},
                capture_output=True,
                text=True,
                check=False,
            )
        self.assertEqual(result.returncode, 3)
        self.assertIn("could not start lualatex", result.stderr)
        self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
