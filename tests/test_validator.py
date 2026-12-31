"""Tests for validator.py"""
import os
import pathlib
import shutil
import tempfile
import unittest


class TestValidateBash(unittest.TestCase):
    def test_valid_bash(self):
        from script_editor.validator import validate
        with tempfile.NamedTemporaryFile(suffix=".sh", mode="w", delete=False) as f:
            f.write("#!/usr/bin/env bash\nset -euo pipefail\necho hello\n")
            tmp = f.name
        try:
            result = validate(pathlib.Path(tmp))
            errors = [i for i in result["issues"] if i[0] == "error"]
            self.assertEqual(errors, [], f"Unexpected errors: {errors}")
        finally:
            os.unlink(tmp)

    def test_invalid_bash(self):
        from script_editor.validator import validate
        with tempfile.NamedTemporaryFile(suffix=".sh", mode="w", delete=False) as f:
            f.write("#!/usr/bin/env bash\nif [\n")  # malformed
            tmp = f.name
        try:
            result = validate(pathlib.Path(tmp))
            self.assertFalse(result["ok"])
        finally:
            os.unlink(tmp)


class TestValidatePython(unittest.TestCase):
    def test_valid_python(self):
        from script_editor.validator import validate
        with tempfile.NamedTemporaryFile(suffix=".py", mode="w", delete=False) as f:
            f.write("#!/usr/bin/env python3\nprint('hello')\n")
            tmp = f.name
        try:
            result = validate(pathlib.Path(tmp))
            errors = [i for i in result["issues"] if i[0] == "error"]
            self.assertEqual(errors, [])
        finally:
            os.unlink(tmp)

    def test_invalid_python(self):
        from script_editor.validator import validate
        with tempfile.NamedTemporaryFile(suffix=".py", mode="w", delete=False) as f:
            f.write("#!/usr/bin/env python3\ndef foo(\n  print('missing paren')\n")
            tmp = f.name
        try:
            result = validate(pathlib.Path(tmp))
            self.assertFalse(result["ok"])
            errors = [i for i in result["issues"] if i[0] == "error"]
            self.assertGreater(len(errors), 0)
        finally:
            os.unlink(tmp)


class TestValidateJS(unittest.TestCase):
    def test_valid_js(self):
        if not shutil.which("node"):
            self.skipTest("node not installed")
        from script_editor.validator import validate
        with tempfile.NamedTemporaryFile(suffix=".js", mode="w", delete=False) as f:
            f.write('#!/usr/bin/env node\n"use strict";\nconsole.log("hi");\n')
            tmp = f.name
        try:
            result = validate(pathlib.Path(tmp))
            errors = [i for i in result["issues"] if i[0] == "error"]
            self.assertEqual(errors, [])
        finally:
            os.unlink(tmp)

    def test_invalid_js(self):
        if not shutil.which("node"):
            self.skipTest("node not installed")
        from script_editor.validator import validate
        with tempfile.NamedTemporaryFile(suffix=".js", mode="w", delete=False) as f:
            f.write('#!/usr/bin/env node\nconst x = {unclosed\n')
            tmp = f.name
        try:
            result = validate(pathlib.Path(tmp))
            self.assertFalse(result["ok"])
        finally:
            os.unlink(tmp)


class TestCRLFDetection(unittest.TestCase):
    def test_crlf_detected(self):
        from script_editor.validator import validate
        with tempfile.NamedTemporaryFile(suffix=".sh", mode="wb", delete=False) as f:
            f.write(b"#!/usr/bin/env bash\r\necho hello\r\n")
            tmp = f.name
        try:
            result = validate(pathlib.Path(tmp))
            issues = result["issues"]
            warnings = [i for i in issues if "CRLF" in i[1]]
            self.assertGreater(len(warnings), 0)
        finally:
            os.unlink(tmp)


class TestShebangDetection(unittest.TestCase):
    def test_missing_shebang_reported(self):
        from script_editor.validator import validate
        with tempfile.NamedTemporaryFile(suffix=".sh", mode="w", delete=False) as f:
            f.write("echo hello\n")
            tmp = f.name
        try:
            result = validate(pathlib.Path(tmp))
            issues_text = " ".join(i[1] for i in result["issues"])
            self.assertIn("shebang", issues_text.lower())
        finally:
            os.unlink(tmp)


class TestNoTempFiles(unittest.TestCase):
    def test_no_leftover_tmp(self):
        from script_editor.validator import validate
        with tempfile.NamedTemporaryFile(suffix=".sh", mode="w", delete=False) as f:
            f.write("#!/usr/bin/env bash\necho hi\n")
            tmp = f.name
        tmpdir = os.path.dirname(tmp)
        before = set(os.listdir(tmpdir))
        try:
            validate(pathlib.Path(tmp))
        finally:
            os.unlink(tmp)
        after = set(os.listdir(tmpdir))
        # The original tmp was removed; ensure no .tmp or .sh extras remain
        new_files = after - before - {os.path.basename(tmp)}
        # Filter out unrelated temp files from other tests
        new_files = {f for f in new_files if f.endswith(".sh") or f.endswith(".tmp")}
        self.assertEqual(new_files, set(), f"Leftover temp files: {new_files}")
