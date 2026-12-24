"""选择专题目录，按题号查找已有练习，不跟随目录符号链接。"""

import os
import re
from collections import defaultdict
from pathlib import Path


def chapter_dir(root, name):
    # 兼容 [图论2-1 树] 与 [动态规划 2] 线性状态动态规划 两种括号位置。
    name = re.sub(r"^【(.+?)】", r"\1 ", name).strip()
    name = re.sub(r'[/\\:\x00-\x1f]', "_", name)
    if not name:
        raise ValueError("题单名称为空")
    title = f"[{name}]"
    def key(text):
        return re.sub(r"[\s\[\]【】]", "", text)

    matches = [path for path in root.iterdir()
               if path.is_dir() and not path.is_symlink() and key(path.name) == key(title)]
    if len(matches) > 1:
        raise ValueError(f"存在多个同名专题 {title}，请用 -d 指定目录")
    if matches:
        return matches[0]
    path = root / title
    if path.is_symlink():
        raise ValueError(f"跳过符号链接 {path}")
    return path


def index_folders(root: Path):
    index = defaultdict(list)
    if not root.exists():
        return index
    if not root.is_dir():
        raise ValueError(f"{root} 不是目录")

    def fail(exc):
        raise exc

    for parent, dirs, _ in os.walk(root, onerror=fail):
        # os.walk 即使不跟随软链接，仍会把指向目录的链接列入 dirs。
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d != "__pycache__"
                         and not (Path(parent) / d).is_symlink())
        for name in dirs:
            if re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", name) and any(c.isdigit() for c in name):
                index[name].append(Path(parent) / name)
    return index


class InvalidLink(ValueError):
    """题单入口无法解析为当前练习区中同题号的真实目录。"""


def training_entry(pid, target, matches):
    """返回真实目录和是否新建了链接。首次下载时真实目录为 None。"""
    entry = target / pid
    if entry.is_symlink():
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
    if real.is_symlink() or not real.is_dir() or real == target or real in target.parents:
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
