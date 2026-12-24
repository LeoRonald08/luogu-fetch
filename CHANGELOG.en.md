# Changelog

[简体中文](CHANGELOG.md) · English · [Project home](README.en.md) · [User guide](docs/usage.en.md)

## [v0.1.1](https://github.com/LeoRonald08/luogu-fetch/releases/tag/v0.1.1) · 2026-12-24

- Documented how to preview statements, edit notes, and open solutions in VS Code. The guide now uses standard Markdown blockquotes. Statement, index, and configuration formats are unchanged.

## [v0.1.0](https://github.com/LeoRonald08/luogu-fetch/releases/tag/v0.1.0) · 2026-12-24

First public release. Requires Python 3.9 or later and uses only the standard library.

### Problems and training lists · [f500b0c](https://github.com/LeoRonald08/luogu-fetch/commit/f500b0cc9d8bfad7419ce59dc95b9e03bec40783)

- Added individual and batch downloads, official training lists, sample export, in-place updates, and symlinks across training lists.
- Added commands to open solutions in a browser, restore missing links in older statements, and check or sync the local `Lists.md` index.

### Custom layouts and templates · [70e8dbb](https://github.com/LeoRonald08/luogu-fetch/commit/70e8dbb37ad4ed327a8b15c27359ba78831ec464)

- Added `luogu.json` and `-c` for paths, templates, extra files, and directories inside each problem folder. [default.json](default.json) is the only bundled preset.
- The outer folder keeps the problem ID. Statement templates can only append content. Use the original layout when updating existing problems.

### Workspace paths and portability · [dbe2ff6](https://github.com/LeoRonald08/luogu-fetch/commit/dbe2ff6f76add56d653b7075f29024f3436fda44)

- Added `workspace` and `-w` so the tool and workspace can live separately. The workspace still defaults to the script directory. Switching leaves existing files in place.
- Improved Windows path, filename, and line ending handling. Fixed relative workspace paths when moving from Windows to macOS.

### Documentation

- Provided the README, user guide, workspace conventions, and changelog in both Chinese and English. The English conventions are a reference translation. [Luogu/AGENTS.md](Luogu/AGENTS.md) remains authoritative.
- Clarified the tool root, script directory, workspace root, and current working directory. Corrected the instructions for creating and updating files in custom layouts.
- Documented PowerShell commands, Windows symlink permissions, and a [complete configuration example](docs/usage.en.md#complete-configuration-example) using every bundled template.
