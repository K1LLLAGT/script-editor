"""Tests for storage.py"""
import os
import pathlib
import stat
import tempfile
import unittest


class TestAtomicSave(unittest.TestCase):
    def test_basic_write(self):
        from script_editor.storage import atomic_save
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td) / "test.txt"
            atomic_save(p, "hello world\n")
            self.assertEqual(p.read_text(), "hello world\n")

    def test_lf_normalization(self):
        from script_editor.storage import atomic_save
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td) / "test.txt"
            atomic_save(p, "line1\r\nline2\r\n", normalize=True)
            content = p.read_text()
            self.assertNotIn("\r", content)
            self.assertIn("line1\n", content)

    def test_no_normalization(self):
        from script_editor.storage import atomic_save
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td) / "test.txt"
            atomic_save(p, "line1\r\nline2\r\n", normalize=False)
            content = p.read_bytes()
            self.assertIn(b"\r\n", content)

    def test_mode_preservation(self):
        from script_editor.storage import atomic_save
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td) / "test.sh"
            p.write_text("old content")
            p.chmod(0o755)
            old_mode = stat.S_IMODE(p.stat().st_mode)
            atomic_save(p, "new content", preserve_mode=True)
            new_mode = stat.S_IMODE(p.stat().st_mode)
            self.assertEqual(old_mode, new_mode)

    def test_tmp_file_removed_on_success(self):
        from script_editor.storage import atomic_save
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td) / "test.py"
            atomic_save(p, "content")
            tmp = p.with_suffix(".py.tmp")
            self.assertFalse(tmp.exists())


class TestSetExecutable(unittest.TestCase):
    def test_set_executable_true(self):
        from script_editor.storage import set_executable
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td) / "script.sh"
            p.write_text("#!/bin/bash\necho hi\n")
            p.chmod(0o644)
            set_executable(p, True)
            mode = stat.S_IMODE(p.stat().st_mode)
            self.assertTrue(mode & stat.S_IXUSR)

    def test_set_executable_false(self):
        from script_editor.storage import set_executable
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td) / "script.sh"
            p.write_text("#!/bin/bash\necho hi\n")
            p.chmod(0o755)
            set_executable(p, False)
            mode = stat.S_IMODE(p.stat().st_mode)
            self.assertFalse(mode & stat.S_IXUSR)


class TestBackup(unittest.TestCase):
    def test_backup_created(self):
        from script_editor.storage import make_backup
        with tempfile.TemporaryDirectory() as td:
            scripts = pathlib.Path(td) / "scripts"
            backups = pathlib.Path(td) / "backups"
            scripts.mkdir()
            (scripts / "test.sh").write_text("content")
            name = make_backup(scripts, backups, "test.sh")
            self.assertIsNotNone(name)
            self.assertTrue((backups / name).exists())

    def test_backup_pruning(self):
        from script_editor.storage import make_backup
        import time
        with tempfile.TemporaryDirectory() as td:
            scripts = pathlib.Path(td) / "scripts"
            backups = pathlib.Path(td) / "backups"
            scripts.mkdir()
            (scripts / "script.sh").write_text("v")
            # Make max_backups+1 backups, timestamps must differ
            for i in range(5):
                time.sleep(0.01)
                make_backup(scripts, backups, "script.sh", max_backups=3)
            all_backups = list(backups.glob("script.sh~*"))
            self.assertLessEqual(len(all_backups), 3)

    def test_backup_missing_file_returns_none(self):
        from script_editor.storage import make_backup
        with tempfile.TemporaryDirectory() as td:
            scripts = pathlib.Path(td) / "scripts"
            backups = pathlib.Path(td) / "backups"
            scripts.mkdir()
            name = make_backup(scripts, backups, "nonexistent.sh")
            self.assertIsNone(name)


class TestRestoreBackup(unittest.TestCase):
    def test_restore(self):
        from script_editor.storage import make_backup, restore_backup
        with tempfile.TemporaryDirectory() as td:
            scripts = pathlib.Path(td) / "scripts"
            backups = pathlib.Path(td) / "backups"
            scripts.mkdir()
            (scripts / "s.sh").write_text("original")
            backup_name = make_backup(scripts, backups, "s.sh")
            (scripts / "s.sh").write_text("modified")
            restore_backup(scripts, backups, "s.sh", backup_name)
            self.assertEqual((scripts / "s.sh").read_text(), "original")


