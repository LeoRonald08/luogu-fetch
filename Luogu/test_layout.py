"""在临时题库中验证布局、模板和已有维护命令的兼容性。"""

import json
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import luogu
from luogu_tools.directories import index_folders
from luogu_tools.layout import load_layout
from test_luogu import CONFIG, TAGS, fixture


EXAMPLE = Path(__file__).resolve().parents[1] / "examples/layout.json"


class LayoutTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.root = self.base / "Luogu"
        self.root.mkdir()
        self.folder = self.root / "P1002"
        self.config = self.base / "luogu.json"
        self.index = self.root / "Lists.md"

    def configure(self, **data):
        self.config.write_text(json.dumps(data))

    def invoke(self, *args, status=0):
        out = StringIO()
        with patch.object(luogu, "ROOT", self.root), patch("sys.argv", ["luogu.py", *map(str, args)]), \
                patch.object(luogu, "Client") as client, redirect_stdout(out), redirect_stderr(out):
            client.return_value.problem.side_effect = lambda pid: dict(fixture(), pid=pid)
            client.return_value.metadata.side_effect = {"config": CONFIG, "tags": TAGS}.get
            client.return_value.training.return_value = ("【算法】测试", ["P1002", "P1003"])
            self.assertEqual(luogu.main(), status, out.getvalue())
        return out.getvalue(), client.return_value

    def test_example_mixed_layouts_and_links(self):
        self.invoke("P1001")
        self.invoke("-c", EXAMPLE, "1002", "-t")
        md = (self.folder / "docs/P1002.md").read_text()
        note = (self.folder / "notes/思路.md").read_text()
        self.assertIn("正文 $x$", md)
        self.assertIn("## 自查", md)
        self.assertIn("[笔记](../notes/思路.md)", md)
        self.assertIn("[题目](../docs/P1002.md)", note)
        self.assertIn("# P1002 示例", note)
        self.assertNotIn("status:", note)
        self.assertIn("https://www.luogu.com.cn/problem/P1002", (self.folder / "src/main.cpp").read_text())
        self.assertIn("P1002", (self.folder / "src/check.py").read_text())
        self.assertEqual((self.folder / "tests/custom/input.txt").read_bytes(), b"")
        self.assertEqual((self.folder / "tests/samples/1.in").read_bytes(), b"1 2 \n")
        self.assertIn("(P1002/docs/P1002.md)", self.index.read_text())
        self.assertIn("(P1001/P1001.md)", self.index.read_text())
        self.invoke("--check-list")
        self.invoke("--sync-list")
        self.assertIn("已有链接 2", self.invoke("--add-solution-links")[0])

    def test_preserve_user_work_and_repair_missing_files(self):
        self.invoke("P1002", "--config", EXAMPLE)
        paths = ["docs/P1002.md", "notes/思路.md", "src/main.cpp", "src/check.py"]
        for path in paths:
            with (self.folder / path).open("a") as stream:
                stream.write("\n人工补充\n")
        before = [(self.folder / p).read_bytes() for p in paths]
        (self.folder / "tests/custom/input.txt").unlink()
        self.invoke("-u", "1002", "-c", EXAMPLE)
        self.assertEqual(before, [(self.folder / p).read_bytes() for p in paths])
        self.assertTrue((self.folder / "tests/custom/input.txt").exists())
        self.invoke("-u", "1002", status=1)
        self.assertFalse((self.folder / "P1002.md").exists())

    def test_custom_training_and_links(self):
        self.invoke("P1002", "-c", EXAMPLE)
        self.invoke("-f", "112", "-c", EXAMPLE)
        topic = self.root / "[算法 测试]"
        self.assertTrue((topic / "P1002").is_symlink())
        self.assertEqual((topic / "P1002").resolve(), self.folder)
        self.assertTrue((topic / "P1003/docs/P1003.md").is_file())
        self.assertEqual(self.index.read_text().count("[P1002]"), 1)
        self.invoke("--check-list")

    def test_default_config_and_explicit_override(self):
        self.configure(source=None, note=None, directories=["CPP17", "data/sub"])
        self.invoke("1002")
        self.assertEqual(set(index_folders(self.root)), {"P1002"})
        self.assertEqual(set(p.name for p in self.folder.iterdir()), {"CPP17", "data", "P1002.md"})
        self.assertNotIn("[笔记]", (self.folder / "P1002.md").read_text())
        self.invoke("1003", "-c", EXAMPLE)
        self.assertTrue((self.root / "P1003/src/main.cpp").exists())

    def test_tokens_relative_to_config_and_external_parent(self):
        (self.base / "file.tpl").write_text("{{pid}} {{name}} {{difficulty}} {{tags}} {{solution_url}}")
        self.configure(source="src/{{pid}}.py", templates={"source": "file.tpl"})
        self.invoke("1002", "-d", self.base / "outside")
        source = self.base / "outside/P1002/src/P1002.py"
        self.assertEqual(source.read_text(), "P1002 示例 普及− 动态规划 DP https://www.luogu.com.cn/problem/solution/P1002")
        self.assertFalse(self.index.exists())

    def test_invalid_before_fetch(self):
        for data in [dict(note="../out.md"), dict(statement="/tmp/out.md"), dict(note="main.cpp"),
                     dict(files={"MAIN.CPP": None}), dict(files={"test/1.in": None}),
                     dict(directories=["main.cpp/sub"]), dict(samples="."), dict(source="src\\out"),
                     dict(unknown=1), dict(note=None, templates={"note": "missing"}),
                     dict(statement=None), dict(files={"{{pid}}.md": None}), dict(source="{{name}}.py")]:
            with self.subTest(data=data):
                self.configure(**data)
                _, client = self.invoke("1002", status=1)
                client.problem.assert_not_called()
                self.assertFalse(self.folder.exists())

    def test_reject_bad_templates_and_duplicate_keys(self):
        for content in ['{"note":null,"note":null}', "invalid"]:
            self.config.write_text(content)
            with self.assertRaises(ValueError):
                load_layout(self.config)
        for role, text in [("statement", "无正文"), ("source", "{{unknown}}")]:
            (self.base / "bad.tpl").write_text(text)
            self.configure(templates={role: "bad.tpl"})
            with self.assertRaises(ValueError):
                load_layout(self.config)

    def test_reject_nested_symlink_before_writes(self):
        self.folder.mkdir()
        (self.folder / "src").symlink_to(self.base, target_is_directory=True)
        self.invoke("1002", "-u", "-c", EXAMPLE, status=1)
        self.assertFalse((self.base / "main.cpp").exists())
        self.assertFalse((self.folder / "docs").exists())

    def test_existing_non_template_document_untouched(self):
        self.folder.mkdir()
        old = self.folder / "personal.md"
        old.write_text("个人记录")
        for role in ("statement", "note"):
            self.configure(**{role: "personal.md"})
            self.invoke("1002", "-u", status=1)
            self.assertEqual(old.read_text(), "个人记录")
            self.assertFalse((self.folder / "main.cpp").exists())

    def test_ambiguous_statement_keeps_index(self):
        self.invoke("1002", "-c", EXAMPLE)
        before = self.index.read_bytes()
        (self.folder / "copy.md").write_bytes((self.folder / "docs/P1002.md").read_bytes())
        self.assertIn("多个", self.invoke("--sync-list", status=3)[0])
        self.assertEqual(before, self.index.read_bytes())
