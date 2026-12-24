"""批量获取洛谷题目，例如 python3 Luogu/luogu.py P1001 P1002。"""

import argparse
import os
import re
import shlex
import sys
from collections import Counter
from pathlib import Path

if __name__ == "__main__":
    sys.dont_write_bytecode = True

from luogu_tools.directories import (
    InvalidLink, chapter_dir, destination, index_folders, training_entry,
)
from luogu_tools.fetch import Client, normalize_pid
from luogu_tools.generate import generate
from luogu_tools.lists import sync_list
from luogu_tools.layout import settings
from luogu_tools.paths import absolute, local_path
from luogu_tools.process import process
from luogu_tools.solutions import add_solution_links, open_solution

ROOT = Path(__file__).resolve().parent
ERRORS = (OSError, ValueError, KeyError, TypeError)


def split_entry(entry):
    # Windows 的反斜杠是路径分隔符，包括 UNC 开头的两个反斜杠。
    lexer = shlex.shlex(entry, posix=True)
    lexer.whitespace_split = True
    lexer.commenters = ""
    if os.name == "nt" or re.search(r"[a-zA-Z]:\\|\\\\", entry):
        lexer.escape = ""
    return list(lexer)


def path_argument(value):
    if not value.strip():
        raise argparse.ArgumentTypeError("路径不能为空")
    return Path(value)


