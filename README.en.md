# luogu-fetch

[简体中文](README.md) · English

Fetch individual problems, batches of problems, and official training lists from Luogu. This Python tool creates Markdown statements and notes alongside source files. It can export samples, open solutions in a browser, share problems across training lists, and maintain a local index.

[User guide](docs/usage.en.md) · [Workspace conventions](docs/luogu-conventions.en.md) · [Changelog](CHANGELOG.en.md)

## Quick start

Use Python 3.9 or later. Only the standard library is required. Downloads need internet access. Cloning the repository requires Git. If you already have the source, start in the tool root, `luogu-fetch/`.

### macOS / Linux

```bash
git clone https://github.com/LeoRonald08/luogu-fetch.git
cd luogu-fetch
python3 Luogu/luogu.py --help
python3 Luogu/luogu.py P1001 -t
```

### Windows PowerShell

```powershell
git clone https://github.com/LeoRonald08/luogu-fetch.git
Set-Location .\luogu-fetch
py -3 Luogu/luogu.py --help
py -3 Luogu/luogu.py P1001 -t
$LASTEXITCODE
```

The Windows examples assume the `py` launcher is available. They have not been verified on a Windows machine. Replace `python3` with `py -3` in the commands below. See [Windows paths and symlink permissions](docs/usage.en.md#windows-paths-and-symlink-permissions).

With the defaults, open `Luogu/P1001/P1001.md` in VS Code after the first download and read the statement in the [built-in Markdown preview](docs/usage.en.md#reading-and-editing-in-vs-code). In the same folder, use `note.md` for notes and `main.cpp` for code. Official samples go in `test/`.

| Task | Command |
|---|---|
| Browse the official 《深入浅出》 training catalog | `python3 Luogu/luogu.py --list` |
| Fetch the search algorithms training list | `python3 Luogu/luogu.py -f 112` |
| Update an existing problem and export samples | `python3 Luogu/luogu.py P1001 -u -t` |
| Open the solutions page | `python3 Luogu/luogu.py P1001 -s` |
| Check the local index offline | `python3 Luogu/luogu.py --check-list` |

Existing problems are skipped by default. Updates preserve source files and the body of your notes. Training lists share problems through relative symbolic links. Editing a file through any link changes the original.

## Choose a workspace

The tool root contains `default.json` and the script directory `Luogu/`. The workspace holds problems, topic folders, and `Lists.md`. It defaults to the script directory. To store problems elsewhere, keep `Luogu/luogu.py` next to `luogu_tools/` and set `workspace` in the tool root’s `luogu.json`. Edit just that field if the file exists.

```json
{
  "workspace": "~/practice/Luogu"
}
```

Switching workspaces leaves existing files in place. Check the printed workspace path first. A missing index in a new workspace yields exit code `3`. The first successful fetch or `--sync-list` creates the index.

```bash
python3 Luogu/luogu.py --check-list
python3 Luogu/luogu.py P1002 -t
python3 Luogu/luogu.py -w "/path/to/another/Luogu" --check-list
```

- `-w` selects a workspace for one run. `-d` selects the parent directory for fetched problems. Output outside the workspace leaves its index unchanged.
- Relative command-line paths start at the current working directory. A relative workspace path in JSON starts at the directory containing the file that declares it.
- Git ignores generated problem folders and `Lists.md` under the script directory by default. Check the Git ignore rules at other destinations.

## Customize the layout and templates

The repository ships one [default preset](default.json). Run the command for your shell from the tool root. If `luogu.json` exists, edit it directly.

```bash
cp -n default.json luogu.json
```

```powershell
if (-not (Test-Path -LiteralPath .\luogu.json)) {
    Copy-Item -LiteralPath .\default.json -Destination .\luogu.json
}
```

Change `"source": "main.cpp"` to `"source": "src/main.cpp"` to move the source file for new problems. Set `templates` to select [template files](examples/templates). The outer folder always uses the problem ID. A statement template can only append to the full statement. Changes take effect on the next run. Existing problems stay in place.

```bash
python3 Luogu/luogu.py P1002 -t
python3 Luogu/luogu.py P1003 -c default.json -t
```

The second command uses the default layout for one run while keeping your personal workspace. Git ignores `luogu.json` and `templates/` in the tool root by default. See the [complete configuration example](docs/usage.en.md#complete-configuration-example).

## Offline tests

```bash
python3 -B -m unittest discover -s Luogu
```

The tests use temporary directories and mock data. No Luogu login is required.