class TestTraversalRejection(unittest.TestCase):
    def test_dotdot_rejected(self):
        from script_editor.storage import _resolve_safe
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td) / "scripts"
            root.mkdir()
            with self.assertRaises(PermissionError):
                _resolve_safe(root, "../../../etc/passwd")

    def test_absolute_outside_rejected(self):
        from script_editor.storage import _resolve_safe
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td) / "scripts"
            root.mkdir()
            with self.assertRaises(PermissionError):
                _resolve_safe(root, "/etc/passwd")

    def test_valid_path_accepted(self):
        from script_editor.storage import _resolve_safe
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td) / "scripts"
            root.mkdir()
            result = _resolve_safe(root, "myscript.sh")
            self.assertEqual(result.parent, root.resolve())

    def test_symlink_root_allowed(self):
        from script_editor.storage import _resolve_safe
        with tempfile.TemporaryDirectory() as td:
            real = pathlib.Path(td) / "real"
            real.mkdir()
            link = pathlib.Path(td) / "link"
            link.symlink_to(real)
            result = _resolve_safe(link, "file.sh")
            self.assertEqual(result.parent, real.resolve())


class TestExportBin(unittest.TestCase):
    def test_shebang_rewrite(self):
        import shutil
        from script_editor.storage import export_bin
        bash = shutil.which("bash")
        if not bash:
            self.skipTest("bash not found")
        with tempfile.TemporaryDirectory() as td:
            scripts = pathlib.Path(td) / "scripts"
            bin_dir = pathlib.Path(td) / "bin"
            scripts.mkdir()
            bin_dir.mkdir()
            (scripts / "myscript.sh").write_text("#!/usr/bin/env bash\necho hi\n")
            dst = export_bin(scripts, "myscript.sh", bin_dir,
                             force=True, interpreter_path=bash)
            first_line = dst.read_text().splitlines()[0]
            self.assertEqual(first_line, f"#!{bash}")
            self.assertTrue(os.access(dst, os.X_OK))

    def test_overwrite_requires_force(self):
        from script_editor.storage import export_bin
        with tempfile.TemporaryDirectory() as td:
            scripts = pathlib.Path(td) / "scripts"
            bin_dir = pathlib.Path(td) / "bin"
            scripts.mkdir()
            bin_dir.mkdir()
            (scripts / "s.sh").write_text("#!/usr/bin/env bash\necho\n")
            (bin_dir / "s").write_text("old")
            with self.assertRaises(FileExistsError):
                export_bin(scripts, "s.sh", bin_dir, force=False)
            # With force it should work
            export_bin(scripts, "s.sh", bin_dir, force=True)


class TestExportSdcard(unittest.TestCase):
    def test_export_basic(self):
        from script_editor.storage import export_sdcard
        with tempfile.TemporaryDirectory() as td:
            scripts = pathlib.Path(td) / "scripts"
            export_dir = pathlib.Path(td) / "sdcard"
            scripts.mkdir()
            (scripts / "out.sh").write_text("content")
            dst = export_sdcard(scripts, "out.sh", export_dir)
            self.assertTrue(dst.exists())
            self.assertEqual(dst.read_text(), "content")

    def test_no_overwrite_without_force(self):
        from script_editor.storage import export_sdcard
        with tempfile.TemporaryDirectory() as td:
            scripts = pathlib.Path(td) / "scripts"
            export_dir = pathlib.Path(td) / "sdcard"
            scripts.mkdir()
            export_dir.mkdir()
            (scripts / "f.sh").write_text("new")
            (export_dir / "f.sh").write_text("old")
            with self.assertRaises(FileExistsError):
                export_sdcard(scripts, "f.sh", export_dir, force=False)


