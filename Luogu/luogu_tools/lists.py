"""扫描真实题目目录，检查或增量维护 Markdown 格式的四列题单。"""

import csv
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import unquote

from .directories import index_folders, statement_path
from .fetch import normalize_pid
from .generate import write_text
from .process import resolve_metadata


HEADER = ("题号", "算法标签", "难度", "完成时间")
TEMPLATE = "# 题库速览查询\n\n|题号|算法标签|难度|完成时间|\n|---|----------|---|---|\n"
LINK = re.compile(r"\[([A-Za-z]\w*)\]\((.*)\)")


def _git_context(root):
    """Git 只作交叉核对，不用提交日期推断完成时间。"""
    def git(*args):
        return subprocess.run(
            ["git", "--no-optional-locks", *args], cwd=root, timeout=5, check=True,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace",
        ).stdout

    if not any((p / ".git").exists() for p in (root, *root.parents)):
        return
    try:
        status = git("status", "--porcelain", "--untracked-files=all", "--", ".")
        changes = git("diff", "--no-ext-diff", "--no-textconv", "--name-only", "HEAD", "--", ".")
        recent = git("log", "-3", "--format=%h", "--", "*/*.md")
        print(f"Git 核对：工作区变动 {len(status.splitlines())}，与 HEAD 不同 {len(changes.splitlines())}，"
              f"近期题目提交 {'、'.join(recent.split()) or '无'}")
    except (OSError, subprocess.SubprocessError) as exc:
        print(f"Git 信息不可用，继续扫描实际目录：{exc}", file=sys.stderr)


def _cells(line):
    return re.split(r"(?<!\\)\|", line.strip())


def _destination(ref):
    match = LINK.fullmatch(ref.strip())
    if not match:
        return ""
    # 保留能正确打开题目的锚点和等价的 URL 编码。
    target = match[2].strip("<>").partition("#")[0]
    return unquote(target).removeprefix("./")


def _parse(text):
    """保留表格前后原文及每行的空白，遇到不明确的结构拒绝写入。"""
    lines = text.splitlines(keepends=True)
    headers = [i for i, line in enumerate(lines)
               if tuple(c.strip() for c in _cells(line)) == ("", *HEADER, "")]
    if len(headers) != 1 or headers[0] + 1 >= len(lines):
        raise ValueError("找不到唯一的四列题单表头")
    start = headers[0] + 1
    sep = _cells(lines[start])
    if (len(sep) != 6 or sep[0] or sep[-1] or
            not all(re.fullmatch(r":?-{3,}:?", c.strip()) for c in sep[1:-1])):
        raise ValueError("题单表格分隔行异常")
    rows = defaultdict(list)
    end = start + 1
    while end < len(lines) and lines[end].strip():
        cells = _cells(lines[end])
        if len(cells) != 6 or cells[0] or cells[-1]:
            raise ValueError(f"第 {end + 1} 行不是完整的四列表格")
        ref = cells[1].strip()
        match = LINK.fullmatch(ref)
        pid = match[1] if match else ref
        if normalize_pid(pid) != pid:
            raise ValueError(f"第 {end + 1} 行题号不规范")
        rows[pid].append(end)
        end += 1
    if any(re.match(r"^\s*\|\s*\[[A-Za-z]\w*\]\(", line) for line in lines[end:]):
        raise ValueError("题目行分散在多个区域，无法确定追加位置")
    return lines, rows, end


def _scalar(value):
    value = value.strip()
    if value.startswith('"'):
        value = json.JSONDecoder().raw_decode(value)[0]
    elif value.startswith("'") and value.endswith("'"):
        value = value[1:-1].replace("''", "'")
    else:
        value = re.split(r"\s+#", value, 1)[0].strip()
    if value in ("null", "~"):
        return ""
    if any(c in value for c in "\r\n|"):
        raise ValueError("属性包含表格分隔符或换行符")
    return value


