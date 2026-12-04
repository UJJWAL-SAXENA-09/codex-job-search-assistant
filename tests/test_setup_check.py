"""Regression checks for interpreter and executable readiness probes."""

import importlib.util
import os
import shutil
import tempfile
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch


spec = importlib.util.spec_from_file_location(
    "setup_check", Path(__file__).resolve().parents[1] / "tools" / "setup_check.py"
)
setup_check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(setup_check)


class PythonInterpreterChecks(unittest.TestCase):
    def test_running_python_is_detected_without_a_python_alias(self):
        with patch.object(setup_check.shutil, "which", return_value=None):
            found, detail = setup_check.command_version("python")
        self.assertTrue(found)
        self.assertIn(sys.executable, detail)

    def test_pip_is_checked_in_the_active_interpreter(self):
        result = subprocess.CompletedProcess([], 0, stdout="pip 24.2 from active environment\n")
        with patch.object(setup_check.shutil, "which", return_value=None), patch.object(
            setup_check.subprocess, "run", return_value=result
        ) as probe:
            found, detail = setup_check.command_version("pip")
        self.assertTrue(found)
        self.assertIn("pip 24.2", detail)
        self.assertEqual(probe.call_args.args[0], [sys.executable, "-m", "pip", "--version"])

    def test_a_different_pip_on_path_does_not_hide_a_missing_module(self):
        result = subprocess.CompletedProcess([], 1, stdout="No module named pip\n")
        with patch.object(setup_check.shutil, "which", return_value="/other/python/bin/pip"), patch.object(
            setup_check.subprocess, "run", return_value=result
        ):
            found, detail = setup_check.command_version("pip")
        self.assertFalse(found)
        self.assertIn("active Python interpreter", detail)

    def test_a_timed_out_pip_probe_is_reported_as_unavailable(self):
        with patch.object(
            setup_check.subprocess, "run", side_effect=subprocess.TimeoutExpired("pip", 10)
        ):
            found, detail = setup_check.command_version("pip")
        self.assertFalse(found)
        self.assertIn("unavailable", detail)


class ExecutableChecks(unittest.TestCase):
    def test_a_failed_probe_falls_back_to_a_supported_version_flag(self):
        results = [
            subprocess.CompletedProcess([], 1, stdout="unsupported option\n"),
            subprocess.CompletedProcess([], 0, stdout="tool version 1.0\n"),
        ]
        with patch.object(setup_check.shutil, "which", return_value="/tools/tool"), patch.object(
            setup_check.subprocess, "run", side_effect=results
        ) as probe:
            found, detail = setup_check.command_version("tool")
        self.assertTrue(found)
        self.assertEqual(detail, "tool version 1.0")
        self.assertEqual(probe.call_count, 2)

    def test_an_executable_that_only_returns_errors_is_unavailable(self):
        result = subprocess.CompletedProcess([], 1, stdout="failed to start\n")
        with patch.object(setup_check.shutil, "which", return_value="/tools/tool"), patch.object(
            setup_check.subprocess, "run", return_value=result
        ):
            found, detail = setup_check.command_version("tool")
        self.assertFalse(found)
        self.assertIn("version probes failed", detail)

    def test_an_executable_that_cannot_be_launched_is_unavailable(self):
        with patch.object(setup_check.shutil, "which", return_value="/tools/tool"), patch.object(
            setup_check.subprocess, "run", side_effect=PermissionError("not executable")
        ):
            found, _ = setup_check.command_version("tool")
        self.assertFalse(found)

    def test_a_failed_pdftotext_probe_is_not_reported_as_available(self):
        result = subprocess.CompletedProcess([], 1, stdout="broken installation\n")
        with patch.object(setup_check.shutil, "which", return_value="/tools/pdftotext"), patch.object(
            setup_check.subprocess, "run", return_value=result
        ) as probe:
            found, _ = setup_check.command_version("pdftotext")
        self.assertFalse(found)
        self.assertEqual(probe.call_count, 1)


class JsonReadChecks(unittest.TestCase):
    def test_valid_and_missing_json_keep_their_results(self):
        with tempfile.TemporaryDirectory() as folder:
            state = Path(folder) / "state.json"
            self.assertEqual(setup_check.check_json(state), (False, "missing"))
            state.write_text("{}", encoding="utf-8")
            self.assertEqual(setup_check.check_json(state), (True, "valid JSON"))

    def test_invalid_utf8_is_reported(self):
        with tempfile.TemporaryDirectory() as folder:
            state = Path(folder) / "state.json"
            state.write_bytes(b"\xff")
            ok, detail = setup_check.check_json(state)
        self.assertFalse(ok)
        self.assertIn("invalid UTF-8", detail)

    def test_a_directory_in_place_of_json_is_reported(self):
        with tempfile.TemporaryDirectory() as folder:
            ok, detail = setup_check.check_json(Path(folder))
        self.assertFalse(ok)
        self.assertIn("could not read JSON", detail)

    def test_cli_reports_bad_state_without_a_traceback(self):
        for kind in ("invalid-encoding", "directory"):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as folder:
                root = Path(folder)
                (root / "tools").mkdir()
                runner = root / "tools" / "setup_check.py"
                shutil.copyfile(setup_check.__file__, runner)
                (root / "job_scraper").mkdir()
                state = root / "job_scraper" / "seen_jobs.json"
                if kind == "directory":
                    state.mkdir()
                else:
                    state.write_bytes(b"\xff")
                result = subprocess.run(
                    [sys.executable, str(runner)], env={**os.environ, "PATH": ""},
                    capture_output=True, text=True, check=False, timeout=20,
                )
                self.assertEqual(result.returncode, 1)
                self.assertIn("FAIL job_scraper/seen_jobs.json", result.stdout)
                self.assertIn("NOT READY", result.stdout)
                self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
