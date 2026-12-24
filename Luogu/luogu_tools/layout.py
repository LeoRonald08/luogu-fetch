"""读取一次本地布局与文本模板。路径只使用经过校验的题号。"""

import json
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


DEFAULTS = {"statement": "{{pid}}.md", "note": "note.md", "source": "main.cpp",
            "samples": "test"}
TOKEN = re.compile(r"{{([a-zA-Z_]\w*)}}")
FIELDS = {"pid", "name", "difficulty", "tags", "url", "solution_url"}


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"配置中重复的键 {key}")
        result[key] = value
    return result


def _relative(name):
    if not isinstance(name, str) or any(
        not part or part.startswith(".") or part == "__pycache__" or part.strip() != part
        or re.search(r'[\\:*?"<>|\x00-\x1f{}]', part) for part in name.split("/")
    ):
        raise ValueError(f"需要安全的相对路径，收到 {name!r}")
    return Path(name)


def _key(path):
    # 在大小写不敏感的文件系统上也要避免覆盖。
    return unicodedata.normalize("NFC", path.as_posix()).casefold()


def _template(base, name, role):
    path = base / _relative(name)
    if not path.resolve().is_relative_to(base) or not path.is_file():
        raise ValueError(f"模板必须位于配置目录内且是普通文件：{path}")
    text = path.read_text(encoding="utf-8-sig")
    if role == "statement":
        first, _, text = text.partition("\n")
        if first != "{{statement}}":
            raise ValueError("题面模板首行须为 {{statement}}")
    unknown = set(TOKEN.findall(text)) - FIELDS
    if unknown:
        raise ValueError(f"{path} 存在未知模板变量 {sorted(unknown)}")
    return text


def render(text, values):
    # 只替换一次，题目内容不作为模板执行。
    return TOKEN.sub(lambda match: values[match[1]], text)


@dataclass
class Layout:
    paths: dict = field(default_factory=lambda: DEFAULTS.copy())
    templates: dict = field(default_factory=dict)
    directories: list = field(default_factory=list)
    files: dict = field(default_factory=dict)

    def plan(self, pid):
        def path(name):
            if not isinstance(name, str):
                raise ValueError(f"路径必须为字符串，收到 {name!r}")
            return _relative(name.replace("{{pid}}", pid))

        paths = {k: path(v) for k, v in self.paths.items() if v is not None}
        for key in ("statement", "note"):
            if key in paths and paths[key].suffix != ".md":
                raise ValueError(f"{key} 必须是 .md 文件")
        dirs = [path(v) for v in self.directories]
        extra = [(path(k), v) for k, v in self.files.items()]
        files = [v for k, v in paths.items() if k != "samples"] + [p for p, _ in extra]
        keys = {_key(p) for p in files}
        if len(keys) != len(files):
            raise ValueError("配置中的文件路径重复")
        for item in files + dirs + [paths["samples"]]:
            if _key(Path(item.parts[0])) == _key(Path(pid + ".md")) and (
                    item != paths["statement"] or len(item.parts) > 1):
                raise ValueError("题号.md 仅供题面使用")
            if any(_key(parent) in keys for parent in item.parents):
                raise ValueError(f"文件不能用作父目录：{item}")
            if re.match(re.escape(_key(paths["samples"])) + r"/\d+\.(in|out)(/|$)", _key(item)):
                raise ValueError(f"样例路径已保留：{item}")
        if any(_key(d) in keys for d in dirs + [paths["samples"]]):
            raise ValueError("配置中的文件与目录重名")
        return paths, dirs, extra


def load_layout(config: Optional[Path]):
    if config is None:
        return Layout()
    try:
        config = config.expanduser().resolve()
    except RuntimeError as exc:
        raise ValueError(f"配置路径无效：{config}") from exc
    data = json.loads(config.read_text(encoding="utf-8-sig"), object_pairs_hook=_unique)
    if not isinstance(data, dict):
        raise ValueError("配置顶层必须为 JSON 对象")
    directories = data.pop("directories", [])
    files = data.pop("files", {})
    templates = data.pop("templates", {})
    if not isinstance(directories, list) or not isinstance(files, dict) or not isinstance(templates, dict):
        raise ValueError("directories 需要数组，files 和 templates 需要对象")
    unknown = (data.keys() - DEFAULTS.keys()) | (templates.keys() - {"statement", "note", "source"})
    if unknown:
        raise ValueError(f"未知配置项 {sorted(unknown)}")
    paths = {**DEFAULTS, **data}
    for role, name in paths.items():
        if not isinstance(name, str) and not (role in ("note", "source") and name is None):
            raise ValueError(f"{role} 路径无效")
    if any(paths[k] is None for k in templates):
        raise ValueError("已关闭的文件不能再指定模板")
    layout = Layout(paths, {k: _template(config.parent, v, k) for k, v in templates.items()},
                    directories, {k: _template(config.parent, v, "extra") if v is not None else ""
                                  for k, v in files.items()})
    layout.plan("P0000")
    return layout
