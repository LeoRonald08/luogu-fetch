"""选择专题目录，按题号查找已有练习，不跟随目录符号链接。"""

import os
import re
from collections import defaultdict
from pathlib import Path

from .paths import INVALID, is_link


def chapter_dir(root, name):
    # 兼容 [图论2-1 树] 与 [动态规划 2] 线性状态动态规划 两种括号位置。
    name = re.sub(r"^【(.+?)】", r"\1 ", name).strip()
    name = INVALID.sub("_", name)
    if not name:
        raise ValueError("题单名称为空")
    title = f"[{name}]"
    if not root.exists():
        return root / title

    def key(text):
        return re.sub(r"[\s\[\]【】]", "", text)

    matches = [path for path in root.iterdir()
               if path.is_dir() and not is_link(path) and key(path.name) == key(title)]
    if len(matches) > 1:
        raise ValueError(f"存在多个同名专题 {title}，请用 -d 指定目录")
    if matches:
        return matches[0]
    path = root / title
    if is_link(path):
        raise ValueError(f"跳过符号链接 {path}")
    return path


def _fail(exc):
    raise exc


def statement_path(folder, pid):
    """兼容同一题库混用默认布局与多种自定义布局，维护命令无需原配置。"""
    standard = folder / f"{pid}.md"
    if is_link(standard) or standard.exists() or not folder.is_dir():
        return standard
    matches = []
    for parent, dirs, files in os.walk(folder, onerror=_fail):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d != "__pycache__"
                   and not is_link(Path(parent) / d)]
        for name in files:
            path = Path(parent) / name
            if not name.endswith(".md") or is_link(path) or not path.is_file():
                continue
            data = path.read_bytes()
            if (b"<!-- luogu:" in data and
                    re.search(rb"^title:[ \t]*" + re.escape(pid.encode()) + rb"[ \t]*\r?$", data, re.M)):
                matches.append(path)
    if len(matches) > 1:
        raise ValueError(f"{pid} 存在多个带校验标记的题面，请核对 {folder}")
    return matches[0] if matches else standard


def index_folders(root: Path, *, exclude=None):
    index = defaultdict(list)
    if not root.exists():
        return index
    if not root.is_dir():
        raise ValueError(f"{root} 不是目录")

    for parent, dirs, _ in os.walk(root, onerror=_fail):
        # os.walk 即使不跟随软链接，仍会把指向目录的链接列入 dirs。
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d != "__pycache__"
                         and Path(parent) / d != exclude and not is_link(Path(parent) / d))
        for name in dirs.copy():
            if re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", name) and any(c.isdigit() for c in name):
                folder = Path(parent) / name
                index[name].append(folder)
                # 题目内部的 cpp17、test1 等自定义子目录不参与题号扫描。
                try:
                    found = statement_path(folder, name).is_file()
                except (ValueError, OSError):
                    # 留待单题处理时报告，避免一个目录阻断整批。
                    found = True
                if found:
                    dirs.remove(name)
    return index


class InvalidLink(ValueError):
    """题单入口无法解析为当前练习区中同题号的真实目录。"""


def training_entry(pid, target, matches):
    """返回真实目录和是否新建了链接。首次下载时真实目录为 None。"""
    entry = target / pid
    if is_link(entry):
        try:
            real = entry.resolve(strict=True)
        except (OSError, RuntimeError) as exc:
            raise InvalidLink(f"{entry} 无法解析，已保留原链接") from exc
        if real not in matches or not real.is_dir():
            raise InvalidLink(f"{entry} 未指向本练习区的 {pid} 真实目录，已保留原链接")
        return real, False
    if entry.exists():
        if not entry.is_dir():
            raise ValueError(f"{entry} 已被普通文件占用")
        return entry, False
    if not matches:
        return None, False
    if len(matches) > 1:
        raise ValueError("存在多个真实副本，无法选择链接目标：" + "、".join(map(str, matches)))

    real = matches[0]
    if is_link(real) or not real.is_dir() or real == target or real in target.parents:
        raise ValueError(f"无法安全链接到 {real}")
    target.mkdir(parents=True, exist_ok=True)
    entry.symlink_to(os.path.relpath(real, target), target_is_directory=True)
    return real, True


def destination(pid, target, matches, update, explicit):
    """返回要写入的父目录和跳过原因。指定 -d 时不更新该目录之外的文件。"""
    if not matches:
        return target, ""
    paths = "、".join(map(str, matches))
    if not update:
        return None, f"已存在 {paths}"
    if explicit and target / pid in matches:
        return target, ""
    if explicit:
        matches = [path for path in matches if target in path.parents]
        if not matches:
            return None, f"指定目录外已存在 {paths}"
    if len(matches) > 1:
        raise ValueError(f"存在多个副本，请用 -d 指定要更新的父目录：{paths}")
    return matches[0].parent, ""
