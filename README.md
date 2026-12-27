# Argus

**哪一行把后半篇教程都变成了代码？** 把一份 Markdown 笔记或整个文档目录交给 Argus，就能找到忘了收尾的代码块，看到文件名、行号和修改建议。

[![CI](https://github.com/YifanLiu-AI/hackathon2512/actions/workflows/ci.yml/badge.svg)](https://github.com/YifanLiu-AI/hackathon2512/actions/workflows/ci.yml) [![Windows CLI](https://github.com/YifanLiu-AI/hackathon2512/actions/workflows/build-exe.yml/badge.svg)](https://github.com/YifanLiu-AI/hackathon2512/actions/workflows/build-exe.yml) [![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-306998)](pyproject.toml) [![MIT](https://img.shields.io/badge/license-MIT-087f73)](LICENSE)

## 先找出示例里的错误

安装 Python 3.10 或更新版本后，打开终端运行下面三行。也可以[下载源码](https://github.com/YifanLiu-AI/hackathon2512/archive/refs/heads/master.zip)，解压后在项目目录运行最后一行。

```bash
git clone https://github.com/YifanLiu-AI/hackathon2512.git
cd hackathon2512
python main.py examples
```

```text
已读 2 份文档，找到 2 个完整代码块，1 条提示，0 个读取问题。
incomplete.md:3 · 代码块没有结束。请在末尾另起一行，补上和开头相同的标记。
```

打开 [incomplete.md 的第 3 行](https://github.com/YifanLiu-AI/hackathon2512/blob/master/examples/incomplete.md#L3)，你会看到 `~~~python`。在文件末尾另起一行补上 `~~~`，再运行一次，提示就消失了。Argus 只读原文，不执行里面的代码。

## 检查自己的笔记

```bash
python main.py "我的笔记.md"
python main.py docs --strict
```

**读一份文件**时，Argus 会列出每个完整代码块的位置、语言和长度。[另一份示例](examples/response.md)的结果如下。

```text
找到 2 个完整代码块。
第 3 行开始 · python · 2 行
第 8 行开始 · bash · 1 行
```

**读整个目录**时，终端只列出需要你处理的地方，包括没写语言名、内容为空和缺少结束标记。纯文字页会计入文件总数，读不出的文件会单独列出。Argus 会逐层寻找 UTF-8 的 `.md` 和 `.markdown` 文件，跳过符号链接、版本库元数据、依赖和常见构建目录。

## 接到写作流程里

| 想做什么 | 命令 |
|---|---|
| 读取另一个程序输出的文字 | `cat answer.md \| python main.py -` |
| 把带行号的检查表贴到讨论里 | `python main.py examples --format markdown` |
| 取回每个文件、代码块和问题 | `python main.py examples --format json` |
| 有问题时让构建失败 | `python main.py docs --strict` |

目录 JSON 包含 `summary`、`files` 和 `errors`。例如，上面的示例会在 `files[0].issues` 中返回 `{"line": 3, "code": "unclosed-fence"}`。原有的 `--inspect 文件名` 仍默认返回单文件 JSON，加上 `--strict` 会包含问题明细。

检查完成返回 0。严格模式有提示时返回 1。读取失败、目录里没有 Markdown 或参数有误时返回 2，已读完的文件仍会出现在报告中。

支持反引号和波浪号围成的代码块。引用或列表内的复杂缩进建议再用编辑器预览确认。

<details>
<summary>安装命令行工具、跑测试或制作便携包</summary>

用 [uv](https://docs.astral.sh/uv/) 在仓库根目录运行。

```bash
uv sync --locked
uv run --locked argus-inspect examples
make check
make release-bundle
```

没有 Make 时，直接运行 `uv run --locked python -m pytest -q` 和 `uv run --locked python scripts/release_bundle.py`。便携包、源码包和 SHA-256 清单都会出现在 `dist/`。把 `argus-inspect-2.0.0.dev0.pyz` 复制到另一台装有 Python 的电脑，就能用 `python argus-inspect-2.0.0.dev0.pyz docs` 检查整个目录。

也可以用 `docker compose build argus` 和 `docker compose run --rm argus` 试用容器里自带的单文件示例。

</details>

[使用场景](docs/PRD.md) · [代码块识别](src/argus/inspector.py) · [目录检查](src/argus/folder.py) · [回归用例](tests/test_folder.py) · [MIT](LICENSE)

当前版本是离线命令行工具。[v1.2.0](https://github.com/YifanLiu-AI/hackathon2512/releases/tag/v1.2.0) 是早期桌面原型。试用本文的命令请下载当前分支的源码。
