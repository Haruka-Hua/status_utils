# 第二章 · 安装与导入

## 2.1 获取源码

```bash
git clone git@git.nju.edu.cn:Haruka-Hua/stats_utils.git
cd stats_utils
```

包代码在 `src/stats_utils/`，所以**不能**在仓库根目录直接 `import stats_utils`，
要先按下面任一方式安装（或把 `src/` 加进 `PYTHONPATH`，见
[工程手册](engineering-reference.en.md)）。

## 2.2 用 uv 安装（推荐）

仓库用 [uv](https://docs.astral.sh/uv/) 管理，带有 `uv.lock` 与
`.python-version`（3.12）。`uv sync` 会自动创建 `.venv` 并以可编辑方式装好本包。
按你的用途三选一：

```bash
# 1) 只做回归分析：装运行时依赖，不装 pytest 与 openpyxl
uv sync --no-dev

# 2) 仓库开发/测试：运行时依赖 + dev 组（pytest、openpyxl）
uv sync

# 3) 需要 xlsx 制表功能（authoring extra，即 openpyxl）
uv sync --extra authoring
```

| 安装命令 | 得到什么 | 适合谁 |
| --- | --- | --- |
| `uv sync --no-dev` | 运行时依赖 + 本包 | 只跑回归、只写 LaTeX 表格 |
| `uv sync` | 上述 + `pytest`、`openpyxl` | 在本仓库开发、跑测试 |
| `uv sync --extra authoring` | 运行时依赖 + `openpyxl`（默认还会带上 dev 组，想排除再加 `--no-dev`） | 需要 xlsx 制表 / `table` 命令 |

安装后统一用 `uv run <命令>` 执行，或在 shell 中激活虚拟环境
（`source .venv/bin/activate`）后直接敲命令。

> [!Note]
> 发布到 PyPI 后，外部项目可以改用：
> ```bash
> pip install stats-utils                 # 回归分析基础功能
> pip install "stats-utils[authoring]"    # 增加 xlsx 制表与 CLI
> ```
> 当前版本（0.1.0）尚未发布。

## 2.3 用 pip 安装

任何 Python >= 3.12 环境都可以做可编辑安装：

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e .                   # 基础功能
pip install -e ".[authoring]"      # 需要 xlsx 制表时
```

## 2.4 导入各模块

按需求导入对应模块即可，没有统一的顶层 API：

```python
# 快速回归与绘图（导入时会加载 matplotlib/pandas/statsmodels）
from stats_utils.utils import quick_ols, quick_plot, residual_plot, regout

# LaTeX 制表（排版层只依赖标准库，最轻）
from stats_utils.latex import LatexTable, Cell, regression_table
from stats_utils.latex import escape_latex, format_number, format_stars, significance_note

# 旧接口兼容（regtable_latex 等，详见第六章）
from stats_utils.utils import regtable_latex, regout_latex
from stats_utils.latex import regtable_latex, regout_latex
```

xlsx 制表子模块 `stats_utils.authoring` 是可选的：

```python
from stats_utils.authoring import read_xlsx, render_xlsx, write_template, TableDocument
```

要点：`import stats_utils.authoring` 本身不要求装 `openpyxl`，只有真正调用
`read_xlsx()` 等函数时才会加载它。没装时会抛出带安装提示的错误。

## 2.5 运行命令行

包安装后提供 `stats-utils` 启动器。三种等价写法：

```bash
uv run stats-utils table template -o mytable.xlsx   # 仓库内开发推荐
stats-utils table check mytable.xlsx                # 已激活 .venv 时
python -m stats_utils table render mytable.xlsx     # 直接走 __main__.py
```

- `--debug` 全局参数在出错时显示 Python traceback。
- 没装 `authoring` extra 时，`table` 子命令会打印
  `请运行：uv sync --extra authoring` 并返回码 1，不会抛 traceback。
- 子命令的完整用法见[第五章](05-excel-tables.md)。

## 2.6 验证安装

```bash
uv run python -c "from stats_utils.latex import regression_table; print('latex OK')"
uv run python -c "import stats_utils.authoring; print('authoring import OK')"
uv run stats-utils --help
```

在仓库中跑测试（测试目录尚在建设中）：

```bash
uv run pytest        # pyproject 配置 testpaths = ["tests"]
```

> [!Tip]
> 若本机安装了 TeX Live（含 `xelatex`、`ctex`、`booktabs`），
> `stats-utils table preview` 可以一键编译 PDF 预览，是验证整条链路最直观的方法。
