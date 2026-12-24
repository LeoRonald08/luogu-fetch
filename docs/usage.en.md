# luogu-fetch user guide

[简体中文](洛谷题目获取脚本使用说明.md) · English · [Project home](../README.en.md) · [Entry point](../Luogu/luogu.py) · [Workspace conventions](luogu-conventions.en.md) · [Changelog](../CHANGELOG.en.md)

[VS Code](#reading-and-editing-in-vs-code) · [Options](#options) · [Problem IDs and destinations](#problem-ids-and-destinations) · [Workspace setup](#workspace-setup) · [Layouts and templates](#layouts-and-templates) · [Official training lists](#official-training-lists) · [Updates and samples](#updates-and-samples) · [Solutions](#solutions) · [Local index](#local-index) · [Exit codes and troubleshooting](#exit-codes-and-troubleshooting)

## Quick start

Use Python 3.9 or later with the standard library. Fetching problems requires internet access. The commands assume you have cloned the repository as described in the [README](../README.en.md). Unless stated otherwise, run them from the tool root.

| Location | Meaning |
|---|---|
| Tool root `luogu-fetch/` | Contains `default.json` and the optional personal configuration `luogu.json` |
| Script directory `Luogu/` | Contains `luogu.py` and `luogu_tools/`. Also serves as the default workspace |
| Workspace root | Holds problems, topic folders, and `Lists.md`. Can be outside the tool root |
| Current working directory | The shell’s location when you run the command. Relative command-line paths start here |

**macOS / Linux**

```bash
cd luogu-fetch
python3 Luogu/luogu.py --help
```

**Windows PowerShell**

```powershell
Set-Location .\luogu-fetch
py -3 Luogu/luogu.py --help
py -3 Luogu/luogu.py --check-list
$LASTEXITCODE
```

The Windows examples assume the `py` launcher is installed and have not been verified on a Windows machine. Substitute `py -3` for `python3` below. If your shell is already in the script directory, use `python3 luogu.py` and adjust other relative paths accordingly.

Start with `--check-list` to verify the workspace path. A missing index yields exit code `3`. You can sync and check first, or fetch a problem directly to create the index automatically.

```bash
python3 Luogu/luogu.py --sync-list
python3 Luogu/luogu.py --check-list
python3 Luogu/luogu.py P1001 -t
```

With the defaults, the third command creates `Luogu/P1001/` on the first fetch and exports official samples to `test/`. Existing problems are skipped by default. To add samples later, run `python3 Luogu/luogu.py P1001 -u -t`.

> **Three ways to work with lists**
>
> - `--list` retrieves the official training catalog online.
> - `--check-list` checks the local `Lists.md` offline without writing files.
> - `--sync-list` updates the local `Lists.md` and may look up missing metadata online.

### Reading and editing in VS Code

1. Open the tool root in VS Code. With the defaults, open `Luogu/P1001/P1001.md` directly or click the problem ID in the preview of `Luogu/Lists.md`. If you use a separate workspace, open `Lists.md` at its root.
2. With the Markdown file active, press `Cmd+K` then `V` on macOS, or `Ctrl+K` then `V` on Windows or Linux, to open the [built-in preview to the side](https://code.visualstudio.com/docs/languages/markdown).
3. Keep the statement preview open and edit `note.md` or `main.cpp` in the other pane. To record progress, edit `status` in the YAML at the top of the statement. Leave the checksum comment intact so the tool can detect manual edits.

## Options

| Argument | Purpose | Usage and restrictions |
|---|---|---|
| `ID …` | Fetch one or more problems. Original problem URLs and official training list URLs also work | Separate entries with spaces, ASCII commas, or Chinese commas |
| `-h`, `--help` | Print help and exit | No downloads |
| `-w`, `--workspace` followed by a directory | Select the workspace for this run | Works with fetches, updates, checks, syncs, and adding solution links |
| `-d`, `--dir` followed by a parent directory | Choose the parent of problem folders | Accepts relative paths, absolute paths, and `~/`. Also sets the scan root for adding solution links |
| `-c`, `--config` followed by a JSON path | Select a workspace, layout, and templates | Available for fetches and local maintenance |
| `-u`, `--update` | Update existing problems in place and create missing files | Combines with `-d`, `-t`, and `-f`. New problems are still downloaded |
| `-t`, `--test` | Export official samples as input and output files | Add `-u` for existing problems. No compilation or execution |
| `-f`, `--training` followed by a training list ID or URL | Fetch an entire official training list | Repeat `-f` once per list |
| `--list` | Show list IDs and titles for the introductory and advanced volumes of 《深入浅出》 | Use alone |
| `--check-list` | Preview omissions, errors, and conflicts in the local index | Read-only. Accepts `-w` and `-c` |
| `--sync-list` | Fill gaps in the index and repair unambiguous links | Scans the whole workspace. Accepts `-w` and `-c` |
| `-s`, `--solution` | Open the solutions page in the default browser | Supply exactly one problem ID or original problem URL |
| `--add-solution-links` | Add missing solution links to existing statements offline | Accepts `-w`, `-c`, and `-d` |

`--list`, `--check-list`, `--sync-list`, `-s`, and `--add-solution-links` are mutually exclusive. Options can precede or follow problem IDs.

## Problem IDs and destinations

### Individual problems, batches, and URLs

Each line is a separate example. The tool converts `1001` to `P1001` and `cf1a` to `CF1A`. It preserves case after the first underscore, as in `AT_abc123_a`.

```bash
python3 Luogu/luogu.py 1001
python3 Luogu/luogu.py P1001 1002,1003，P1004 CF1A
python3 Luogu/luogu.py "https://www.luogu.com.cn/problem/P1001"
python3 Luogu/luogu.py P1001 -d "Luogu/入门练习"
python3 Luogu/luogu.py P1001 --dir "~/Downloads/洛谷临时练习"
```

Repeated problem IDs supplied directly in one batch are processed once. Quote URLs and paths containing spaces or brackets to prevent shell splitting or pattern expansion.

### Interactive input

```bash
python3 Luogu/luogu.py
```

At the prompt, enter one line of arguments and press Enter. The example below fetches two problems, exports their samples, and exits.

```text
P1001 P1002 -d "Luogu/练习 1" -t
```

## Workspace setup

The tool and workspace can live in separate directories. Keep `luogu.py` next to the `luogu_tools/` directory. Set `workspace` to the root for problem folders, topic folders, and `Lists.md`. Switching workspaces leaves existing files in place.

For example, put the following in `luogu.json` at the tool root. If the file exists, edit only the `workspace` field.

```json
{
  "workspace": "~/practice/Luogu"
}
```

You can run the script from anywhere. These examples assume the tool is in `~/tools/luogu-fetch/`.

```bash
python3 ~/tools/luogu-fetch/Luogu/luogu.py --check-list
python3 ~/tools/luogu-fetch/Luogu/luogu.py P1002
python3 ~/tools/luogu-fetch/Luogu/luogu.py -f 112
python3 ~/tools/luogu-fetch/Luogu/luogu.py --sync-list
```

### Workspace precedence

1. `-w` or `--workspace` for this run.
2. The `workspace` value in the file selected by `-c`, unless it is `null`.
3. `workspace` in `luogu.json` at the tool root.
4. The script directory if all previous values are missing or `null`.

An empty string is invalid for `workspace`.

Relative paths for `-w`, `-d`, and `-c` start at the current working directory. A relative `workspace` in JSON starts at the directory of the **file declaring it**. Both forms accept `~/`. Using `-c default.json` restores the default layout for one run while retaining the personal workspace. Use `-w` to switch workspaces temporarily.

```bash
python3 Luogu/luogu.py -w "~/练习/洛谷" --check-list
python3 Luogu/luogu.py -w "~/练习/洛谷" P1003 -d "~/练习/洛谷/入门"
python3 Luogu/luogu.py -w "~/练习/洛谷" --add-solution-links
```

`--check-list` is read-only and leaves missing directories absent. Fetching a new problem or running `--sync-list` can create the workspace. The tool repository’s Git ignore rules do not carry over to another repository.

### Windows paths and symlink permissions

Adjust the paths in this PowerShell example for your installation.

```powershell
py -3 "C:/Tools/luogu-fetch/Luogu/luogu.py" -w "D:/算法 练习/Luogu" --check-list
```

- Prefer `"workspace": "D:/算法 练习/Luogu"` in JSON. Escape each backslash with a second one. Relative workspace paths accept either separator across systems. Replace drive or network share paths with local paths when moving to macOS. Interactive input supports drive and network share paths. Quote paths containing spaces.
- Output names are checked for Windows reserved names, trailing periods, and trailing spaces. Characters forbidden in filenames become underscores in training list titles.
- New Markdown files use UTF-8 and LF. Updates preserve existing LF or CRLF line endings and any UTF-8 BOM. Sample files retain the received content.

**If a training list symlink fails**

1. Check the error. If Windows denies symlink creation, the tool reports a failure for that problem and keeps the original without copying it. For a broken link, check the original’s location first.
2. On supported Windows versions, Developer Mode allows ordinary accounts to create symlinks. If you already have symlink privileges, leave the settings unchanged. See [Python’s symlink documentation](https://docs.python.org/3/library/os.html#os.symlink).
3. If authorized, search Windows Settings for “Developer Mode”, read the prompt, and enable it. This requires administrator access. On managed devices the setting may be disabled. Consult your administrator. See [Microsoft developer settings](https://learn.microsoft.com/en-us/windows/advanced-settings/developer-mode).
4. Once permissions are in place, retry with the same workspace and destination, for example `py -3 Luogu/luogu.py -f 112`. Omit `-u` if you only want to add missing entries.

### Where files go

The examples below assume the default workspace. For an external workspace, adjust the paths to match the selected root.

| Invocation | Destination and duplicate search |
|---|---|
| Direct problem ID | Save to the default workspace `Luogu/` and recursively search real problem folders there |
| Official training list | Create a topic folder under `Luogu/` by title and search across topics |
| `-d "Luogu/练习 1"` | Put new problem folders directly under this parent and search all of `Luogu/` |
| Parent outside `Luogu/` | Search only that subtree, excluding the workspace. Leave the workspace’s `Lists.md` unchanged |

Relative `-d` paths start at the **current working directory**, even with `-w`. Missing parents are created as needed. From the tool root with the default workspace, `-d "练习 1"` points outside `Luogu/`. Including the ID in the parent can produce `P1001/P1001/`.

> **Naming a topic folder**
>
> Inside `Luogu/`, choose names like `练习 1` or `[Week1]`. The scanner treats `Week1` as a problem ID because it starts with an ASCII letter, contains at least one digit, and uses only ASCII letters, digits, and underscores. It skips hidden directories and directory symlinks.

## Layouts and templates

`-d` selects the parent of problem folders. The configuration controls the layout **inside** each folder. The outer folder always uses the problem ID, e.g. `P1002/`.

### Initial setup and everyday edits

The repository ships one [default preset](../default.json), matching the built-in layout. From the tool root, use the copy command for your shell. If `luogu.json` exists, open it directly.

```bash
cp -n default.json luogu.json
```

In Windows PowerShell, use this command to preserve an existing configuration. See [Copy-Item](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.management/copy-item).

```powershell
if (-not (Test-Path -LiteralPath .\luogu.json)) {
    Copy-Item -LiteralPath .\default.json -Destination .\luogu.json
}
```

Edit `luogu.json` as UTF-8 JSON. Changes apply on the next run. Include only the fields you want to change and omit comments. Git ignores the personal configuration and `templates/` in the tool root by default.

- **File locations** can be changed by editing fields such as `source` and `note`.
- **Initial content** comes from the paths in `templates`. Edit the referenced template to change future files. Templates apply only when a file is created.
- **Use the default layout once** by passing `-c default.json`. Editing `default.json` alone has no effect on runs without an explicit configuration.
- **Restore all defaults** by renaming `luogu.json` as a backup or replacing its contents with `{}`.

The script chooses one layout in the order below. Layouts from different files are never merged. Missing fields use built-in defaults. [Workspace precedence](#workspace-precedence) is independent. A missing or malformed explicitly selected configuration stops the command with an error.

1. The JSON file supplied with `-c` or `--config`. Relative paths start at the current working directory.
2. `luogu.json` in the tool root.
3. The built-in layout.

### Partial configuration example

This example assumes the default workspace. Keep the default statement and note paths, put the source in `src/`, and append a checklist to the statement.

```json
{
  "source": "src/main.cpp",
  "templates": {
    "statement": "examples/templates/statement.md.tpl",
    "source": "examples/templates/main.cpp.tpl"
  }
}
```

```bash
python3 Luogu/luogu.py P1002 -d "Luogu/练习" -t
```

The first fetch creates `Luogu/练习/P1002/` with `P1002.md`, `note.md`, `src/main.cpp`, and any official samples in `test/`. For an empty source file, remove only the `source` entry inside `templates` and keep the top-level source path.

### Complete configuration example

This example uses all eight fields and the [four bundled templates](../examples/templates). Use it in `luogu.json` at the tool root and adjust `workspace` as needed. If you already have a configuration, copy only the fields you need. The repository still ships only the default preset.

```json
{
  "workspace": "~/practice/Luogu",
  "statement": "docs/{{pid}}.md",
  "note": "notes/plan.md",
  "source": "src/main.cpp",
  "samples": "tests/samples",
  "directories": ["drafts"],
  "templates": {
    "statement": "examples/templates/statement.md.tpl",
    "note": "examples/templates/note.md.tpl",
    "source": "examples/templates/main.cpp.tpl"
  },
  "files": {
    "tools/check.py": "examples/templates/check.py.tpl",
    "tests/custom/input.txt": null
  }
}
```

Check the workspace path, then fetch a new problem. Omitting `-d` puts the problem folder directly under the selected workspace.

```bash
python3 Luogu/luogu.py --check-list
python3 Luogu/luogu.py P1002 -t
```

For an empty workspace, one official sample pair, and a successful sync, expect this layout.

```text
~/practice/Luogu/
├── Lists.md
└── P1002/
    ├── docs/P1002.md
    ├── drafts/
    ├── notes/plan.md
    ├── src/main.cpp
    ├── tests/
    │   ├── custom/input.txt
    │   └── samples/
    │       ├── 1.in
    │       └── 1.out
    └── tools/check.py
```

The statement ends with a checklist, the note includes section headings, and the source starts with a C++ skeleton. `drafts/` is empty, as is `tests/custom/input.txt`. `tools/check.py` contains only a docstring and performs no checks. To disable notes or source creation, set the corresponding field to `null` and remove its entry from `templates`.

### Configuration fields

| Field | Default | Purpose |
|---|---|---|
| `workspace` | `null` | Workspace root. Accepts an absolute path, a path relative to the configuration file’s directory, or `~/` |
| `statement` | `{{pid}}.md` | Required Markdown statement path |
| `note` | `note.md` | Markdown note path. Set to `null` to disable creation of notes and new note links |
| `source` | `main.cpp` | Source path with any extension. Set to `null` to disable source creation |
| `samples` | `test` | Directory for numbered samples when using `-t` |
| `directories` | `[]` | Array of extra directories to create, including nested empty directories |
| `templates` | `{}` | Template paths keyed by `statement`, `note`, and `source` |
| `files` | `{}` | Map extra output paths to template paths or `null` for an empty file |

All output paths other than `workspace` start at the problem folder and support only `{{pid}}` as a variable. Use `/` between components. Absolute paths, dot-prefixed components, directory traversal, duplicate file paths, and file/directory collisions are prohibited. At the root of the problem folder, `{{pid}}.md` is reserved for the statement. Numbered input/output files in the samples directory belong to `-t`.

### Templates and existing files

Templates are UTF-8 plain text. Resolve their paths from the **directory containing the JSON file**. They must reside in that directory or a subdirectory. For personal templates, copy files from the [examples](../examples/templates) to `templates/` in the tool root and point the personal configuration to `templates/filename`.

Use `{{pid}}`, `{{name}}`, `{{difficulty}}`, `{{tags}}`, `{{url}}`, and `{{solution_url}}` for the ID, title, difficulty, algorithm tags, problem URL, and solutions URL. The tool substitutes text once without executing code. The first line of a statement template must contain only `{{statement}}`. The tool inserts the full statement and checksum marker there. Further content is a personal addition. The tool maintains YAML front matter and relative links between the statement and note.

- Templates apply only when a file is created. Updates preserve existing source files, extra files, note bodies, and content after the statement checksum marker. Disabling an option leaves existing files in place.
- Use the original layout when updating. A different statement path stops the update for that problem. Changing a note or source path may create a new file. Existing files stay in place.
- `--check-list`, `--sync-list`, and `--add-solution-links` can run without an explicit configuration. Preserve the problem ID in the metadata and the checksum marker so custom statements remain identifiable. Multiple matching candidates trigger a warning.
- Neither `-w` nor `-c` can be combined with `--list` or `-s`. Local maintenance uses the configuration to select the workspace without loading templates. Configuration errors return `1` and invalid option combinations return `2`.

## Official training lists

Use the first command to look up list IDs, then choose a fetch method. **A bare number identifies a problem. Prefix a training list ID with `-f`.** The tool supports official training lists and does not read local Markdown lists as input.

```bash
python3 Luogu/luogu.py --list
python3 Luogu/luogu.py -f 112
python3 Luogu/luogu.py "https://www.luogu.com.cn/training/112#information"
python3 Luogu/luogu.py --training 207 -f 209 -t
python3 Luogu/luogu.py -f 207 -d "Luogu/[图论2-1 树]"
python3 Luogu/luogu.py P2392 -f 112
```

The last command handles `P2392` before fetching list `112`, which includes that problem. If the number of problems returned differs from the declared total, the tool cancels that list and reports an error.

| Scenario | Directory behavior |
|---|---|
| Default naming | List `112` is titled “【算法1-7】搜索” and maps to `Luogu/[算法1-7 搜索]/` in the default workspace. Matching ignores whitespace and the placement of Chinese and ASCII square brackets. If several folders match, select one with `-d` |
| Custom directory | With `-d`, problem folders go directly under that path. Multiple `-f` options share the same destination when used with one `-d` |
| Problems shared across topics | The first fetch creates a real folder. Other lists use a relative symlink to it. If several real copies could be the target, the tool reports a conflict. Individual problem fetches never create symlinks |

> **Symlinks share the same files**
>
> For example, `[算法1-7 搜索]/P2392` points to `../[动态规划 1 动态规划的引入]/P2392`. Editing or deleting a file inside either folder affects the original. If the real folder moves, fetching the list again checks the links, reports broken ones, and preserves them. Verify the real path before making repairs.

## Updates and samples

This example shows the default layout for a new problem with one sample pair. Sample files are created only when `-t` is specified and Luogu provides samples.

```text
Luogu/
├── Lists.md
└── P1001/
    ├── P1001.md
    ├── note.md
    ├── main.cpp
    └── test/
        ├── 1.in
        └── 1.out
```

- **Statement** — The tool prefers an available Chinese version. Links to the original problem (洛谷原题) and solutions (查看题解) appear below the heading. The body includes background, description, I/O formats, samples, and hints when available. Time and memory limits use milliseconds and KB, with ranges when test cases differ.
- **Notes** — Relative links connect the statement and note in both directions. Their YAML front matter includes `title`, `tags`, and `difficulty`. The title is the problem ID. Tags include `Luogu` and verified algorithm tags. New statements also have `status: 未阅读` (unread). Notes have no status field.
- **Source** — The default layout creates an empty `main.cpp` if missing. Existing source files stay intact. The tool does not generate solutions, submit answers, or retain JSON snapshots from Luogu.

```bash
python3 Luogu/luogu.py P1002 --update
python3 Luogu/luogu.py P1002 -u --test
python3 Luogu/luogu.py -f 112 -u -t
python3 Luogu/luogu.py P2392 -u -d "Luogu/[动态规划 1 动态规划的引入]"
```

Updates preserve progress, manual tags, and note bodies. They fill in missing metadata, links, and files where identifiable. Verified difficulty may change. **Using `-u` on a whole training list can also update originals reached through symlinks.** Use `-d` to restrict updates to a directory and its descendants. With multiple real copies, point `-d` to the intended real parent.

> **Where to put personal additions**
>
> Use the note file if enabled (default `note.md`), or append text after the `<!-- luogu:… -->` checksum comment at the end of the statement. Only a body verified as unmodified can be replaced automatically. If the tool reports “保留正文” (body preserved), compare it with the original. Metadata or links may still change.

Samples are numbered in the order supplied by Luogu, preserving spaces and line breaks. If either file conflicts with a local file, the tool skips the entire pair and warns you. Custom test files are left in place.

## Solutions

In the VS Code Markdown preview, click “查看题解” below the statement heading to open the solutions page in your browser. You can also open it from the terminal.

```bash
python3 Luogu/luogu.py P2392 -s
python3 Luogu/luogu.py --solution "https://www.luogu.com.cn/problem/P2392"
```

This requests that the default browser open the page. No local problem file is required. If prompted, sign in to Luogu in the browser.

To add missing solution links to older statements, scan the entire workspace or limit the scan to one topic.

```bash
python3 Luogu/luogu.py --add-solution-links
python3 Luogu/luogu.py --add-solution-links -d "Luogu/[算法1-7 搜索]"
```

The command skips symlinks and files that already have solution links. It adds a missing original problem link as well. For unusual filenames, it tries to identify a unique statement. An ID mismatch, ambiguous file, or failed checksum leaves the original intact and flags it for review.

## Local index

After adding or updating problems or creating training list symlinks inside the workspace, the tool syncs `Lists.md` once at the end of the batch. Successful items are included even if other downloads fail. No automatic sync occurs when all items were skipped or failed, for external destinations, when viewing the official catalog or solutions, or when adding solution links.

After moving problems or adding metadata by hand, check, sync, then check again. Run all three commands from the tool root.

```bash
python3 Luogu/luogu.py --check-list
python3 Luogu/luogu.py --sync-list
python3 Luogu/luogu.py --check-list
```

| Situation | Sync behavior |
|---|---|
| New problem missing from the index | Keep existing rows in order. Append new rows in natural problem ID order, leaving completion dates blank |
| Problem moved and only one real folder exists | Repair the relative link. Symlinks do not count as duplicates |
| Missing algorithm tags or difficulty | Read statement metadata first, excluding `Luogu` from algorithm tags. Query Luogu if local information is insufficient |
| Conflicting nonempty fields, duplicate rows, multiple real copies, or deleted folder | Preserve the original records and report them for review |
| Missing index or malformed table | Create a four-column table if absent. Stop writing if an existing table cannot be parsed reliably |

The scan includes problems untracked by Git. In a Git workspace, the tool also reads status, diffs, and recent problem commits. It never stages or commits files or infers completion dates from that history. Unchanged content is left untouched. Before replacing the index via a temporary file, the tool checks for concurrent edits.

## Exit codes and troubleshooting

Read the batch summary first, then the local index summary. The labels are 成功 (success), 跳过 (skipped), 警告 (warnings), 失败 (failures), 去重 (duplicate inputs in the same batch), 创建软链接 (symlinks created), and 失效链接 (broken links). Skips usually mean the problem already exists.

Read the exit code immediately after the command. In Bash or zsh, run `echo $?`. In PowerShell, `$LASTEXITCODE` gives the external program’s numeric exit code. `$?` indicates only success or failure. See [PowerShell automatic variables](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.core/about/about_automatic_variables#lastexitcode).

| Code | Meaning | Next step |
|---|---|---|
| `0` | Success or expected skip | Add `-u` to fill gaps in existing problems |
| `1` | Fetch, file operation, or maintenance failure | Inspect the problem ID and error. Successful downloads remain available. Retry failed items individually |
| `2` | Missing or incompatible arguments | Run `python3 Luogu/luogu.py -h` to check options and quoting |
| `3` | Warnings, broken links, or pending index changes | Read the report. Use `--sync-list` for repairable index issues and inspect originals for conflicts |

**What does “保留正文” mean during an update?** If an older statement has no checksum marker, the tool attempts to match the official text. When matching fails or an existing checksum differs, the local body is preserved with a warning. Without other failures, the exit code is `3`. Click “洛谷原题” to compare sections. Repeating `-u` does not force an overwrite.

The request timeout is 12 seconds. Timeouts, connection errors, and some temporary HTTP errors are retried up to twice. When rate-limited, the tool considers the server’s requested delay. If the wait exceeds 60 seconds or rate limiting persists after retries, it stops sending further requests for the batch. For access errors, missing problems, or verification pages, check the ID and site access first.

To check the tool itself, run the offline tests from the tool root. They use temporary directories and cover fetching and index maintenance.

```bash
python3 -B -m unittest discover -s Luogu
```