def parse_args(argv):
    parser = argparse.ArgumentParser(
        description="按默认或自定义模板生成洛谷练习目录。单题默认跳过已有题目，题单为跨目录的已有题目创建相对软链接。",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""示例
  python3 Luogu/luogu.py P1002，1003 -d "Luogu/练习 1"
  python3 Luogu/luogu.py https://www.luogu.com.cn/problem/P1001 -u -t
  python3 Luogu/luogu.py P1002 -c default.json -t
  python3 Luogu/luogu.py -w "~/练习/Luogu" --check-list
  python3 Luogu/luogu.py --list
  python3 Luogu/luogu.py -f 100 -t
  python3 Luogu/luogu.py https://www.luogu.com.cn/training/207
  python3 Luogu/luogu.py P2392 -s
  python3 Luogu/luogu.py --add-solution-links
  python3 Luogu/luogu.py --check-list
  python3 Luogu/luogu.py --sync-list

在题库内新增、更新题目或创建题单软链接后，统一维护一次 Lists.md。
退出码  0 成功或已跳过，1 有失败，2 参数错误，3 有警告但无失败""",
    )
    parser.add_argument("pids", nargs="*", metavar="题号", help="题号、题目或官方题单链接，支持空格和中英文逗号")
    parser.add_argument("-w", "--workspace", type=path_argument, metavar="题库",
                        help="本次题库根目录，覆盖配置中的 workspace，支持获取和本地维护")
    parser.add_argument("-d", "--dir", type=path_argument, metavar="父目录",
                        help="指定题目文件夹的父目录，相对路径从当前工作目录计算")
    parser.add_argument("-c", "--config", type=path_argument, metavar="JSON",
                        help="指定题库与模板配置，默认查找仓库根目录的 luogu.json")
    parser.add_argument("-u", "--update", action="store_true", help="原地更新已有题目，保留人工修改")
    parser.add_argument("-t", "--test", action="store_true", help="将官网样例另存为 test/1.in、1.out 等")
    parser.add_argument("-f", "--training", action="append", default=[], metavar="题单",
                        help="洛谷官方题单编号或链接，可多次指定")
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--list", action="store_true", help="仅列出《深入浅出》基础篇和进阶篇题单")
    actions.add_argument("--check-list", action="store_true", help="只读检查本地 Lists.md，不联网、不写入")
    actions.add_argument("--sync-list", action="store_true", help="同步本地 Lists.md，保留人工内容和完成时间")
    actions.add_argument("-s", "--solution", action="store_true", help="仅在默认浏览器打开一道题的题解列表")
    actions.add_argument("--add-solution-links", action="store_true",
                         help="离线补齐已有题面的题解链接，可用 -d 指定扫描目录")
    args = parser.parse_intermixed_args(argv)
    if not (args.pids or args.training or args.list or args.add_solution_links or args.solution
            or args.sync_list or args.check_list):
        try:
            entry = input('请输入题号或题单链接，可附加 -w "题库"、-d "父目录"、-u、-t、-f、-s 等选项：')
            args = parser.parse_intermixed_args([*argv, *split_entry(entry)])
        except EOFError:
            parser.error("未提供题号或题单")
        except ValueError as exc:
            parser.error(str(exc))
    args.pids = [v for item in args.pids for v in re.split(r"[,，\s]+", item) if v]
    if (args.config or args.workspace) and (args.list or args.solution):
        parser.error("--list 和 -s 不读取题库或配置，不可与 -w、-c 混用")
    if args.list or args.sync_list or args.check_list:
        if args.pids or args.training or args.update or args.test or args.dir:
            parser.error("查看或维护题单时不可指定题号、题单、-d、-u 或 -t")
        return args
    if args.solution:
        if len(args.pids) != 1 or args.training or args.update or args.test or args.dir:
            parser.error("-s 只接受一个题号或原题链接，不能与获取选项混用")
        try:
            args.pids[0] = normalize_pid(args.pids[0])
        except ValueError as exc:
            parser.error(str(exc))
    if args.add_solution_links and (args.pids or args.training or args.update or args.test):
        parser.error("--add-solution-links 只能配合 -w、-c 或 -d 使用")
    if not (args.pids or args.training or args.list or args.add_solution_links):
        parser.error("未提供题号或题单")
    if args.dir:
        try:
            args.dir = local_path(args.dir)
        except ValueError as exc:
            parser.error(str(exc))
    return args


def jobs(client, args, directory, counts):
    """同一题单目录内去重，不同题单各保留一个入口。"""
    seen = set()
    inputs = [(v, "://" in v and "/training/" in v) for v in args.pids]
    inputs.extend((value, True) for value in args.training)
    for value, is_training in inputs:
        try:
            if is_training:
                name, pids = client.training(value)
                target = directory if args.dir else chapter_dir(directory, name)
                print(f"题单 {name}（{len(pids)} 题） → {target}")
            else:
                pids, target = [normalize_pid(value)], directory
        except ERRORS as exc:
            counts["失败"] += 1
            print(f"✗ {value} 获取失败，{exc}", file=sys.stderr)
            continue
        for pid in pids:
            key = (pid, target if is_training else None)
            if key in seen:
                counts["去重"] += 1
                continue
            seen.add(key)
            yield pid, target, is_training


def run(client, args, root, layout):
    directory = absolute(args.dir, Path.cwd()) if args.dir else root
    in_workspace = directory.is_relative_to(root)
    # 外部目录即使是题库的上级，也不能借 -u 更新题库中的同号原件。
    index = index_folders(root) if in_workspace else index_folders(directory, exclude=root)
    counts = Counter()
    fetched = {}
    for pid, target, is_training in jobs(client, args, directory, counts):
        try:
            matches = index[pid]
            created = False
            if is_training:
                real, created = training_entry(pid, target, matches)
                if real is not None:
                    matches = [real]
                if created:
                    counts["创建软链接"] += 1
                    print(f"↗ {target / pid} → {real}")
            update = args.update and pid not in fetched
            parent, reason = destination(pid, target, matches, update, bool(args.dir))
            if parent is None:
                if not created or update:
                    counts["跳过"] += 1
                    print(f"↷ {pid} {reason}")
                continue
            issues = []
            raw = client.problem(pid)
            problem = process(raw, client.metadata("config"), client.metadata("tags"), issues.append)
            folder = generate(parent, problem, samples=args.test, report=issues.append, layout=layout)
            fetched[pid] = ("、".join(problem["algorithmTags"]), problem["difficultyName"] or "")
            if folder not in index[pid]:
                index[pid].append(folder)
            counts["警告" if issues else "成功"] += 1
            level = problem["difficultyName"] or "难度未知"
            print(f"{'!' if issues else '✓'} {pid} {problem['name']}（{level}） → {folder}", flush=True)
            for issue in dict.fromkeys(issues):
                print(f"  {pid} 警告：{issue}", file=sys.stderr)
        except InvalidLink as exc:
            counts["失效链接"] += 1
            print(f"! {pid} 失效链接，{exc}", file=sys.stderr)
        except ERRORS as exc:
            counts["失败"] += 1
            print(f"✗ {pid} 获取失败，{exc}", file=sys.stderr)

    keys = ("成功", "跳过", "警告", "失败", "去重", "创建软链接", "失效链接")
    print(" | ".join(f"{key} {counts[key]}" for key in keys))
    list_status = 0
    if in_workspace and (fetched or counts["创建软链接"]):
        list_status = maintain_list(root, client, recent=fetched)
    if counts["失败"]:
        return 1
    return list_status or (3 if counts["警告"] or counts["失效链接"] else 0)


def maintain_list(root, client, **options):
    try:
        if not options.get("check"):
            root.mkdir(parents=True, exist_ok=True)
        return sync_list(root, client, **options)
    except ERRORS as exc:
        print(f"Lists.md 维护失败，已保留题目文件：{exc}", file=sys.stderr)
        return 1


def main():
    args = parse_args(sys.argv[1:])
    try:
        if args.solution:
            open_solution(args.pids[0])
            return 0
        if args.list:
            client = Client()
            for title, category in [("基础篇", "srqc-jc"), ("进阶篇", "srqc-jj")]:
                print("深入浅出" + title)
                for tid, name in client.chapters(category).items():
                    print(f"  {tid}  {name}")
            return 0

        root, layout = settings(ROOT, args.config, args.workspace,
                                maintenance=args.check_list or args.sync_list or args.add_solution_links)
        if args.add_solution_links:
            return add_solution_links(args.dir or root)
        if args.check_list or args.sync_list:
            print(f"题库 → {root}")
            return maintain_list(root, None if args.check_list else Client(), check=args.check_list)
        return run(Client(), args, root, layout)
    except ERRORS as exc:
        print(f"操作失败，{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    # Windows 重定向到旧代码页时，进度符号不能导致下载中断。
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    sys.exit(main())
