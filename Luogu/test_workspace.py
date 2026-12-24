"""从独立工具目录、不同当前目录验证外部题库与跨平台路径。"""

import json
import os
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path, PureWindowsPath
from tempfile import TemporaryDirectory
from unittest.mock import patch

import luogu
from luogu_tools.directories import chapter_dir
from luogu_tools.layout import settings
from luogu_tools.paths import check_windows_path
from test_luogu import CONFIG, TAGS, fixture


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.tool = self.base / "tools/Luogu"
        self.tool.mkdir(parents=True)
        self.config = self.tool.parent / "luogu.json"
        self.root = self.base / "练习 库"
        self.index = self.root / "Lists.md"
        self.configure()
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(self.base)

    def configure(self, **options):
        data = {"workspace": "../练习 库", **options}
        self.config.write_text(json.dumps(data), encoding="utf-8")

    def invoke(self, *args, status=0):
        out = StringIO()
        with patch.object(luogu, "ROOT", self.tool), patch("sys.argv", ["luogu.py", *map(str, args)]), \
                patch("luogu.Client") as factory, redirect_stdout(out), redirect_stderr(out):
            client = factory.return_value
            client.problem.side_effect = lambda pid: dict(fixture(), pid=pid)
            client.metadata.side_effect = {"config": CONFIG, "tags": TAGS}.get
            client.training.return_value = ("【算法】搜索", ["P1002", "P1003"])
            self.assertEqual(luogu.main(), status, out.getvalue())
        self.assertEqual(list(self.tool.iterdir()), [])
        return out.getvalue(), factory

    def test_external_training_first_download_then_deduplication(self):
        self.invoke("-f", "112", "-t")
        chapter = self.root / "[算法 搜索]"
        self.assertTrue((chapter / "P1003/test/1.in").is_file())
        self.assertIn("<[算法 搜索]/P1002/P1002.md>", self.index.read_text(encoding="utf-8"))
        _, factory = self.invoke("1002", "-d", "练习 库/另一个专题")
        factory.return_value.problem.assert_not_called()
        self.invoke("1002", "-u")
        self.assertFalse((self.root / "P1002").exists())
        self.invoke("--check-list")

    def test_relative_link_to_existing_problem(self):
        self.invoke("1002", "-d", "练习 库/常用")
        self.invoke("-f", "112")
        link = self.root / "[算法 搜索]/P1002"
        self.assertTrue(link.is_symlink())
        self.assertFalse(link.readlink().is_absolute())
        self.assertEqual(link.resolve(), self.root / "常用/P1002")
        self.assertEqual(self.index.read_text(encoding="utf-8").count("[P1002]"), 1)

    def test_override_precedence_and_relative_bases(self):
        custom = self.base / "configs/独立.json"
        custom.parent.mkdir()
        custom.write_text('{"workspace":"abc","source":"src/main.py"}', encoding="utf-8")
        self.invoke("1002", "-c", "configs/独立.json")
        self.assertTrue((custom.parent / "abc/P1002/src/main.py").exists())
        self.invoke("--check-list", "-c", custom)
        self.invoke("1002", "-c", custom, "--workspace", "新题库")
        self.assertTrue((self.base / "新题库/P1002/src/main.py").exists())
        self.invoke("--check-list", "-w", "新题库")
        self.assertFalse(self.root.exists())
        self.invoke("1002", "-c", Path(__file__).resolve().parents[1] / "default.json")
        self.assertTrue((self.root / "P1002/main.cpp").is_file())
        self.assertTrue(self.index.exists())

    def test_home_and_explicit_outside_directory(self):
        self.configure(workspace="~/习题")
        with patch.dict(os.environ, {"HOME": str(self.base), "USERPROFILE": str(self.base)}):
            self.invoke("1002", "-d", "其他")
            self.assertTrue((self.base / "其他/P1002/main.cpp").exists())
            self.assertFalse((self.base / "其他/Lists.md").exists())
            self.assertFalse((self.base / "习题").exists())
            self.invoke("1002")
            self.assertTrue((self.base / "习题/Lists.md").is_file())

    def test_output_above_workspace_cannot_update_original(self):
        self.invoke("1002")
        original = self.index.read_bytes()
        self.invoke("1002", "-d", self.base, "-u", "-t")
        self.assertTrue((self.base / "P1002/test/1.in").is_file())
        self.assertFalse((self.root / "P1002/test").exists())
        self.assertEqual(self.index.read_bytes(), original)

    def test_check_is_read_only_and_sync_creates_root(self):
        _, factory = self.invoke("--check-list", status=3)
        factory.assert_not_called()
        self.assertFalse(self.root.exists())
        self.invoke("--sync-list")
        self.assertTrue(self.index.exists())
        self.invoke("--check-list")

    def test_maintenance_only_needs_workspace(self):
        self.configure(templates={"source": "missing.tpl"})
        md = self.root / "P1002/P1002.md"
        md.parent.mkdir(parents=True)
        md.write_bytes(b"# P1002 Test\r\n\r\nBody\r\n")
        _, factory = self.invoke("--add-solution-links")
        factory.assert_not_called()
        self.assertIn(b"/solution/P1002", md.read_bytes())
        self.assertNotIn(b"\r\r", md.read_bytes())
        self.invoke("--sync-list")
        self.assertIn("[P1002]", self.index.read_text(encoding="utf-8"))

    def test_reject_invalid_workspace(self):
        file = self.base / "ordinary"
        file.touch()
        for invalid in ("", "  ", 3, False, [], str(file), "bad\npath"):
            with self.subTest(value=invalid):
                self.configure(workspace=invalid)
                _, factory = self.invoke("1002", status=1)
                factory.assert_not_called()
        self.config.write_text('{"workspce":"bad"}', encoding="utf-8")
        self.invoke("--sync-list", status=1)
        self.assertFalse(self.root.exists())

    def test_empty_cli_paths_are_not_current_directory(self):
        for option in ("-d", "-w", "-c"):
            with self.assertRaises(SystemExit) as exc:
                self.invoke(option, "", "1002")
            self.assertEqual(exc.exception.code, 2)

    def test_table_first_bom(self):
        self.root.mkdir()
        header = "\ufeff|题号|算法标签|难度|完成时间|\r\n|---|---|---|---|\r\n"
        self.index.write_bytes(header.encode())
        self.invoke("1002")
        self.assertTrue(self.index.read_bytes().startswith(header.encode()))
        self.invoke("--check-list")

    def test_windows_relative_workspace_survives_config_migration(self):
        self.configure(workspace=r"..\练习 库\Luogu")
        self.invoke("1002")
        root = self.root / "Luogu"
        self.assertTrue((root / "P1002/P1002.md").is_file())
        self.assertTrue((root / "Lists.md").is_file())
        self.invoke("--check-list", "-w", root)
        self.assertEqual(set(self.tool.parent.iterdir()), {self.config, self.tool})

    @unittest.skipIf(os.name == "nt", "本机可使用 Windows 绝对路径")
    def test_windows_absolute_workspace_not_rebased_on_posix(self):
        for value in (r"C:\data\Luogu", r"\\server\share\Luogu", r"\data\Luogu"):
            with self.subTest(value=value):
                self.configure(workspace=value)
                with self.assertRaises(ValueError):
                    settings(self.tool)

    def test_windows_input(self):
        entry = r'P1002 -w "C:\My Problems\洛谷" -d D:\练习 -c "\\host\share\a b.json"'
        self.assertEqual(luogu.split_entry(entry), [
            "P1002", "-w", r"C:\My Problems\洛谷", "-d", r"D:\练习", "-c", r"\\host\share\a b.json"])
        self.assertEqual(luogu.split_entry(r'P1 -w "D:\data\"')[-1], "D:\\data\\")
        for value in (r"D:\本地 题库", r"\\host\share\路径", "src/main.cpp"):
            check_windows_path(PureWindowsPath(value))
        for value in ("D:relative", "a/CON.txt", "foo.", "ab?c"):
            with self.assertRaises(ValueError):
                check_windows_path(PureWindowsPath(value))

    def test_portable_output_and_unsafe_names(self):
        self.configure(source=r"src\main.cpp", statement=r"题面\{{pid}}.md")
        self.invoke("1002")
        self.assertTrue((self.root / "P1002/src/main.cpp").is_file())
        self.assertIn("P1002/题面/P1002.md", self.index.read_text(encoding="utf-8"))
        self.assertEqual(chapter_dir(self.root, '【图论】A:B?C|D*').name, "[图论 A_B_C_D_]")
        for name in ("prn", "CON.txt", "src/aux.py", "COM1.cpp", "LPT9", "x.", r"C:\a", r"a\..\b"):
            with self.subTest(name=name):
                self.configure(source=name)
                with self.assertRaises(ValueError):
                    settings(self.tool)

    def test_crlf_bom_and_update_idempotence(self):
        self.invoke("1002")
        md = self.root / "P1002/P1002.md"
        note = md.with_name("note.md")
        for path in (md, note, self.index):
            original = path.read_bytes()
            self.assertNotIn(b"\r", original)
            path.write_bytes(b"\xef\xbb\xbf" + original.replace(b"\n", b"\r\n"))
        for path in (md, note):
            path.write_bytes(path.read_bytes().replace("普及−".encode(), b"old"))
        self.invoke("1002", "1003", "-u")
        before = {p: p.read_bytes() for p in (md, note, self.index)}
        for path, data in before.items():
            self.assertTrue(data.startswith(b"\xef\xbb\xbf"), path)
            self.assertNotIn(b"\r\r", data)
            self.assertNotIn(b"\n", data.replace(b"\r\n", b""))
            self.assertNotIn(b"old", data)
        self.assertIn(b"[P1003]", before[self.index])
        self.invoke("1002", "-u")
        self.invoke("--sync-list")
        self.assertEqual(before, {p: p.read_bytes() for p in before})
