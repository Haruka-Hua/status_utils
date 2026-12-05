# stats_utils

> [!Warning]
> 这是一个完全由 vibe coding 生成的项目，代码审计与测试正在进行中，在生产环境中使用该项目造成的任何后果请自负。

基于 Python 的计量经济学工具包，封装常用的 OLS、绘图与 LaTeX 制表逻辑，方便在实证项目中直接复用。

环境使用 [uv](https://docs.astral.sh/uv/) 管理：

```bash
# 只做回归分析：不安装 openpyxl
uv sync --no-dev

# 仓库开发/测试（会安装 pytest 与 openpyxl）
uv sync

# 需要 xlsx 制表功能
uv sync --extra authoring
```

发布后也可以这样安装：

```bash
pip install stats-utils                 # 回归分析基础功能
pip install "stats-utils[authoring]"    # 增加 xlsx 制表与 CLI
```

## LaTeX 制表模块

模块位于 `stats_utils.latex`，核心设计是“字符串优先”：

- `regression_table(...)` 返回一个 `LatexTable` 对象；
- `LatexTable.to_latex()` 返回完整 `table` 环境源码；
- `LatexTable.to_tabular()` 只返回 `tabular` 环境，便于嵌入自定义浮动体；
- `LatexTable.write(path)` 将源码写入 `.tex` 文件，并自动创建父目录。

### 1. 回归表：最常见用法

```python
import pandas as pd

from stats_utils.latex import regression_table
from stats_utils.utils import quick_ols

df = pd.read_csv("data.csv")
m1 = quick_ols(df, ["treat"], "y")
m2 = quick_ols(df, ["treat", "x_1"], "y", cov_type="HC1")

models = [
    {"label": "(1)", "res": m1},
    {"label": "(2)", "res": m2},
]

table = regression_table(
    models,
    caption="基准回归结果",
    label="tab:baseline",
    var_names={
        "treat": "处理变量",
        "x_1": "控制变量",
    },
    stats=("nobs", "r2", "ar2"),
    extra_rows=[("个体固定效应", ["否", "是"])],
    note="括号内为稳健标准误。",
    add_stars_note=True,
)

table.write("tables/baseline.tex")
```

也可以直接链式写文件：

```python
regression_table(
    models,
    caption="基准回归结果",
    label="tab:baseline",
).write("tables/baseline.tex")
```

常用参数：

- `models`：支持 `ModelSpec`、`{"label": "(1)", "res": result}` 字典，或直接传结果对象（标签自动为 `(1)`、`(2)`）。
- `stats`：内置 `nobs`、`r2`、`ar2`、`f`、`aic`、`bic`、`llf`，也支持自定义 `StatSpec`。
- `extra_rows`：固定效应、样本区间等自定义行；标量值会自动复制到所有模型列。
- `below`：`"se"`（标准误）、`"t"`（t 值）或 `"none"`；也可传序列同时报告两者，如 `below=("se", "t")`——每个系数下输出两行，标准误用 `()`、t 值用 `[]` 包裹。
- `depvar_title`：多模型时生成跨列被解释变量标题。
- `float_opts`：`"htbp"` 或 `"[htbp]"` 均可。
- `notes_style="threeparttable"`：长注释场景，需要 LaTeX 端加载 `threeparttable`。

### 2. 预览源码或嵌入自定义浮动体

```python
table = regression_table(models, caption="基准回归结果", label="tab:baseline")

print(table.to_latex())   # 完整 table 环境
print(table)              # 等价于 to_latex()

print(table.to_tabular()) # 只有 tabular 环境
```

`regression_table` 返回的表格对象仍可继续加工。由于 `bottom_rule` 在渲染时才追加，新增行会位于 `\bottomrule` 之前：

```python
table.add_rule("midrule")
table.add_row("样本区间", "2010--2020", "2010--2020")
table.write("tables/baseline.tex")
```

如果需要把自定义行放在统计量之前，优先使用 `extra_rows` 参数。

### 3. 通用表格

```python
from stats_utils.latex import Cell, LatexTable

table = (
    LatexTable(
        ["l", "c", "c"],
        caption="描述统计",
        label="tab:desc",
        top_rule="toprule",
        bottom_rule="bottomrule",
        notes="括号内为标准差。",
        font=r"\small",
    )
    .add_header("变量", "均值", "标准差")
    .add_row(Cell.plain("收益率_1"), "0.012", "(0.034)")
    .add_row("样本量", "1,000", "")
)

table.write("tables/desc.tex")
```

常用方法：

- `add_row(...)`：追加一行；支持 `Cell`、字符串、`None`（空格子）。
- `add_header(...)`：追加表头，默认在其后加 `\midrule`。
- `add_group_header(title, start, end)`：跨列分组表头 + `\cmidrule`。
- `add_rule("toprule" | "midrule" | "bottomrule" | "hline" | "cmidrule" | "addlinespace")`。
- `add_raw(...)`：插入任意原始 LaTeX。
- `blank_row()`：追加空行。

`top_rule` / `bottom_rule` 是构造参数，默认不自动添加；需要 booktabs 上下线时显式传入。若手动调用 `add_rule("bottomrule")`，不要再设置 `bottom_rule="bottomrule"`，否则会重复。

### 4. 转义与原始 LaTeX

底层字符串默认按**原始 LaTeX** 处理，因此公式、加粗等可以直接写：

```python
table.add_row(r"$x_1$", r"0.123$^{***}$")
```

普通文本中的下划线、百分号等特殊字符需要转义：

```python
from stats_utils.latex import Cell, escape_latex

table.add_row(Cell.plain("变量_1"), "0.1")
table.add_row("变量_1", "0.1", escape=True)
table.add_row(escape_latex("变量_1"), "0.1")
```

回归表中：

- `var_names` 的值按原始 LaTeX 处理，适合写 `r"$x_1$"`；
- 没有出现在 `var_names` 中的变量名默认自动转义，避免 `x_1` 破坏文档；
- `caption`、`label`、`note`、`extra_rows` 默认原始 LaTeX；
- `note` 默认会自动加 `注：` 前缀；如果正文已经以“注：”开头，请设置 `notes_prefix=""`。

### 5. 旧接口兼容

已有脚本可以继续使用：

```python
from stats_utils.utils import regtable_latex

regtable_latex(
    "tables/baseline.tex",
    "基准回归结果",
    "tab:baseline",
    models,
    stats=("nobs", "r2"),
)
```

`stats_utils.utils` 继续导出：

- `regtable_latex`
- `regout_latex`
- `LATEX_SIGNIFICANCE_STARS`
- `LATEX_STAT_LABELS`

新代码建议使用 `stats_utils.latex.regression_table` 或 `stats_utils.latex.LatexTable`。

## 不写代码：XLSX 模板 + CLI

xlsx 制表功能是**可选子模块** `stats_utils.authoring`。基础回归路径不会导入它，也不会安装 `openpyxl`。

基础 wheel 仍会包含 `authoring` 源码文件，但不会导入；只有安装 `authoring` extra 后才会使用。若要求连源码文件都不随基础包安装，需要拆成独立发行包。

基础安装也会提供 `stats-utils` 启动器；未安装 extra 时，`table` 子命令会提示安装，回归分析不需要使用它。

### 1. 生成模板

```bash
uv run stats-utils table template -o mytable.xlsx
```

模板包含三个工作表：

- `Table`：表格主体。横向合并单元格表示 LaTeX 跨列；前 `header_rows` 行为表头。
- `Meta`：caption、label、notes、列对齐等配置。
- `说明`：使用说明。

### 2. 编辑规则

`Meta` 工作表的常用键：

| 键                             | 默认值                       | 说明                                  |
| ------------------------------ | ---------------------------- | ------------------------------------- |
| `caption`                    | 无                           | 表题                                  |
| `label`                      | 无                           | 表标签，不转义                        |
| `notes`                      | 无                           | 表注，单元格内换行会拆成多段          |
| `notes_style`                | `plain`                    | `plain` 或 `threeparttable`       |
| `header_rows`                | `1`                        | 表头行数，允许 0                      |
| `align`                      | `l` + 其余 `c`           | 仅支持 `l/c/r`，长度等于列数        |
| `top_rule` / `bottom_rule` | `toprule` / `bottomrule` | 设为 `none` 可取消                  |
| `auto_cmidrule`              | `true`                     | 合并表头自动生成 cmidrule             |
| `escape_mode`                | `text`                     | `text` 转义普通文本；`raw` 不转义 |
| `font`                       | 无                           | 如 `\small`                         |
| `float_opts`                 | `htbp`                     | 浮动体位置                            |

规则：

- 表体中完全空白的一行渲染为 `\addlinespace`，用于分组间距；尾部空行自动丢弃。
- 只支持横向合并；纵向合并会报错。
- 普通文本中的 `_`、`%`、`&` 会自动转义；`$...$` 中的数学公式保留。
- 数值会尽量按 Excel 显示格式转换：固定小数、百分比、千分位等常见格式。
- 公式只读取缓存值；没有缓存值时会提示“复制为值”。

### 3. 校验与生成

```bash
uv run stats-utils table check mytable.xlsx
uv run stats-utils table render mytable.xlsx
# 默认生成 mytable.tex
```

也可以只输出源码：

```bash
uv run stats-utils table render mytable.xlsx --stdout
```

### 4. 预览

```bash
uv run stats-utils table preview mytable.xlsx
```

预览会生成临时 `ctexart` 文档并调用 `xelatex` 编译，然后打开 PDF；需要本机安装 XeLaTeX、`ctex`、`booktabs`。`--keep` 保留临时 `.tex/.log`，`--no-open` 不自动打开。

### 5. 程序化调用

```python
from stats_utils.authoring import read_xlsx, write_template

write_template("mytable.xlsx")
document = read_xlsx("mytable.xlsx")
table = document.to_latex_table()
table.write("mytable.tex")
```

- `import stats_utils.authoring` 本身不要求 `openpyxl`；调用 `read_xlsx` / `write_template` 时才导入。
- 缺少可选依赖时，CLI 会提示：

  ```bash
  uv sync --extra authoring
  ```

当前仅支持 `.xlsx`；CSV 和图形界面暂未实现。

## LaTeX 前置条件

- 通用表格使用 `booktabs`，编译前需要在导言区加载：

  ```latex
  \usepackage{booktabs}
  ```
- 使用 `notes_style="threeparttable"` 时需要：

  ```latex
  \usepackage{threeparttable}
  ```
- 含中文的表格建议使用 XeLaTeX 与 `ctex`，例如：

  ```latex
  \documentclass[UTF8]{ctexart}
  ```

## 现有工具

除 LaTeX 制表外，`stats_utils.utils` 还提供：

- `quick_ols(data, x_n, y_n, ...)`：快速拟合 OLS；
- `quick_plot(...)`：散点图与拟合线；
- `residual_plot(...)`：残差图；
- `regout(...)`：把回归摘要与线性表达式写入文本文件。

## 测试

```bash
uv run pytest
```

测试使用临时目录；如果本机安装了 XeLaTeX 及相应宏包，还会编译生成的中文表格进行端到端校验。
