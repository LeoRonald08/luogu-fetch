"""隔离题库测试，所有网络请求都由本地数据代替。"""

import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import luogu
from luogu_tools.lists import TEMPLATE, sync_list
from test_luogu import CONFIG, TAGS, fixture


class ListTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / "Luogu"
        self.root.mkdir()
        self.path = self.root / "Lists.md"

    def run_cli(self, *args, fail=()):
        out, err = StringIO(), StringIO()

        def problem(pid):
            if pid in fail:
                raise OSError("离线")
            return dict(fixture(), pid=pid)

        with patch.object(luogu, "ROOT", self.root), patch("sys.argv", ["luogu.py", *args]), \
                patch.object(luogu, "Client") as client, redirect_stdout(out), redirect_stderr(err):
            client.return_value.problem.side_effect = problem
            client.return_value.metadata.side_effect = {"config": CONFIG, "tags": TAGS}.get
            client.return_value.training.return_value = ("【算法】搜索", ["P2", "P10", "P3"])
            status = luogu.main()
        return status, out.getvalue() + err.getvalue(), client

    def local(self, pid, parent="", fields='tags: [Luogu, 搜索, "动态规划 DP"]\ndifficulty: 普及'):
        folder = self.root / parent / pid
        folder.mkdir(parents=True)
        md = folder / (pid + ".md")
        md.write_text(f"---\ntitle: {pid}\n{fields}\nstatus: 已完成\n---\n# {pid} 示例\n")
        return md

    def test_batch_once_and_append_order(self):
        self.local("P99")
        row = "|[P99](P99/P99.md)|搜索、动态规划 DP|普及|01:23|\n"
        self.path.write_text(TEMPLATE + row + "\n## 保留说明\n")
        with patch.object(luogu, "sync_list", wraps=sync_list) as sync:
            status, _, _ = self.run_cli("P10", "P2", "P3", "-d", str(self.root / "专题 1"))
            self.assertEqual(status, 0)
            sync.assert_called_once()
        expected = "".join(f"|[{pid}](<专题 1/{pid}/{pid}.md>)|动态规划 DP|普及−||\n"
                           for pid in ("P2", "P3", "P10"))
        self.assertEqual(self.path.read_text(), TEMPLATE + row + expected + "\n## 保留说明\n")
        with patch("luogu_tools.lists.write_text") as write:
            self.assertEqual(self.run_cli("--sync-list")[0], 0)
            write.assert_not_called()

    def test_only_link_triggers_sync(self):
        for pid in ("P2", "P3", "P10"):
            self.local(pid)
        status, out, client = self.run_cli("-f", "112")
        self.assertEqual(status, 0)
        self.assertIn("创建软链接 3", out)
        client.return_value.problem.assert_not_called()
        self.assertEqual(self.path.read_text().count("|[P"), 3)
        self.assertNotIn("[算法 搜索]", self.path.read_text())
        self.assertEqual(self.run_cli("--check-list")[0], 0)

    def test_group_name_and_legacy_metadata(self):
        self.local("P2", "DP1", "tags:\n  - Luogu\n  - 搜索\ndifficluty: 普及-")
        old = TEMPLATE + "|[P2](DP1/P2/P2.md#题目描述)|搜索|普及−|01:23|\n"
        self.path.write_text(old)
        status, out, client = self.run_cli("--sync-list")
        self.assertEqual(status, 0)
        self.assertIn("题号 1", out)
        self.assertEqual(self.path.read_text(), old)
        client.return_value.problem.assert_not_called()

    def test_partial_failure_and_update(self):
        self.local("P99")
        status, out, _ = self.run_cli("P2", "P3", fail={"P2"})
        self.assertEqual(status, 1)
        self.assertIn("新增记录 2", out)
        self.assertIn("[P3]", self.path.read_text())
        self.assertNotIn("[P2]", self.path.read_text())
        self.local("P4")
        self.assertEqual(self.run_cli("P3", "-u")[0], 0)
        self.assertIn("[P4]", self.path.read_text())

    def test_no_trigger(self):
        self.local("P2")
        with patch.object(luogu, "sync_list") as sync, TemporaryDirectory() as outside:
            self.assertEqual(self.run_cli("P2")[0], 0)
            self.assertEqual(self.run_cli("P3", fail={"P3"})[0], 1)
            self.assertEqual(self.run_cli("P3", "-d", outside)[0], 0)
            self.assertEqual(self.run_cli("--list")[0], 0)
            self.assertEqual(self.run_cli("--add-solution-links")[0], 0)
            with patch("webbrowser.open_new_tab", return_value=True):
                self.assertEqual(self.run_cli("P3", "-s")[0], 0)
            sync.assert_not_called()
        self.assertFalse(self.path.exists())

    def test_offline_check_and_unique_repair(self):
        md = self.local("P2", "[专题 1]")
        self.local("P12")
        original = TEMPLATE + "|[P2](old/P2.md)|||昨天|\n"
        self.path.write_text(original)
        status, out, client = self.run_cli("--check-list")
        self.assertEqual(status, 3)
        self.assertIn("缺失 P12", out)
        self.assertIn("待修复链接", out)
        self.assertIn("补齐字段 2", out)
        client.assert_not_called()
        self.assertEqual(self.path.read_text(), original)
        self.assertEqual(self.run_cli("--sync-list")[0], 0)
        self.assertIn("|[P2](<[专题 1]/P2/P2.md>)|搜索、动态规划 DP|普及|昨天|", self.path.read_text())
        self.assertEqual(self.run_cli("--check-list")[0], 0)
        self.assertTrue(md.exists())

    def test_conflicts_and_deletions_preserved(self):
        self.local("P2")
        self.local("P3")
        self.local("P4", "甲")
        self.local("P4", "乙")
        original = (TEMPLATE + "|[P2](P2/P2.md)|手动|提高|已记录|\n"
                    + "|[P3](P3/P3.md)|手动|普及||\n" * 2
                    + "|[P9](P9/P9.md)|手动|普及||\n")
        self.path.write_text(original)
        status, out, _ = self.run_cli("--sync-list")
        self.assertEqual(status, 3)
        for issue in ("重复记录 1", "目录冲突 1", "失效链接 1", "属性冲突 2"):
            self.assertIn(issue, out)
        self.assertEqual(self.path.read_text(), original)

    def test_metadata_fallback_and_unknown(self):
        self.local("P2", fields="tags:\n  - Luogu")
        self.local("P3", fields="tags:\n  - 手动")
        status, out, client = self.run_cli("--sync-list", fail={"P3"})
        self.assertEqual(status, 3)
        self.assertEqual(client.return_value.problem.call_count, 2)
        self.assertIn("缺失字段 1", out)
        self.assertIn("|[P2](P2/P2.md)|动态规划 DP|普及−||", self.path.read_text())
        self.assertIn("|[P3](P3/P3.md)|手动|||", self.path.read_text())

    def test_malformed_or_missing_statement(self):
        self.local("P2").write_text("---\ntitle: P2\n# bad")
        self.local("P3").unlink()
        self.local("P4").write_text("# P5 另一道题")
        status, out, _ = self.run_cli("--sync-list")
        self.assertEqual(status, 3)
        self.assertIn("题面异常 3", out)
        self.assertNotIn("[P", self.path.read_text())

    def test_read_only_when_list_absent(self):
        self.local("P2")
        self.assertEqual(self.run_cli("--check-list")[0], 3)
        self.assertFalse(self.path.exists())

    def test_unsafe_table_aborts_after_download(self):
        for text in ("", TEMPLATE + "|[P2](oops)|少列|\n", TEMPLATE + TEMPLATE):
            self.path.write_text(text)
            status, out, _ = self.run_cli("-u", "P2")
            self.assertEqual(status, 1)
            self.assertIn("维护失败", out)
            self.assertEqual(self.path.read_text(), text)
            self.assertTrue((self.root / "P2/P2.md").is_file())

    def test_atomic_failure_and_concurrent_edit(self):
        self.local("P2")
        self.path.write_text(TEMPLATE)
        with patch.object(Path, "replace", side_effect=OSError("只读")):
            self.assertEqual(self.run_cli("--sync-list")[0], 1)
        self.assertEqual(self.path.read_text(), TEMPLATE)
        self.assertEqual(set(self.root.iterdir()), {self.path, self.root / "P2"})
        with patch("luogu_tools.lists._git_context", side_effect=lambda root: self.path.write_text("changed")):
            self.assertEqual(self.run_cli("--sync-list")[0], 1)
        self.assertEqual(self.path.read_text(), "changed")

    def test_manual_modes_exclusive(self):
        for args in [("--sync-list", "1002"), ("--check-list", "--sync-list"),
                     ("--sync-list", "-f", "100"), ("--check-list", "-d", str(self.root))]:
            with self.assertRaises(SystemExit) as exc:
                self.run_cli(*args)
            self.assertEqual(exc.exception.code, 2)