class TestExportBinInterpreter(unittest.TestCase):
    """Bug 2: export_bin must pick the right interpreter per script type."""

    def _write_script(self, scripts_dir, name, content):
        p = pathlib.Path(scripts_dir) / name
        p.write_text(content, encoding="utf-8")
        return p

    def test_python_script_gets_python3_interp(self):
        import shutil
        from script_editor.storage import export_bin
        python3 = shutil.which("python3")
        if not python3:
            self.skipTest("python3 not found")
        with tempfile.TemporaryDirectory() as td:
            scripts = pathlib.Path(td) / "scripts"
            bin_dir = pathlib.Path(td) / "bin"
            scripts.mkdir(); bin_dir.mkdir()
            self._write_script(scripts, "tool.py", "#!/usr/bin/env python3\nprint('hi')\n")
            dst = export_bin(scripts, "tool.py", bin_dir, force=True)
            first = dst.read_text().splitlines()[0]
            self.assertEqual(first, f"#!{python3}")

    def test_node_script_gets_node_interp(self):
        import shutil
        from script_editor.storage import export_bin
        node = shutil.which("node")
        if not node:
            self.skipTest("node not found")
        with tempfile.TemporaryDirectory() as td:
            scripts = pathlib.Path(td) / "scripts"
            bin_dir = pathlib.Path(td) / "bin"
            scripts.mkdir(); bin_dir.mkdir()
            self._write_script(scripts, "tool.js", "#!/usr/bin/env node\nconsole.log('hi');\n")
            dst = export_bin(scripts, "tool.js", bin_dir, force=True)
            first = dst.read_text().splitlines()[0]
            self.assertEqual(first, f"#!{node}")

    def test_missing_interpreter_raises(self):
        from script_editor.storage import export_bin
        with tempfile.TemporaryDirectory() as td:
            scripts = pathlib.Path(td) / "scripts"
            bin_dir = pathlib.Path(td) / "bin"
            scripts.mkdir(); bin_dir.mkdir()
            (scripts / "tool.sh").write_text("#!/usr/bin/env bash\necho hi\n")
            with self.assertRaises(FileNotFoundError):
                export_bin(scripts, "tool.sh", bin_dir, force=True,
                           interpreter_path="/nonexistent/bash_xyz")


class TestBackupCollision(unittest.TestCase):
    """Bug 6: a.sh backups must not appear when listing a.b.sh backups."""

    def test_no_cross_script_collision(self):
        from script_editor.storage import make_backup, list_backups
        import time
        with tempfile.TemporaryDirectory() as td:
            scripts = pathlib.Path(td) / "scripts"
            backups = pathlib.Path(td) / "backups"
            scripts.mkdir()
            (scripts / "a.sh").write_text("v1")
            (scripts / "a.b.sh").write_text("v2")
            make_backup(scripts, backups, "a.sh")
            time.sleep(0.01)
            make_backup(scripts, backups, "a.b.sh")
            a_backups = list_backups(backups, "a.sh")
            ab_backups = list_backups(backups, "a.b.sh")
            # No backup for a.sh should appear in a.b.sh's list and vice versa
            for name in a_backups:
                self.assertNotIn("a.b.sh", name, f"a.sh backup '{name}' leaked into a.b.sh list")
            for name in ab_backups:
                # a.b.sh backup should not appear in a.sh list
                self.assertNotIn(name, a_backups, f"a.b.sh backup '{name}' leaked into a.sh list")
            self.assertEqual(len(a_backups), 1)
            self.assertEqual(len(ab_backups), 1)

    def test_pruning_only_affects_own_backups(self):
        from script_editor.storage import make_backup, list_backups
        import time
        with tempfile.TemporaryDirectory() as td:
            scripts = pathlib.Path(td) / "scripts"
            backups = pathlib.Path(td) / "backups"
            scripts.mkdir()
            (scripts / "a.sh").write_text("v")
            (scripts / "a.b.sh").write_text("v")
            # Make max+1 backups for a.b.sh
            for _ in range(4):
                time.sleep(0.01)
                make_backup(scripts, backups, "a.b.sh", max_backups=3)
            # a.sh backups
            make_backup(scripts, backups, "a.sh")
            a_backups = list_backups(backups, "a.sh")
            ab_backups = list_backups(backups, "a.b.sh")
            self.assertEqual(len(a_backups), 1, "a.sh backup was pruned by a.b.sh pruning")
            self.assertLessEqual(len(ab_backups), 3)


class TestMakeBackupTraversal(unittest.TestCase):
    """Bug 3: make_backup must reject traversal in the name argument."""

    def test_make_backup_rejects_traversal(self):
        from script_editor.storage import make_backup
        with tempfile.TemporaryDirectory() as td:
            scripts = pathlib.Path(td) / "scripts"
            backups = pathlib.Path(td) / "backups"
            scripts.mkdir()
            with self.assertRaises(PermissionError):
                make_backup(scripts, backups, "../secret.sh")

    def test_restore_backup_dest_safe(self):
        """restore_backup destination (scripts_dir/name) must be path-safe."""
        from script_editor.storage import make_backup, restore_backup
        with tempfile.TemporaryDirectory() as td:
            scripts = pathlib.Path(td) / "scripts"
            backups = pathlib.Path(td) / "backups"
            scripts.mkdir(); backups.mkdir()
            (scripts / "real.sh").write_text("v1")
            bid = make_backup(scripts, backups, "real.sh")
            with self.assertRaises(PermissionError):
                restore_backup(scripts, backups, "../escape.sh", bid)
