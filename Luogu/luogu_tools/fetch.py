"""从洛谷读取题面及标签、难度字典。仅保留与题目有关的字段。"""

import json
import re
import sys
import time
from email.utils import parsedate_to_datetime
from functools import lru_cache
from http.cookiejar import CookieJar
from http.client import IncompleteRead
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPCookieProcessor, Request, build_opener


def link_id(value, kind):
    url = urlsplit(value)
    match = re.fullmatch(rf"/{kind}/([A-Za-z0-9_]+)/?", url.path)
    if (url.scheme not in ("http", "https") or not match or
            url.netloc.lower() not in ("www.luogu.com.cn", "luogu.com.cn")):
        raise ValueError(f"请使用洛谷官网的 /{kind}/ 链接")
    return match[1]


def normalize_pid(value: str) -> str:
    value = value.strip()
    if "://" in value:
        value = link_id(value, "problem")
    if value.isdecimal():
        value = "P" + value
    if not re.fullmatch(r"[A-Za-z][0-9A-Za-z_]*", value) or not re.search(r"\d", value):
        raise ValueError("题号无效，例如 P1002、1002 或 CF1A")
    # AT_abc... 等题号的后缀区分大小写。
    prefix, sep, suffix = value.partition("_")
    return prefix.upper() + sep + suffix


def _retry_after(headers):
    value = (headers or {}).get("Retry-After", "").strip()
    if value.isdecimal():
        return int(value)
    try:
        return max(0, parsedate_to_datetime(value).timestamp() - time.time())
    except (ValueError, TypeError, OverflowError):
        return 0


class Client:
    def __init__(self):
        # 洛谷首次访问时可能需要携带临时 Cookie 重定向。
        self.opener = build_opener(HTTPCookieProcessor(CookieJar()))
        self.blocked = False

    def _request(self, path):
        request = Request("https://www.luogu.com.cn" + path, headers={
            "x-lentille-request": "content-only",
            "User-Agent": "Mozilla/5.0",
            "Accept-Language": "zh-CN",
        })
        with self.opener.open(request, timeout=12) as response:
            try:
                data = json.load(response)
            except ValueError as exc:
                raise ValueError(f"{path} 未返回 JSON，请检查网站是否需要登录或验证") from exc
        if not isinstance(data, dict):
            raise ValueError(f"{path} 返回格式异常")
        return data

    def get(self, path):
        if self.blocked:
            raise OSError("洛谷限制访问，本次不再请求，请稍后重试")
        for attempt in range(3):
            delay = 2 ** attempt
            try:
                return self._request(path)
            except HTTPError as exc:
                if exc.fp is not None:
                    exc.close()
                if exc.code not in (408, 429, 500, 502, 503, 504):
                    raise
                wait = _retry_after(exc.headers)
                if wait > 60 or (attempt == 2 and (exc.code == 429 or wait)):
                    self.blocked = True
                    raise
                if attempt == 2:
                    raise
                delay = max(delay, wait)
            except (URLError, TimeoutError, ConnectionError, IncompleteRead) as exc:
                if attempt == 2:
                    raise OSError(f"网络请求失败，{exc}") from exc
            print(f"{path} 请求暂时失败，{delay:g} 秒后重试（{attempt + 1}/2）", file=sys.stderr)
            time.sleep(delay)

    def training(self, value):
        tid = link_id(value, "training") if "://" in value else value
        if not re.fullmatch("[1-9][0-9]*", tid):
            raise ValueError("请提供题单编号或洛谷题单链接")
        data = self.get("/training/" + tid)["data"]["training"]
        if str(data["id"]) != tid or data.get("type") != 1:
            raise ValueError("未找到对应的洛谷官方题单")
        rows = data["problems"]
        if not rows or len(rows) != data["problemCount"]:
            raise ValueError("题单不完整，已取消该题单的获取")
        return data["name"], [normalize_pid(row["pid"]) for row in rows]

    def chapters(self, category):
        result = {}
        page = 1
        while True:
            data = self.get(f"/training/list?page={page}&type={category}")["data"]
            listings = data["trainings"]
            before = len(result)
            for row in listings["result"]:
                result[row["id"]] = row["name"]
            if data["type"] != category or len(result) == before:
                raise ValueError("题单目录异常，未能取得完整目录")
            if len(result) >= listings["count"]:
                return result
            page += 1

    def problem(self, pid):
        response = self.get("/problem/" + pid)
        data = response.get("data")
        p = data.get("problem") if isinstance(data, dict) else None
        if not isinstance(p, dict) or p.get("pid") != pid:
            raise ValueError("未获得对应题面，请检查题号和访问权限")
        fields = ("pid", "type", "name", "title", "difficulty", "tags",
                  "samples", "limits", "attachments", "content", "contenu")
        return {key: p[key] for key in fields if key in p}

    @lru_cache(maxsize=2)
    def metadata(self, table):
        try:
            return self.get("/_lfe/" + table)
        except (OSError, ValueError) as exc:
            print(f"警告：无法读取 {table}，{exc}", file=sys.stderr)
            return {}
