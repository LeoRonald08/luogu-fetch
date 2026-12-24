"""离线测试，仓库根目录运行 python3 -B -m unittest discover -s Luogu。"""

import re
import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.error import HTTPError

from luogu import main, parse_args
from luogu_tools.fetch import Client, normalize_pid
from luogu_tools.directories import chapter_dir, index_folders
from luogu_tools.generate import generate, problem_links
from luogu_tools.process import process
from luogu_tools.solutions import with_solution_link


CONFIG = {"ProblemDifficulty": [{"id": 2, "name": "普及−"}]}
TAGS = {
    "types": [{"id": 2, "type": "Algorithm", "name": "算法"}],
    "tags": [{"id": 3, "type": 2, "name": "动态规划 DP"},
             {"id": 19, "type": 4, "name": "2002"}],
}


def fixture():
    return {
        "pid": "P1002", "name": "示例", "difficulty": 2, "tags": [3, 19, 3],
        "content": {"locale": "en", "description": "Original"},
        "contenu": {"locale": "zh-CN", "background": "背景", "description": "正文 $x$",
                    "formatI": "输入", "formatO": "输出", "hint": "数据范围"},
        "samples": [["1 2 \n", "3\n"], ["```", ""]],
        "limits": {"time": [1000], "memory": [128000]},
    }


class LuoguTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / "Luogu"
        self.root.mkdir()
        self.problem = process(fixture(), CONFIG, TAGS)
        self.folder = self.root / "P1002"
        self.md = self.folder / "P1002.md"
        self.note = self.folder / "note.md"
        self.cpp = self.folder / "main.cpp"

    def test_pid(self):
        for value, expected in [("1002", "P1002"), (" p1002 ", "P1002"),
                                ("cf1a", "CF1A"), ("AT_abc123_a", "AT_abc123_a")]:
            self.assertEqual(normalize_pid(value), expected)
        for value in ("../P1002", "", "A", "P1?x=2", "/tmp/1", "P1\\fake"):
            with self.assertRaises(ValueError):
                normalize_pid(value)

    def test_filter_and_verify(self):
        client = Client()
        raw = dict(fixture(), totalAccepted=1, totalSubmit=2, provider={})
        with patch.object(client, "get", return_value={"data": {"problem": raw}}):
            self.assertEqual(client.problem("P1002"), fixture())
            with self.assertRaises(ValueError):
                client.problem("P1003")

    def test_create_and_repeat(self):
        generate(self.root, self.problem)
        text = self.md.read_text()
        note = self.note.read_text()
        for doc in (text, note):
            self.assertIn('---\ntitle: P1002\ntags:\n  - Luogu\n  - 动态规划 DP\ndifficulty: "普及−"', doc)
            self.assertNotIn("2002", doc)
        for part in ("status: 未阅读", "题目背景", "正文 $x$", "输入格式", "输出格式",
                     "1 2 \n```", "````\n```\n````", "数据范围", "[笔记](note.md)"):
            self.assertIn(part, text)
        self.assertNotIn("status:", note)
        self.assertIn("[题目](P1002.md)", note)
        self.assertIn("# P1002 示例\n\n[洛谷原题](https://www.luogu.com.cn/problem/P1002) ｜ "
                      "[查看题解](https://www.luogu.com.cn/problem/solution/P1002)", text)
        self.assertNotIn("查看题解", note)
        self.assertEqual(self.cpp.read_bytes(), b"")
        self.assertEqual(list(self.root.iterdir()), [self.folder])
        self.assertEqual(set(self.folder.iterdir()), {self.md, self.note, self.cpp})
        self.assertRegex(text, r"<!-- luogu:[0-9a-f]{64} -->")
        self.assertNotIn("<!-- luogu:", note)
        self.assertEqual(self.problem["alternative"]["description"], "Original")
        self.assertEqual(self.problem["limits"], fixture()["limits"])
        generate(self.root, self.problem)
        self.assertEqual(text, self.md.read_text())
        self.assertEqual(note, self.note.read_text())

    def test_refresh_preserves_user_work(self):
        generate(self.root, self.problem)
        text = self.md.read_text().replace("未阅读", "已完成").replace("tags:", "tags:\n  - 自定义")
        self.md.write_text(text + "\n补充\n")
        note = self.note.read_text() + "\n学习记录\n"
        self.note.write_text(note)
        self.cpp.write_text("int main() {}")
        self.problem["statement"]["description"] = "新版"
        generate(self.root, self.problem)
        def without_digest(doc):
            return re.sub(r"<!-- luogu:[0-9a-f]{64} -->", "", doc)

        self.assertEqual(without_digest(self.md.read_text()),
                         without_digest(text).replace("正文 $x$", "新版") + "\n补充\n")
        self.problem["statement"]["description"] = "再次更新"
        generate(self.root, self.problem)
        self.assertIn("再次更新", self.md.read_text())
        self.assertEqual(self.note.read_text(), note)
        self.assertEqual(self.cpp.read_text(), "int main() {}")

    def test_edited_statement(self):
        generate(self.root, self.problem)
        edited = self.md.read_text().replace("正文", "手改")
        self.md.write_text(edited)
        self.problem["statement"]["description"] = "新版"
        with redirect_stderr(StringIO()) as err:
            generate(self.root, self.problem)
        self.assertIn("保留正文", err.getvalue())
        self.assertEqual(self.md.read_text(), edited)

    def test_old_directory(self):
        self.folder.mkdir()
        self.md.write_text("---\nstatus: 正在完成\ntags:\n    - 自定义\n---\n旧题面")
        with redirect_stderr(StringIO()):
            generate(self.root, self.problem)
        text = self.md.read_text()
        self.assertIn("正在完成", text)
        self.assertIn("    - 自定义\n    - Luogu", text)
        self.assertIn("旧题面", text)
        self.assertTrue(self.note.exists() and self.cpp.exists())

    def test_custom_directory(self):
        dest = self.root / "专题" / "动态规划 1"
        with patch("luogu.ROOT", self.root.parent / "tool"), \
                patch("sys.argv", ["luogu.py", "P1002", "-d", str(dest), "P1003"]), \
                patch.object(Client, "problem", side_effect=[fixture(), dict(fixture(), pid="P1003")]), \
                patch.object(Client, "metadata", side_effect=[CONFIG, TAGS] * 2):
            self.assertEqual(main(), 0)
        self.assertEqual({p.name for p in dest.iterdir()}, {"P1002", "P1003"})
        for folder in dest.iterdir():
            self.assertEqual({p.name for p in folder.iterdir()},
                             {folder.name + ".md", "note.md", "main.cpp"})

    def test_interactive_directory(self):
        with patch("builtins.input", return_value='P1002 P1003 -d "专题 1/树"'):
            args = parse_args([])
        self.assertEqual(args.dir, Path("专题 1/树"))
        self.assertEqual(args.pids, ["P1002", "P1003"])
        with patch("builtins.input", return_value="P1002"):
            self.assertEqual(parse_args(["--dir", "~/练习"]).dir, Path.home() / "练习")

    def test_legacy_cache_ignored(self):
        cache = self.root / ".luogu/P1002.json"
        cache.parent.mkdir()
        cache.write_text("old data")
        generate(self.root, self.problem)
        self.assertEqual(cache.read_text(), "old data")
        self.assertTrue(self.md.is_file())

    def test_failed_write_removes_temp_file(self):
        generate(self.root, self.problem)
        before = {f: f.read_bytes() for f in self.folder.iterdir()}
        self.problem["statement"]["description"] = "新版"
        with patch.object(Path, "replace", side_effect=OSError("写入失败")):
            with self.assertRaises(OSError):
                generate(self.root, self.problem)
        self.assertEqual(before, {f: f.read_bytes() for f in self.folder.iterdir()})

    def test_unknown_metadata(self):
        with redirect_stderr(StringIO()) as err:
            p = process(fixture(), {}, {})
        self.assertTrue(err.getvalue())
        self.assertEqual(p["algorithmTags"], [])
        self.assertIsNone(p["difficultyName"])

    def test_bad_content(self):
        for data in [dict(fixture(), content=None, contenu=None),
                     dict(fixture(), samples=[["one"]])]:
            with self.assertRaises(ValueError):
                process(data, CONFIG, TAGS)

    def test_batch_continues_after_failure(self):
        with patch("luogu.ROOT", self.root.parent / "tool"), \
                patch("sys.argv", ["luogu.py", "-d", str(self.root), "P1", "1002"]), \
                patch.object(Client, "problem", side_effect=[OSError("失败"), fixture()]), \
                patch.object(Client, "metadata", side_effect=[CONFIG, TAGS]), \
                redirect_stderr(StringIO()):
            self.assertEqual(main(), 1)
        self.assertFalse((self.root / "P1").exists())
        self.assertTrue(self.md.is_file())

    def invoke(self, *args, metadata=None, training=None):
        out, err = StringIO(), StringIO()
        with patch("luogu.ROOT", self.root), patch("sys.argv", ["luogu.py", *args]), \
                patch.object(Client, "problem", side_effect=lambda pid: dict(fixture(), pid=pid)) as fetch, \
                patch.object(Client, "metadata", side_effect=metadata or {"config": CONFIG, "tags": TAGS}.get), \
                patch.object(Client, "training", return_value=training,
                             side_effect=training if callable(training) else None), \
                redirect_stdout(out), redirect_stderr(err):
            code = main()
        return code, out.getvalue(), err.getvalue(), [c.args[0] for c in fetch.call_args_list]

    def test_links_commas_and_summary(self):
        status, out, _, calls = self.invoke("1002,p1002，1003",
                                           "https://www.luogu.com.cn/problem/P1002?x=1#top")
        self.assertEqual(status, 0)
        self.assertEqual(calls, ["P1002", "P1003"])
        self.assertIn("成功 2 | 跳过 0 | 警告 0 | 失败 0 | 去重 2", out)
        for url in ("https://other.example/problem/P1", "https://www.luogu.com.cn/problem/../P1"):
            with self.assertRaises(ValueError):
                normalize_pid(url)

    def test_solution_only_opens_one_page(self):
        with patch("webbrowser.open_new_tab", return_value=True) as browser, \
                patch("luogu.Client", side_effect=AssertionError("意外联网")):
            for args in [("-s", "1002"), ("P1002", "--solution"),
                         ("-s", "https://www.luogu.com.cn/problem/P1002")]:
                browser.reset_mock()
                self.assertEqual(self.invoke(*args)[0], 0)
                browser.assert_called_once_with("https://www.luogu.com.cn/problem/solution/P1002")
            browser.reset_mock()
            for args in [("-s",), ("-s", "1002,1003"), ("-s", "-f", "100"),
                         ("-s", "1002", "-u"), ("-s", "1002", "--add-solution-links"),
                         ("-s", "https://www.luogu.com.cn/training/112")]:
                with self.assertRaises(SystemExit) as exc:
                    self.invoke(*args)
                self.assertEqual(exc.exception.code, 2)
            browser.assert_not_called()
            browser.return_value = False
            code, _, err, _ = self.invoke("-s", "1002")
            self.assertEqual(code, 1)
            self.assertIn("/problem/solution/P1002", err)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_bulk_solution_links(self):
        self.folder.mkdir()
        self.md.write_bytes(b"---\r\nstatus: custom\r\n---\r\n# P1002 task\r\n\r\nbody")
        self.note.write_text("personal")
        self.cpp.write_text("my code")
        before = self.md.read_bytes()
        other = self.root / "topic"
        other.mkdir()
        (other / "P1002").symlink_to(self.folder, target_is_directory=True)
        for pid, filename in [("P1194", "P194.md"), ("P1802", "P1802")]:
            folder = self.root / pid
            folder.mkdir()
            (folder / filename).write_text(f"# {pid} 例题\n\n旧题面")
        with patch("luogu.Client", side_effect=AssertionError("意外联网")), \
                patch("webbrowser.open_new_tab") as browser:
            code, out, _, _ = self.invoke("--add-solution-links")
            self.assertEqual(code, 0)
            self.assertIn("已补齐 3", out)
            self.assertEqual(self.md.read_bytes().replace(
                ("\r\n\r\n" + problem_links("P1002")).encode(), b""), before)
            self.assertIn(problem_links("P1194"), (self.root / "P1194/P194.md").read_text())
            self.assertIn(problem_links("P1802"), (self.root / "P1802/P1802").read_text())
            self.assertEqual(self.note.read_text(), "personal")
            self.assertEqual(self.cpp.read_text(), "my code")
            self.assertIn("已补齐 0 | 已有链接 3", self.invoke("--add-solution-links")[1])
            browser.assert_not_called()

    def test_solution_migration_keeps_checksum_protection(self):
        import hashlib
        before = "# P1002 示例\n\n[洛谷原题](https://www.luogu.com.cn/problem/P1002)\n\n正文"
        marker = hashlib.sha256(before.encode()).hexdigest()
        old = f"{before}\n\n<!-- luogu:{marker} -->\n\n个人内容\n"
        with self.assertRaises(ValueError):
            with_solution_link(old.replace("正文", "手改"), "P1002")
        new = with_solution_link(old, "P1002")
        self.assertEqual(new.count("[洛谷原题]"), 1)
        self.folder.mkdir()
        self.md.write_text(new)
        generate(self.root, self.problem)
        self.assertIn("正文 $x$", self.md.read_text())
        self.assertIn("个人内容", self.md.read_text())
        self.assertEqual(self.md.read_text().count("[查看题解]"), 1)

    def test_solution_migration_skips_ambiguous_files(self):
        self.folder.mkdir()
        self.md.write_text("# P10020 其他题")
        folder = self.root / "P1003"
        folder.mkdir()
        (folder / "P1003.md").symlink_to(self.md)
        code, out, _, _ = self.invoke("--add-solution-links")
        self.assertEqual(code, 3)
        self.assertIn("需检查 2", out)
        self.assertEqual(self.md.read_text(), "# P10020 其他题")

    def test_recursive_skip_and_update(self):
        folder = self.root / "专题" / "树" / "P1002"
        folder.mkdir(parents=True)
        (folder / "main.cpp").write_text("my code")
        code, out, _, calls = self.invoke("1002")
        self.assertEqual((code, calls), (0, []))
        self.assertIn(str(folder), out)
        self.assertEqual(self.invoke("1002", "-u", "-t")[0], 0)
        self.assertEqual((folder / "main.cpp").read_text(), "my code")
        self.assertTrue((folder / "test/1.in").exists())
        self.assertFalse(self.folder.exists())
        other = self.root / "另一专题"
        self.assertEqual(self.invoke("1002", "-d", str(other))[-1], [])
        self.assertFalse(other.exists())

    def test_ambiguous_update(self):
        self.folder.mkdir()
        target = self.root / "专题"
        (target / "P1002").mkdir(parents=True)
        code, _, err, calls = self.invoke("-u", "P1002")
        self.assertEqual((code, calls), (1, []))
        self.assertIn("多个副本", err)
        code, _, err, _ = self.invoke("-u", "P1002", "-d", str(target))
        self.assertEqual(code, 3)  # 指定副本已更新，题单仍有两个真实目录。
        self.assertIn("目录冲突", err)
        self.assertTrue((target / "P1002/P1002.md").exists())
        self.assertFalse(self.md.exists())

    def test_partial_success(self):
        code, out, err, _ = self.invoke("1002", metadata=lambda table: {})
        self.assertEqual(code, 3)
        self.assertIn("警告 1", out)
        self.assertIn("难度无法核实", err)
        self.assertTrue(self.md.exists())

    def test_training_and_existing_chapter(self):
        existing = self.root / "[动态规划 1 动态规划的引入]"
        existing.mkdir()
        training = ("【动态规划1】动态规划的引入", ["P1002", "P1003", "P1002"])
        code, out, _, calls = self.invoke("-f", "211", training=training)
        self.assertEqual((code, calls), (0, ["P1002", "P1003"]))
        self.assertIn("去重 1", out)
        self.assertTrue((existing / "P1002/P1002.md").exists())
        self.assertEqual(self.invoke("https://www.luogu.com.cn/training/211", training=training)[-1], [])
        self.assertEqual(chapter_dir(self.root, "【图论2-1】树").name, "[图论2-1 树]")
        other = self.root / "[动态规划 2] 线性状态动态规划"
        other.mkdir()
        self.assertEqual(chapter_dir(self.root, "【动态规划2】线性状态动态规划"), other)
        self.assertEqual(chapter_dir(self.root, "../../unsafe").parent, self.root)

    def test_training_response(self):
        client = Client()
        training = {"id": 100, "type": 1, "name": "示例", "problemCount": 2,
                    "problems": [{"pid": "B2002"}, {"pid": "P1001"}]}
        with patch.object(client, "get", return_value={"data": {"training": training}}) as request:
            self.assertEqual(client.training("https://www.luogu.com.cn/training/100#problems"),
                             ("示例", ["B2002", "P1001"]))
            request.assert_called_once_with("/training/100")
            training["problemCount"] = 3
            with self.assertRaises(ValueError):
                client.training("100")

    def test_training_link_and_repeat(self):
        generate(self.root, self.problem)
        self.cpp.write_text("my code")
        training = ("【算法1-7】搜索", ["P1002"])
        link = self.root / "[算法1-7 搜索]" / "P1002"
        code, out, _, calls = self.invoke("-f", "112", training=training)
        self.assertEqual((code, calls), (0, []))
        self.assertIn("创建软链接 1", out)
        self.assertEqual(link.readlink(), Path("../P1002"))
        self.assertTrue((link / "main.cpp").samefile(self.cpp))
        before = link.lstat().st_ino
        code, out, _, calls = self.invoke("-f", "112", training=training)
        self.assertEqual((code, calls), (0, []))
        self.assertIn("创建软链接 0 | 失效链接 0", out)
        self.assertEqual(link.lstat().st_ino, before)
        self.assertEqual(index_folders(self.root)["P1002"], [self.folder])
        self.assertEqual(self.invoke("-u", "1002")[0], 0)
        self.assertEqual(self.invoke("-f", "112", "-u", "-t", training=training)[0], 0)
        self.assertTrue((link / "test/1.in").samefile(self.folder / "test/1.in"))
        self.assertEqual(self.cpp.read_text(), "my code")

    def test_multiple_trainings_one_download(self):
        def training(tid):
            return ("【专题】" + tid, ["P1002"])

        code, out, _, calls = self.invoke("-f", "100", "-f", "101", "-f", "102",
                                          "-u", training=training)
        self.assertEqual((code, calls), (0, ["P1002"]))
        self.assertIn("创建软链接 2", out)
        real = self.root / "[专题 100]" / "P1002"
        self.assertFalse(real.is_symlink())
        for name in ("[专题 101]", "[专题 102]"):
            link = self.root / name / "P1002"
            self.assertEqual(link.readlink(), Path("../[专题 100]/P1002"))
            self.assertTrue(link.samefile(real))

    def test_invalid_training_links(self):
        target = self.root / "[搜索]"
        target.mkdir()
        self.folder.mkdir()
        wrong = self.root / "P1234"
        wrong.mkdir()
        for pid, path in [("P1002", "../missing"), ("P1003", "../P1234"), ("P1004", "P1004")]:
            (target / pid).symlink_to(path, target_is_directory=True)
        training = ("搜索", ["P1002", "P1003", "P1004"])
        code, out, err, calls = self.invoke("-f", "112", training=training)
        self.assertEqual((code, calls), (3, []))
        self.assertIn("失效链接 3", out)
        self.assertIn("已保留原链接", err)
        self.assertEqual((target / "P1002").readlink(), Path("../missing"))

    def test_training_custom_path_and_conflicts(self):
        generate(self.root, self.problem)
        training = ("搜索", ["P1002"])
        dest = self.root / "专题" / "搜索"
        code, _, _, calls = self.invoke("-f", "112", "-d", str(dest), training=training)
        self.assertEqual((code, calls), (0, []))
        self.assertEqual((dest / "P1002").readlink(), Path("../../P1002"))
        (self.root / "副本" / "P1002").mkdir(parents=True)
        code, _, err, calls = self.invoke("-f", "112", training=training)
        self.assertEqual((code, calls), (1, []))
        self.assertIn("多个真实副本", err)
        target = self.root / "[搜索]"
        target.mkdir()
        (target / "P1002").write_text("existing file")
        self.assertEqual(self.invoke("-f", "112", training=training)[0], 1)
        self.assertEqual((target / "P1002").read_text(), "existing file")

    def test_chapter_pagination(self):
        pages = [{"data": {"type": "srqc-jc", "trainings": {
            "count": 2, "result": [{"id": i, "name": str(i)}]}}} for i in (100, 101)]
        with patch.object(Client, "get", side_effect=pages):
            self.assertEqual(Client().chapters("srqc-jc"), {100: "100", 101: "101"})

    def test_limits_and_samples(self):
        raw = fixture()
        raw["limits"]["time"].append(2000)
        p = process(raw, CONFIG, TAGS)
        generate(self.root, p, samples=True)
        text = self.md.read_text()
        self.assertIn("[洛谷原题](https://www.luogu.com.cn/problem/P1002)", text)
        self.assertIn("1000–2000 ms", text)
        self.assertIn("128000 KB", text)
        folder = self.folder / "test"
        self.assertEqual((folder / "1.in").read_bytes(), b"1 2 \n")
        self.assertEqual((folder / "2.out").read_bytes(), b"")
        (folder / "1.in").write_bytes(b"mine")
        p["samples"][0][1] = "changed"
        issues = []
        generate(self.root, p, samples=True, report=issues.append)
        self.assertEqual((folder / "1.in").read_bytes(), b"mine")
        self.assertEqual((folder / "1.out").read_bytes(), b"3\n")
        self.assertIn("冲突", issues[0])

    def test_retry_policy(self):
        def http(code, delay=""):
            return HTTPError("https://www.luogu.com.cn/", code, "test", {"Retry-After": delay}, None)

        with patch("luogu_tools.fetch.time.sleep") as sleep, redirect_stderr(StringIO()):
            with patch.object(Client, "_request", side_effect=[TimeoutError(), http(429, "5"), {}]):
                self.assertEqual(Client().get("/test"), {})
                self.assertEqual([c.args[0] for c in sleep.call_args_list], [1, 5])
            for code, attempts in [(403, 1), (404, 1), (503, 3)]:
                with patch.object(Client, "_request", side_effect=http(code)) as request:
                    with self.assertRaises(HTTPError):
                        Client().get("/test")
                    self.assertEqual(request.call_count, attempts)
            client = Client()
            with patch.object(Client, "_request", side_effect=http(429, "120")) as request:
                for path in ("/first", "/second"):
                    with self.assertRaises(OSError):
                        client.get(path)
                self.assertEqual(request.call_count, 1)
