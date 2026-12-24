"""校验题面，选择中文版本，把洛谷编号转换成可读属性。"""

import sys


def warn(message):
    print(f"警告：{message}", file=sys.stderr)


def _limits(limits, report):
    result = []
    for key, label, unit in (("time", "时间限制", "ms"), ("memory", "空间限制", "KB")):
        values = limits.get(key) if isinstance(limits, dict) else None
        if not isinstance(values, list) or not values or not all(
                type(n) is int and n > 0 for n in values):
            report(f"未能核实{label}")
            continue
        low, high = min(values), max(values)
        value = str(low) if low == high else f"{low}–{high}"
        result.append(f"- {label}：{value} {unit}" + ("（因测试点而异）" if low != high else ""))
    return result


def _index(rows):
    return {row["id"]: row for row in rows or []
            if isinstance(row, dict) and isinstance(row.get("id"), int)
            and isinstance(row.get("name"), str) and row["name"].strip()}


def process(raw, config, tags, report=warn):
    versions = [raw.get("contenu"), raw.get("content")]
    versions = [v for v in versions if isinstance(v, dict)
                and isinstance(v.get("description"), str) and v["description"].strip()]
    if not versions:
        raise ValueError("题目描述缺失，已取消写入")
    content = next((v for v in versions if v.get("locale") == "zh-CN"), versions[0])
    name = content.get("name") or raw.get("name") or raw.get("title")
    if not isinstance(name, str) or not name.strip():
        raise ValueError("题目标题缺失，已取消写入")
    for field in ("background", "formatI", "formatO", "hint"):
        if content.get(field) is not None and not isinstance(content[field], str):
            raise ValueError(f"题面字段 {field} 格式异常")
    samples = raw.get("samples")
    if not isinstance(samples, list) or any(
        not isinstance(pair, list) or len(pair) != 2
        or not all(isinstance(s, str) for s in pair) for pair in samples
    ):
        raise ValueError("样例缺失或格式异常，已取消写入")

    names, difficulty = resolve_metadata(raw, config, tags, report)
    # 同一语言的 content 和 contenu 往往完全相同，只保留不同的版本。
    result = {k: v for k, v in raw.items() if k not in ("content", "contenu")}
    for version in versions:
        if version != content:
            result["alternative"] = version
    result.update(name=name.strip(), statement=content, limitLines=_limits(raw.get("limits"), report),
                  difficultyName=difficulty, algorithmTags=names)
    return result


def resolve_metadata(raw, config, tags, report=warn):
    """下载题面和修补题单共用官网的算法标签与难度映射。"""
    levels = _index(config.get("ProblemDifficulty"))
    difficulty = levels.get(raw.get("difficulty"), {}).get("name")
    if not difficulty:
        report("难度无法核实，新文件将留空")

    algorithm_types = {t["id"] for t in _index(tags.get("types")).values()
                       if t.get("type") == "Algorithm"}
    by_id = _index(tags.get("tags"))
    ids = raw.get("tags")
    if not isinstance(ids, list):
        report("题目缺少标签信息")
        ids = []
    names = []
    for tag_id in ids:
        row = by_id.get(tag_id)
        if not row or not algorithm_types:
            report(f"无法核实标签 {tag_id}，已跳过")
        elif row.get("type") in algorithm_types and row["name"] not in names:
            names.append(row["name"])

    return names, difficulty
