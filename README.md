# luogu-fetch

用 Python 获取洛谷题目和官方题单，生成适合在 Obsidian 中阅读的 Markdown 题面、笔记和空白 C++ 源文件。支持导出样例、打开题解、跨题单复用题目目录，以及自动维护本地索引。

## 快速开始

需要 Python 3.9 或更高版本，仅使用标准库。下载题目时需要联网。

```bash
git clone https://github.com/LeoRonald08/luogu-fetch.git
cd luogu-fetch
python3 Luogu/luogu.py --help
python3 Luogu/luogu.py P1001 -t
```

首次获取后，打开 `Luogu/P1001/P1001.md` 阅读题面，在 `note.md` 记录思路，在 `main.cpp` 编写代码。官网样例保存在 `test/`。

| 操作 | 命令 |
|---|---|
| 查看《深入浅出》官方题单 | `python3 Luogu/luogu.py --list` |
| 获取搜索题单 | `python3 Luogu/luogu.py -f 112` |
| 更新已有题目并导出样例 | `python3 Luogu/luogu.py P1001 -u -t` |
| 打开题解列表 | `python3 Luogu/luogu.py P1001 -s` |
| 离线检查本地索引 | `python3 Luogu/luogu.py --check-list` |

同一道题在不同题单中通过相对软链接共享文件。脚本默认跳过已有题目，更新时会保留源码和笔记。生成的题目目录和 `Luogu/Lists.md` 默认由 Git 忽略。用 `-d` 指定其他目录时，请自行确认该目录的 Git 忽略规则。

[完整使用说明](docs/洛谷题目获取脚本使用说明.md) · [洛谷练习区约定](Luogu/AGENTS.md)

## 离线测试

```bash
python3 -B -m unittest discover -s Luogu
```

测试使用临时目录和模拟数据，无需登录洛谷。