def _fields(path, pid):
    """仅读取本库使用的标量、块列表以及简单的行内标签列表。"""
    text = path.read_text(encoding="utf-8-sig")
    fm = re.match(r"---[ \t]*\n(.*?)^---[ \t]*(?:\n|$)", text, re.M | re.S)
    if not fm and text.startswith("---"):
        raise ValueError("Front Matter 未闭合")
    fields, tags = {}, []
    in_tags = False
    for line in fm[1].splitlines() if fm else ():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        if in_tags and line.lstrip().startswith("- "):
            tags.append(_scalar(line.lstrip()[2:]))
            continue
        key, _, value = line.partition(":")
        in_tags = key == "tags"
        if key in ("title", "difficulty", "difficluty"):
            fields[key] = _scalar(value)
        elif in_tags and value.strip():
            value = value.strip()
            if value.startswith("[") and value.endswith("]"):
                tags.extend(_scalar(t) for t in next(csv.reader([value[1:-1]], skipinitialspace=True)))
            else:
                tags.append(_scalar(value))
    heading = re.search(r"^#[ \t]+([A-Za-z]\w*\d\w*)\b", text, re.M)
    if (fields.get("title") not in (None, "", pid) or (heading and heading[1] != pid)):
        raise ValueError("题面题号与目录不符")
    if not text[fm.end() if fm else 0:].strip():
        raise ValueError("题面正文为空")
    tags = [tag for tag in tags if tag and tag != "Luogu"]
    # 旧题 P2196、P2392 的属性名有拼写错误，只兼容读取，不修改原文。
    return "、".join(dict.fromkeys(tags)), fields.get("difficulty") or fields.get("difficluty", "")


def _link(pid, relative):
    if any(c in relative for c in "\r\n|<>"):
        raise ValueError("路径无法安全写入表格")
    escaped = relative.replace("%", "%25").replace("#", "%23").replace("?", "%3F")
    if re.search(r"[\s()\[\]]", escaped):
        escaped = f"<{escaped}>"
    return f"[{pid}]({escaped})"


def _natural(pid):
    return [int(s) if s.isdigit() else s for s in re.split(r"(\d+)", pid)]


def _problem_folders(root):
    # 自定义专题名（如 DP1）也可能看起来像题号。纯分组目录不计入题库。
    index = index_folders(root)
    parents = {folder.parent for paths in index.values() for folder in paths}
    for pid, paths in index.items():
        if normalize_pid(pid) != pid:
            continue
        problems = [p for p in paths if p not in parents or (p / f"{pid}.md").exists()
                    or (p / "main.cpp").exists()]
        if problems:
            yield pid, problems


def _supplement(client, pid, recent):
    if pid in recent:
        return recent[pid]
    raw = client.problem(pid)
    tags, level = resolve_metadata(raw, client.metadata("config"), client.metadata("tags"))
    return "、".join(tags), level or ""


