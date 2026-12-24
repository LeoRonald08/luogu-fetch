"""本机目录采用系统语法，工具生成的文件名须能在 Windows 和 macOS 间迁移。"""

import os
import re
import stat
from pathlib import Path, PureWindowsPath


INVALID = re.compile(r'[/\\:*?"<>|\x00-\x1f]')
DEVICE = re.compile(r"(?:CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|(?:COM|LPT)[1-9¹²³])", re.I)


def check_name(name):
    if (not name or INVALID.search(name) or name.endswith((" ", "."))
            or DEVICE.fullmatch(name.partition(".")[0].rstrip(" "))):
        raise ValueError(f"文件或目录名不兼容 Windows：{name!r}")


def check_windows_path(path: PureWindowsPath):
    if path.drive and not path.root:
        raise ValueError(f"请写出盘符后的完整路径：{path}")
    for part in path.parts[1 if path.anchor else 0:]:
        if part != "..":
            check_name(part)


def local_path(path):
    """避免迁移后把 Windows 盘符误建为本地相对目录。"""
    text = str(path)
    if re.search(r"[\x00-\x1f]", text):
        raise ValueError(f"路径包含控制字符，JSON 路径请使用 / 分隔：{text!r}")
    if os.name == "nt":
        check_windows_path(path)
    elif PureWindowsPath(text).drive or text.startswith("\\"):
        raise ValueError(f"请将 Windows 路径改为本机路径：{text}")
    try:
        return path.expanduser()
    except RuntimeError as exc:
        raise ValueError(f"无法展开路径：{path}") from exc


def absolute(path, base):
    try:
        return (base / local_path(path)).resolve()
    except RuntimeError as exc:
        raise ValueError(f"路径无效：{path}") from exc


def is_link(path: Path):
    # Windows 目录联接在旧版 Python 下不是 is_symlink()。
    if os.name != "nt":
        return path.is_symlink()
    try:
        tag = getattr(path.lstat(), "st_reparse_tag", 0)
    except FileNotFoundError:
        return False
    return tag in (stat.IO_REPARSE_TAG_SYMLINK, stat.IO_REPARSE_TAG_MOUNT_POINT)
