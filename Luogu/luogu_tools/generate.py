"""生成洛谷练习目录。只更新可确认来自上次下载的题面正文。"""

import hashlib
import json
import os
import re
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import quote

from .directories import statement_path
from .fetch import normalize_pid
from .layout import Layout, render
from .paths import check_name, is_link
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


def _document(path, p, is_note, report, other, initial):
    raw = path.read_bytes().decode("utf-8") if path.exists() else ""
    bom = "\ufeff" if raw.startswith("\ufeff") else ""
    crlf = "\r\n" in raw
    old = raw[len(bom):].replace("\r\n", "\n")
    properties, body = "", old
    if old.startswith("---\n"):
        match = re.match(r"---\n(.*?)^---[ \t]*(?:\n|$)", old, re.M | re.S)
        if not match:
            raise ValueError(f"{path} 的 Front Matter 未闭合，已取消写入")
        properties = match[1]
        body = old[match.end():].lstrip("\n")

    if not is_note:
        body = _refresh(path, body, p, report)
    if not path.exists() and initial:
        body = (body + "\n\n" if body else "") + initial
    if other is not None:
        label = "题目" if is_note else "笔记"
        relative = Path(os.path.relpath(other, path.parent)).as_posix()
        target = quote(relative, safe="/", encoding="utf-8") if re.search(r"[\s()#%?\[\]]", relative) else relative
        if not re.search(r"\]\((?:\./)?" + re.escape(target) + r"\)", body):
            body = (body.rstrip("\n") + "\n\n" if body else "") + f"[{label}]({target})\n"
    text = _properties(properties, p, is_note, report) + body
    if text == old:
        return None
    return bom + (text.replace("\n", "\r\n") if crlf else text)


def write_text(path, text):
    if text is None:
        return
    f = NamedTemporaryFile("w", encoding="utf-8", newline="", dir=path.parent, delete=False)
    tmp = Path(f.name)
    try:
        with f:
            f.write(text)
        if path.exists():
            tmp.chmod(path.stat().st_mode & 0o777)
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def _save_samples(target, samples, report):
    if not samples:
        report("官网未提供样例")
        return
    if is_link(target):
        raise ValueError(f"跳过符号链接 {target}")
    target.mkdir(parents=True, exist_ok=True)
    for i, pair in enumerate(samples, 1):
        files = [(target / f"{i}.{ext}", text.encode("utf-8"))
                 for ext, text in zip(("in", "out"), pair)]
        # 任一侧被手动改过时，整组保留，避免将不同来源的输入和输出配对。
        if any(is_link(path) or (path.exists() and (not path.is_file() or path.read_bytes() != data))
               for path, data in files):
            report(f"样例 #{i} 与本地文件冲突，已保留原文件")
            continue
        for path, data in files:
            if not path.exists():
                with path.open("xb") as f:
                    f.write(data)


def _check_target(folder, relative, directory=False):
    path = folder
    for part in relative.parts:
        path = path / part
        if is_link(path):
            raise ValueError(f"跳过符号链接 {path}")
        if path.exists():
            if directory or path != folder / relative:
                if not path.is_dir():
                    raise ValueError(f"{path} 不是目录")
            elif not path.is_file():
                raise ValueError(f"{path} 不是普通文件")


def generate(root: Path, p, *, samples=False, report=warn, layout=None):
    pid = p["pid"]
    if pid != normalize_pid(pid):
        raise ValueError("题号未规范化")
    check_name(pid)
    folder = root / pid
    if is_link(folder) or (folder.exists() and not folder.is_dir()):
        raise ValueError(f"题目路径不是普通目录：{folder}")
    layout = layout or Layout()
    paths, dirs, extras = layout.plan(pid)
    for role, relative in paths.items():
        if role != "samples" or samples:
            _check_target(folder, relative, directory=role == "samples")
    for relative in dirs:
        _check_target(folder, relative, directory=True)
    for relative, _ in extras:
        _check_target(folder, relative)

    problem = folder / paths["statement"]
    note = folder / paths["note"] if "note" in paths else None
    existing = statement_path(folder, pid)
    if existing != problem and (existing.exists() or is_link(existing)):
        raise ValueError(f"已有题面 {existing} 与配置不符，请使用原布局更新")
    if existing != problem and problem.exists():
        raise ValueError(f"无法确认自定义题面，保留已有文件 {problem}")
    if note and note != folder / "note.md" and note.exists():
        if not re.match(r"^---\n(?:.*\n)*?title: " + re.escape(pid) + r"\n", note.read_text(encoding="utf-8-sig")):
            raise ValueError(f"无法确认自定义笔记，保留已有文件 {note}")
    values = {"pid": pid, "name": p["name"], "difficulty": p["difficultyName"] or "",
              "tags": "、".join(p["algorithmTags"]), "url": f"https://www.luogu.com.cn/problem/{pid}",
              "solution_url": solution_url(pid)}

    def initial(role):
        return render(layout.templates.get(role, ""), values)

    documents = {problem: _document(problem, p, False, report, note, initial("statement"))}
    if note:
        documents[note] = _document(note, p, True, report, problem, initial("note"))
    new_files = {folder / path: render(text, values) for path, text in extras}
    if "source" in paths:
        new_files[folder / paths["source"]] = initial("source")

    for directory in dirs:
        (folder / directory).mkdir(parents=True, exist_ok=True)
    for path, text in documents.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        write_text(path, text)
    for path, text in new_files.items():
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("x", encoding="utf-8", newline="") as stream:
                stream.write(text)
    if samples:
        _save_samples(folder / paths["samples"], p["samples"], report)
    return folder
