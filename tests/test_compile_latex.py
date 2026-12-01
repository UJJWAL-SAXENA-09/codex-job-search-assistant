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


class CompilePassTests(unittest.TestCase):
    def test_nonpositive_pass_counts_are_rejected_before_engine_detection(self):
        for passes in ("0", "-1"):
            with self.subTest(passes=passes), patch.object(
                sys, "argv", ["compile_latex.py", "example.tex", "--passes", passes]
            ), patch.object(compile_latex, "choose_engine") as choose, redirect_stderr(io.StringIO()):
                with self.assertRaises(SystemExit) as raised:
                    compile_latex.main()
                self.assertEqual(raised.exception.code, 2)
                choose.assert_not_called()

    def test_cli_reports_invalid_pass_counts_as_argument_errors(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "tools" / "compile_latex.py"), "example.tex", "--passes", "0"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("--passes must be a positive integer", result.stderr)


class OutputDirectoryTests(unittest.TestCase):
    def test_output_paths_blocked_by_a_file_are_reported_before_launch(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            tex = root / "example.tex"
            tex.write_text("\\documentclass{article}\n", encoding="utf-8")
            occupied = root / "occupied"
            occupied.write_text("keep this file", encoding="utf-8")
            for output in (occupied, occupied / "child"):
                with self.subTest(output=output):
                    stderr = io.StringIO()
                    with patch.object(sys, "argv", ["compile_latex.py", str(tex), "-o", str(output)]), patch.object(
                        compile_latex, "choose_engine", return_value="lualatex"
                    ), patch.object(compile_latex.subprocess, "run") as launch, redirect_stderr(stderr):
                        code = compile_latex.main()
                    self.assertEqual(code, 2)
                    self.assertIn("could not create output directory", stderr.getvalue())
                    launch.assert_not_called()
            self.assertEqual(occupied.read_text(encoding="utf-8"), "keep this file")

    @unittest.skipIf(os.name == "nt", "POSIX executable fixture")
    def test_cli_reports_an_occupied_output_path_without_a_traceback(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            tex = root / "example.tex"
            tex.write_text("\\documentclass{article}\n", encoding="utf-8")
            output = root / "occupied"
            output.write_text("keep this file", encoding="utf-8")
            engine = root / "lualatex"
            engine.write_text("invalid executable format\n", encoding="utf-8")
            engine.chmod(0o755)
            result = subprocess.run(
                [sys.executable, str(ROOT / "tools" / "compile_latex.py"), str(tex), "-o", str(output)],
                env={**os.environ, "PATH": folder}, capture_output=True, text=True, check=False,
            )
        self.assertEqual(result.returncode, 2)
        self.assertIn("could not create output directory", result.stderr)
        self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