def sync_list(root: Path, client, *, check=False, recent=None):
    """返回 0 表示已同步，3 表示有待处理项。结构或写入错误由调用方报告。"""
    path = root / "Lists.md"
    if path.is_symlink() or (path.exists() and not path.is_file()):
        raise ValueError("Lists.md 必须是普通文件")
    original = path.read_bytes() if path.exists() else None
    bom = "\ufeff" if original and original.startswith(b"\xef\xbb\xbf") else ""
    text = original.decode("utf-8-sig") if original is not None else TEMPLATE
    lines, rows, end = _parse(text)
    _git_context(root)
    folders = dict(_problem_folders(root))
    counts = Counter()
    additions = {}
    verified = {}
    newline = "\r\n" if "\r\n" in text else "\n"
    issues = []

    def issue(kind, message):
        counts[kind] += 1
        issues.append(f"{kind}：{message}")

    for pid in sorted(rows.keys() | folders.keys(), key=_natural):
        indices = rows.get(pid, [])
        matches = folders.get(pid, [])
        if len(indices) > 1:
            issue("重复记录", f"{pid} 位于行 {[i + 1 for i in indices]}")
        if len(matches) > 1:
            issue("目录冲突", f"{pid} 存在多个真实目录：{'、'.join(map(str, matches))}")
        if len(indices) > 1 or len(matches) > 1:
            continue
        if not matches:
            issue("失效链接", f"{pid} 找不到真实目录，保留原记录")
            continue
        try:
            md = statement_path(matches[0], pid)
        except (ValueError, OSError) as exc:
            issue("题面异常", f"{pid} {exc}")
            continue
        if md.is_symlink() or not md.is_file():
            issue("失效链接" if indices else "题面异常", f"{pid} 缺少常规题面文件 {md}")
            continue
        try:
            tags, level = _fields(md, pid)
            relative = md.relative_to(root).as_posix()
            link = _link(pid, relative)
        except (ValueError, OSError) as exc:
            issue("题面异常", f"{pid} {exc}")
            continue

        line = lines[indices[0]] if indices else ""
        cells = _cells(line) if indices else ["", link, "", "", "", ""]
        old_ref, old_tags, old_level = (v.strip() for v in cells[1:4])
        if not check and (not (tags or old_tags) or not (level or old_level)):
            try:
                extra_tags, extra_level = _supplement(client, pid, recent or {})
                tags, level = tags or extra_tags, level or extra_level
            except (OSError, ValueError, KeyError, TypeError) as exc:
                print(f"{pid} 官网核实失败：{exc}", file=sys.stderr)

        if indices:
            if _destination(old_ref) != relative:
                counts["修复链接"] += 1
                cells[1] = cells[1].replace(old_ref, link)
                print(f"{pid} {'待修复' if check else '修复'}链接 → {relative}")
        for col, label, value in [(2, "算法标签", tags), (3, "难度", level)]:
            saved = cells[col].strip()
            if not saved:
                if not value or any(c in value for c in "|\r\n"):
                    issue("缺失字段", f"{pid} {label}")
                else:
                    cells[col] = value
                    if indices:
                        counts["补齐字段"] += 1
                        print(f"{pid} {'待补齐' if check else '补齐'}{label} → {value}")
            elif value and saved.replace("−", "-") != value.replace("−", "-"):
                issue("属性冲突", f"{pid} {label}，题单为「{saved}」，题面为「{value}」，保留题单")
        rendered = "|".join(cells)
        verified[pid] = md
        if indices:
            lines[indices[0]] = line.replace(line.strip(), rendered, 1)
        else:
            additions[pid] = rendered + newline
            counts["新增记录"] += 1
            print(f"{'缺失' if check else '新增'} {pid} → {relative}")

    if additions:
        if not lines[end - 1].endswith("\n"):
            lines[end - 1] += newline
        lines[end:end] = additions.values()
    updated = "".join(lines)
    final_lines, after, _ = _parse(updated)
    expected = {pid: len(indices) for pid, indices in rows.items()}
    expected.update(dict.fromkeys(additions, 1))
    if {pid: len(indices) for pid, indices in after.items()} != expected:
        raise ValueError("题单题号或行数校验失败")
    for pid, md in verified.items():
        ref = _cells(final_lines[after[pid][0]])[1]
        if _destination(ref) != md.relative_to(root).as_posix() or not md.is_file() or md.is_symlink():
            raise ValueError(f"{pid} 相对链接校验失败")
    changed = original is None or updated != text
    if changed and not check:
        if path.is_symlink() or (path.read_bytes() if path.exists() else None) != original:
            raise ValueError("运行期间 Lists.md 被修改，请重新同步")
        write_text(path, bom + updated)

    for message in issues:
        print(message, file=sys.stderr)
    keys = ("新增记录", "修复链接", "补齐字段", "重复记录", "目录冲突", "失效链接", "属性冲突", "题面异常", "缺失字段")
    state = "已更新" if changed else "无改动"
    if check:
        state = "仅检查，待同步" if changed else "仅检查"
    print(f"Lists.md（{state}） 题号 {len(folders)} | " + " | ".join(f"{k} {counts[k]}" for k in keys))
    return 3 if issues or (check and changed) else 0
