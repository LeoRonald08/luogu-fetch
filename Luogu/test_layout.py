"""在临时题库中验证布局、模板和已有维护命令的兼容性。"""

import json
import shutil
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


REPO = Path(__file__).resolve().parents[1]
PRESET = REPO / "default.json"
CUSTOM = {
    "statement": "docs/{{pid}}.md",
    "note": "notes/思路.md",
    "source": "src/main.cpp",
    "samples": "tests/samples",
    "directories": ["tests/custom"],
    "templates": {
        "statement": "templates/statement.md.tpl",
        "note": "templates/note.md.tpl",
        "source": "templates/main.cpp.tpl"
    },
    "files": {
        "src/check.py": "templates/check.py.tpl",
        "tests/custom/input.txt": None
    }
}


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
        self.custom = self.base / "custom.json"
        self.custom.write_text(json.dumps(CUSTOM))
        shutil.copytree(REPO / "examples/templates", self.base / "templates")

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

    def test_default_preset_matches_builtin(self):
        self.assertEqual(load_layout(PRESET), load_layout(None))
        self.invoke("1002", "-t")
        self.invoke("1002", "-t", "-c", PRESET, "-d", self.base / "explicit")

        def contents(folder):
            return {p.relative_to(folder): p.read_bytes() for p in folder.rglob("*") if p.is_file()}

        default = contents(self.folder)
        self.assertEqual(default, contents(self.base / "explicit/P1002"))
        self.assertEqual(default[Path("main.cpp")], b"")
        self.assertIn(Path("test/1.in"), default)

    def test_config_edit_takes_effect_on_next_run(self):
        shutil.copyfile(PRESET, self.config)
        self.invoke("1002")
        before = (self.folder / "P1002.md").read_bytes()
        config = json.loads(self.config.read_text())
        config.update(source="src/main.cpp", templates={"source": "templates/main.cpp.tpl",
                                                        "statement": "templates/statement.md.tpl"})
        self.configure(**config)
        self.invoke("1002", "1003")
        self.assertEqual((self.folder / "P1002.md").read_bytes(), before)
        self.assertFalse((self.folder / "src").exists())
        self.assertIn("P1003", (self.root / "P1003/src/main.cpp").read_text())
        md = (self.root / "P1003/P1003.md").read_text()
        self.assertLess(md.index("正文 $x$"), md.index("<!-- luogu:"))
        self.assertLess(md.index("<!-- luogu:"), md.index("## 自查"))
        self.invoke("1004", "-c", PRESET)
        self.assertEqual((self.root / "P1004/main.cpp").read_bytes(), b"")

    def test_example_mixed_layouts_and_links(self):
        self.invoke("P1001")
        self.invoke("-c", self.custom, "1002", "-t")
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
        self.invoke("P1002", "--config", self.custom)
        paths = ["docs/P1002.md", "notes/思路.md", "src/main.cpp", "src/check.py"]
        for path in paths:
            with (self.folder / path).open("a") as stream:
                stream.write("\n人工补充\n")
        before = [(self.folder / p).read_bytes() for p in paths]
        (self.folder / "tests/custom/input.txt").unlink()
        self.invoke("-u", "1002", "-c", self.custom)
        self.assertEqual(before, [(self.folder / p).read_bytes() for p in paths])
        self.assertTrue((self.folder / "tests/custom/input.txt").exists())
        self.invoke("-u", "1002", status=1)
        self.assertFalse((self.folder / "P1002.md").exists())

    def test_custom_training_and_links(self):
        self.invoke("P1002", "-c", self.custom)
        self.invoke("-f", "112", "-c", self.custom)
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
        self.invoke("1003", "-c", self.custom)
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
                     dict(directories=["main.cpp/sub"]), dict(samples="."), dict(source="src\\..\\out"),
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
        self.invoke("1002", "-u", "-c", self.custom, status=1)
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
        self.invoke("1002", "-c", self.custom)
        before = self.index.read_bytes()
        (self.folder / "copy.md").write_bytes((self.folder / "docs/P1002.md").read_bytes())
        self.assertIn("多个", self.invoke("--sync-list", status=3)[0])
        self.assertEqual(before, self.index.read_bytes())
