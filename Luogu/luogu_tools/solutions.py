"""本地题解入口。打开网页和补齐历史链接都不调用题面下载接口。"""

import re
import sys
import webbrowser
from collections import Counter

from .directories import index_folders, statement_path
from .fetch import normalize_pid
from .paths import is_link
from .generate import MARKER, digest, problem_links, solution_url, write_text


def open_solution(pid):
    url = solution_url(pid)
    try:
        opened = webbrowser.open_new_tab(url)
    except webbrowser.Error as exc:
        raise OSError(f"无法启动默认浏览器，请手动打开 {url}") from exc
    if not opened:
        raise OSError(f"无法启动默认浏览器，请手动打开 {url}")
    print(f"已请求浏览器打开 {url}")


def _body_start(text):
    match = re.match(r"---\n.*?^---[ \t]*\n", text, re.M | re.S)
    if text.startswith("---\n") and not match:
        raise ValueError("Front Matter 未闭合")
    return match.end() if match else 0


def _statement_file(folder, pid):
    """兼容无扩展名和题面文件名拼错的旧目录，正文题号另行核对。"""
    standard = statement_path(folder, pid)
    if standard.is_symlink():
        raise ValueError("题面是软链接，已跳过")
    if standard.is_file():
        return standard
    candidates = [p for p in folder.iterdir()
                  if (p.name == pid or re.fullmatch(r"[A-Za-z]\w*\d\w*\.md", p.name))
                  and p.is_file() and not p.is_symlink()]
    if len(candidates) != 1:
        raise ValueError("无法确定唯一的题面文件")
    return candidates[0]


def with_solution_link(text, pid):
    """对题面做最小插入。只对原本通过校验的正文更新标记。"""
    bom = "\ufeff" if text.startswith("\ufeff") else ""
    newline = "\r\n" if "\r\n" in text else "\n"
    if newline == "\r\n" and "\n" in text.replace("\r\n", ""):
        raise ValueError("文件混用换行符，请人工核对")
    text = text[len(bom):].replace(newline, "\n")
    start = _body_start(text)
    body = text[start:].lstrip("\n")
    prefix = text[:len(text) - len(body)]
    heading = re.match(rf"#[ \t]+{re.escape(pid)}(?=[ \t\n]|$)[^\n]*", body)
    if not heading or "\0" in text:
        raise ValueError(f"题面标题与目录 {pid} 不匹配")
    if re.search(rf"https?://(?:www\.)?luogu\.com\.cn/problem/solution/{re.escape(pid)}"
                 r"(?=[/?#\s)>]|$)", body):
        return None
    marker = MARKER.search(body)
    if marker and digest(body[:marker.start()]) != marker[1]:
        raise ValueError("原题面校验不匹配，需人工补链接并保留原校验值")

    source = re.search(rf"^\[[^\n\]]+\]\(https?://(?:www\.)?luogu\.com\.cn/problem/{re.escape(pid)}\)"
                       r"(?=[ \t]*$)", body, re.M)
    if source and (not marker or source.end() < marker.start()):
        offset = source.end()
        addition = f" ｜ [查看题解]({solution_url(pid)})"
    else:
        offset = heading.end()
        addition = "\n\n" + problem_links(pid)
    body = body[:offset] + addition + body[offset:]
    if marker:
        updated = MARKER.search(body)
        body = body[:updated.start(1)] + digest(body[:updated.start()]) + body[updated.end(1):]
    return bom + (prefix + body).replace("\n", newline)


def add_solution_links(root):
    if is_link(root) or not root.is_dir():
        raise ValueError(f"请选择真实的题库目录，{root}")
    counts = Counter()
    for pid, folders in sorted(index_folders(root).items()):
        if normalize_pid(pid) != pid:
            continue
        for folder in folders:
            try:
                path = _statement_file(folder, pid)
                old = path.read_bytes()
                new = with_solution_link(old.decode("utf-8"), pid)
                if new is None:
                    counts["已有链接"] += 1
                    continue
                if old != path.read_bytes() or path.is_symlink():
                    raise ValueError("文件刚刚变动，请重新检查")
                write_text(path, new)
                counts["已补齐"] += 1
                print(f"✓ {path}")
            except (ValueError, OSError) as exc:
                counts["需检查"] += 1
                print(f"! {folder}  {exc}", file=sys.stderr)
    print(" | ".join(f"{key} {counts[key]}" for key in ("已补齐", "已有链接", "需检查")))
    return 3 if counts["需检查"] else 0
