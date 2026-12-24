"""生成洛谷练习目录。只更新可确认来自上次下载的题面正文。"""

import hashlib
import json
import re
from pathlib import Path
from tempfile import NamedTemporaryFile

from .fetch import normalize_pid
from .process import warn


MARKER = re.compile(r"\n\n<!-- luogu:([0-9a-f]{64}) -->(?=\n|$)")


def digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def solution_url(pid):
    return f"https://www.luogu.com.cn/problem/solution/{pid}"


def problem_links(pid):
    return (f"[洛谷原题](https://www.luogu.com.cn/problem/{pid}) ｜ "
            f"[查看题解]({solution_url(pid)})")


def _sample(text):
    # 只补齐围栏需要的换行，保留样例中的空格和空行。
    longest = max((len(s) for s in re.findall(r"`+", text)), default=0)
    fence = "`" * max(3, longest + 1)
    if not text.endswith("\n"):
        text += "\n"
    return f"{fence}\n{text}{fence}"


def statement(p, *, include_source=True):
    content = p["statement"]
    parts = [f"# {p['pid']} {p['name']}"]
    if include_source:
        parts.append(problem_links(p["pid"]))
        if p["limitLines"]:
            parts.append("\n".join(p["limitLines"]))
    for field, label in [("background", "题目背景"), ("description", "题目描述"),
                         ("formatI", "输入格式"), ("formatO", "输出格式")]:
        if content.get(field):
            parts.extend(["## " + label, content[field].strip("\n")])
    for i, (sample_in, sample_out) in enumerate(p["samples"], 1):
        parts.extend([f"## 输入输出样例 #{i}", f"### 输入 #{i}", _sample(sample_in),
                      f"### 输出 #{i}", _sample(sample_out)])
    if content.get("hint"):
        parts.extend(["## 说明/提示", content["hint"].strip("\n")])
    return "\n\n".join(parts).replace("\r\n", "\n")


def _refresh(path, body, p, report):
    new = statement(p)
    # 只记录正文校验值。标记之后的链接和个人补充不参与校验。
    marker = MARKER.search(body)
    if marker and digest(body[:marker.start()]) == marker[1]:
        tail = body[marker.end():]
    elif not body.strip():
        tail = ""
    elif not marker:
        # 旧版未标记的正文仅在能与官网内容对应时接管。
        for candidate in (new, statement(p, include_source=False)):
            if body == candidate or body.startswith(candidate + "\n"):
                tail = body[len(candidate):]
                break
        else:
            report(f"{path} 无法确认原题面未被修改，保留正文，请与官网核对")
            return body
    else:
        report(f"{path} 有本地修改，保留正文，请与官网核对")
        return body
    return f"{new}\n\n<!-- luogu:{digest(new)} -->{tail}"


def _tag(name):
    if re.fullmatch(r"[a-zA-Z\u4e00-\u9fff][\w /-]*", name) and name.lower() not in {
        "true", "false", "null", "no", "yes", "on", "off"
    }:
        return name
    return json.dumps(name, ensure_ascii=False)


def _merge_tags(lines, start, tags, report):
    if lines[start].strip() != "tags:":
        report("保留自定义的行内 tags，请核对标签")
        return
    end = start + 1
    indent = "  "
    present = set()
    while end < len(lines):
        match = re.match(r"^( *)-\s+(.+)", lines[end])
        if not match:
            break
        indent = match[1]
        present.add(match[2].strip().strip("\"'"))
        end += 1
    lines[end:end] = [indent + "- " + _tag(t) for t in tags if t not in present]


def _properties(old, p, is_note, report):
    """保留现有 YAML 和人工标签，按本库的列表格式补齐缺失项。"""
    lines = old.splitlines()
    keys = {line.split(":", 1)[0]: i for i, line in enumerate(lines)
            if re.match(r"^[\w-]+:", line)}
    if "title" not in keys:
        lines.append("title: " + p["pid"])
    if "tags" not in keys:
        keys["tags"] = len(lines)
        lines.append("tags:")
    level = p["difficultyName"]
    difficulty = "difficulty: " + (json.dumps(level, ensure_ascii=False) if level else "")
    if "difficulty" not in keys:
        lines.append(difficulty)
    elif level and "#" not in lines[keys["difficulty"]]:
        lines[keys["difficulty"]] = difficulty
    if not is_note and "status" not in keys:
        lines.append("status: 未阅读")
    _merge_tags(lines, keys["tags"], ["Luogu", *p["algorithmTags"]], report)
    return "---\n" + "\n".join(lines) + "\n---\n\n"


def _document(path, p, is_note, report):
    old = path.read_text(encoding="utf-8") if path.exists() else ""
    properties, body = "", old
    if old.startswith("---\n"):
        match = re.match(r"---\n(.*?)^---[ \t]*(?:\n|$)", old, re.M | re.S)
        if not match:
            raise ValueError(f"{path} 的 Front Matter 未闭合，已取消写入")
        properties = match[1]
        body = old[match.end():].lstrip("\n")

    if is_note:
        target, label = p["pid"] + ".md", "题目"
    else:
        target, label = "note.md", "笔记"
        body = _refresh(path, body, p, report)

    if not re.search(r"\]\((?:\./)?" + re.escape(target) + r"\)", body):
        body = (body.rstrip("\n") + "\n\n" if body else "") + f"[{label}]({target})\n"
    text = _properties(properties, p, is_note, report) + body
    return text if text != old else None


def write_text(path, text):
    if text is None:
        return
    f = NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, delete=False)
    tmp = Path(f.name)
    try:
        with f:
            f.write(text)
        if path.exists():
            tmp.chmod(path.stat().st_mode & 0o777)
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def _save_samples(folder, samples, report):
    if not samples:
        report("官网未提供样例")
        return
    target = folder / "test"
    if target.is_symlink():
        raise ValueError(f"跳过符号链接 {target}")
    target.mkdir(exist_ok=True)
    for i, pair in enumerate(samples, 1):
        files = [(target / f"{i}.{ext}", text.encode("utf-8"))
                 for ext, text in zip(("in", "out"), pair)]
        # 任一侧被手动改过时，整组保留，避免将不同来源的输入和输出配对。
        if any(path.is_symlink() or (path.exists() and (not path.is_file() or path.read_bytes() != data))
               for path, data in files):
            report(f"样例 #{i} 与本地文件冲突，已保留原文件")
            continue
        for path, data in files:
            if not path.exists():
                with path.open("xb") as f:
                    f.write(data)


def generate(root: Path, p, *, samples=False, report=warn):
    pid = p["pid"]
    if pid != normalize_pid(pid):
        raise ValueError("题号未规范化")
    folder = root / pid
    problem, note, cpp = folder / (pid + ".md"), folder / "note.md", folder / "main.cpp"
    for path in (folder, problem, note, cpp):
        if path.is_symlink():
            raise ValueError(f"跳过符号链接 {path}")
    for path in (problem, note, cpp):
        if path.exists() and not path.is_file():
            raise ValueError(f"{path} 不是普通文件")
    problem_text = _document(problem, p, False, report)
    note_text = _document(note, p, True, report)
    folder.mkdir(parents=True, exist_ok=True)
    if not cpp.exists():
        cpp.touch(exist_ok=False)
    write_text(problem, problem_text)
    write_text(note, note_text)
    if samples:
        _save_samples(folder, p["samples"], report)
    return folder
