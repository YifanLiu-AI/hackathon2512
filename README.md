# Argus

**把 AI 的回答贴进 Markdown 后，后半篇文章都变成了代码？** 通常是某个代码块少了结束标记。把文件交给 Argus，它会告诉你从哪一行开始检查。

[![CI](https://github.com/YifanLiu-AI/hackathon2512/actions/workflows/ci.yml/badge.svg)](https://github.com/YifanLiu-AI/hackathon2512/actions/workflows/ci.yml) [![Windows CLI](https://github.com/YifanLiu-AI/hackathon2512/actions/workflows/build-exe.yml/badge.svg)](https://github.com/YifanLiu-AI/hackathon2512/actions/workflows/build-exe.yml) [![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-306998)](pyproject.toml) [![MIT](https://img.shields.io/badge/license-MIT-087f73)](LICENSE)

比如，[这份回答](examples/incomplete.md)的第 3 行用 `~~~python` 开了一个代码块，却忘了收尾。

```bash
python main.py examples/incomplete.md
```

```text
第 3 行 · 代码块没有结束。请在末尾另起一行，补上和开头相同的标记。
```

在文件末尾单独加一行 `~~~` 就修好了。Argus 只读文本，不会运行里面的代码。

## 试一份自己的文件

装好 Python 3.10 或更新版本后，复制这三行。无需安装其他包。

```bash
git clone https://github.com/YifanLiu-AI/hackathon2512.git
cd hackathon2512
python main.py examples/response.md
```

[示例文件](examples/response.md)里有一段 Python 和一段 Bash。你会看到它们的位置和长度。

```text
找到 2 个完整代码块。
第 3 行开始 · python · 2 行
第 8 行开始 · bash · 1 行
```

把 `examples/response.md` 换成你的文件名，比如 `python main.py "我的笔记.md"`。遇到空代码块、漏写语言名或没有配对的标记，Argus 也会给出提示。

## 写进自己的工作流

| 想做什么 | 怎么跑 |
|---|---|
| 读取上一个命令的输出 | `cat answer.md \| python main.py -` |
| 给脚本返回 JSON | `python main.py answer.md --format json` |
| 把结果贴到文档里 | `python main.py answer.md --format markdown` |
| 有问题时让检查失败 | `python main.py answer.md --strict` |

`--strict` 发现问题时返回 1，文件打不开或参数有误时返回 2。原有的 `--inspect 文件名` 仍默认输出 JSON。支持反引号和波浪号围成的代码块，嵌套列表和引用中的复杂排版建议再用 Markdown 预览确认。

<details>
<summary>安装命令行工具、运行测试或打包</summary>

装好 [uv](https://docs.astral.sh/uv/) 后，在仓库根目录运行。

```bash
uv sync --locked
uv run --locked argus-inspect examples/response.md
uv run --locked python -m pytest -q
uv run --locked python scripts/release_bundle.py
```

想带走一个文件，可以复制 `dist/argus-inspect-2.0.0.dev0.pyz`，再用 `python argus-inspect-2.0.0.dev0.pyz answer.md` 打开。源码包和 SHA-256 清单也在 `dist/`。用 Docker 的读者可以运行 `docker compose build argus` 和 `docker compose run --rm argus` 试用内置示例。

</details>

[扫描逻辑](src/argus/inspector.py) · [测试用例](tests/test_markdown.py) · [MIT](LICENSE)

当前版本是离线命令行工具。[v1.2.0](https://github.com/YifanLiu-AI/hackathon2512/releases/tag/v1.2.0) 是早期桌面原型，试用上面的命令请下载当前分支的源码。
