# 第一章 · 这个库解决什么问题

## 1.1 定位

实证研究中"跑回归 → 制表 → 写进论文"的环节高度重复。每次都要整理系数、标准误、
显著性星号和样本量，再把数字排版成 booktabs 风格的三线表。`stats-utils` 把这些
体力活封装成一个 Python 库，目标是在不同的实证项目中**直接复用**：

1. **快速估计**：`quick_ols()` 一行代码拟合 OLS，支持常数项与稳健标准误。
2. **快速查看**：`quick_plot()` / `residual_plot()` 画散点与拟合线、残差图。
   `regout()` 把回归摘要和线性表达式保存成文本文件。
3. **LaTeX 制表**：`regression_table()` 把多个回归结果直接排版成论文用表格。
   通用表格（描述统计、分组表等）用 `LatexTable` 按行构建。
4. **不写代码的制表通道**：`stats_utils.authoring` 子模块（可选安装）允许在
   Excel 工作簿里编辑表格，再用命令行生成 LaTeX 源码，一键编译 PDF 预览。

## 1.2 全貌：一个脚本跑完整条链

下面这个脚本可以整体复制运行（改一下数据读取即可）。它展示本库的全部核心动作：
拟合回归、画图检查、排版论文表格。

```python
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from stats_utils.utils import quick_ols, quick_plot, residual_plot, regout
from stats_utils.latex import regression_table

# 1. 准备数据：y = 1 + 0.5*treat - 0.3*x_1 + noise
rng = np.random.default_rng(42)
n = 200
df = pd.DataFrame({
    "treat": rng.binomial(1, 0.5, n).astype(float),
    "x_1": rng.normal(size=n),
})
df["y"] = 1.0 + 0.5 * df["treat"] - 0.3 * df["x_1"] + rng.normal(size=n)

# 2. 拟合两个回归（第二列用 HC1 稳健标准误）
m1 = quick_ols(df, ["treat"], "y")
m2 = quick_ols(df, ["treat", "x_1"], "y", cov_type="HC1")

# 3. 画图检查
quick_plot(df, "x_1", "y", m2)
plt.savefig("figs/scatter.png", dpi=150)
plt.close()

# 4. 排版成论文表格，直接写 .tex 文件
regression_table(
    [{"label": "(1)", "res": m1}, {"label": "(2)", "res": m2}],
    caption="基准回归结果",
    label="tab:baseline",
    var_names={"treat": "处理变量", "x_1": r"$x_1$"},
    stats=("nobs", "r2"),
    note="括号内为稳健标准误。",
).write("tables/baseline.tex")
```

各步的参数和变化见后续章节：回归与画图在[第三章](03-regression-plots.md)，
表格排版在[第四章](04-latex-tables.md)。

## 1.3 设计上需要知道的三件事

- **字符串优先**。所有制表 API 的最终产物都是 LaTeX 源码字符串。`to_latex()`
  返回完整 `table` 浮动体，`to_tabular()` 只返回 `tabular` 环境，`write(path)`
  直接写文件。生成结果可读、可 diff、可手改。
- **横线最后才拼**。`top_rule` / `bottom_rule` 在渲染时才追加。因此
  `regression_table()` 返回的表对象还能继续 `add_row()`，新行永远在
  `\bottomrule` 之前。论文写作中临时补一行统计量，不需要重跑表格。
- **单元格字符串默认按原始 LaTeX 处理**。公式、`\textbf{}` 可以直接写进单元格。
  普通文本（含 `_`、`%` 等）要显式转义，见[第四章转义速查表](04-latex-tables.md#43-转义速查)。

其他设计决策（分层解耦、可选依赖最小化、新旧接口并存）属于工程细节，
见 [engineering reference](engineering-reference.en.md)。

## 1.4 模块地图

```text
stats_utils/
├── utils.py            # 快速回归/绘图/文本输出；旧 LaTeX 入口的转发
├── cli.py              # stats-utils 命令行入口
├── __main__.py         # 支持 python -m stats_utils
├── latex/              # LaTeX 制表（核心，纯标准库）
│   ├── core.py         #   LatexTable / Cell 表格构建器
│   ├── formatting.py   #   转义、数值格式化、显著性星号
│   └── regression.py   #   regression_table 及统计量规格
└── authoring/          # 可选：xlsx 工作簿制表（需要 openpyxl）
    ├── model.py        #   TableDocument 中间模型
    ├── xlsx.py         #   工作簿解析与模板生成
    ├── numbers.py      #   Excel 数字格式 → LaTeX 文本
    ├── commands.py     #   CLI 子命令实现
    └── preview.py      #   XeLaTeX 预览编译
```

| 模块 | 手册章节 |
| --- | --- |
| `stats_utils.utils` | [第三章](03-regression-plots.md) |
| `stats_utils.latex` | [第四章](04-latex-tables.md) |
| `stats_utils.authoring` 与 CLI | [第五章](05-excel-tables.md) |

## 1.5 运行环境与依赖

| 项目 | 要求 |
| --- | --- |
| Python | `>= 3.12`（仓库 `.python-version` 固定为 3.12） |
| 必装依赖 | `matplotlib>=3.11.2`、`numpy>=2.5.4`、`pandas>=3.0.6`、`statsmodels>=0.15.0` |
| 可选依赖 | `openpyxl>=3.1`（`authoring` extra，xlsx 制表需要） |
| 构建后端 | `uv_build>=0.12.19,<0.13.0`（src 布局） |

> [!Note]
> 依赖下限与 `pyproject.toml` 完全一致。`stats_utils.utils` 在导入时就会加载
> matplotlib / pandas / statsmodels。如果只做纯 LaTeX 排版，直接用
> `stats_utils.latex`（只依赖标准库）。

## 1.6 LaTeX 侧前置条件

生成的表格源码在论文工程中编译前，确认导言区加载了相应宏包：

```latex
\usepackage{booktabs}          % 三线表（toprule/midrule/bottomrule/cmidrule/addlinespace）
\usepackage{threeparttable}    % 仅当使用 notes_style="threeparttable" 时
```

- 所有表格默认使用 booktabs 命令，**`booktabs` 是必需的**。
- 表注版式选 `"threeparttable"`（长注释换行更好看）时需要 `threeparttable`。
- 含中文的表题/单元格建议用 XeLaTeX + `ctex` 编译，例如文档类
  `\documentclass[UTF8]{ctexart}`。`stats-utils table preview` 的预览模板即按
  此配置编写，需要本机安装 `xelatex`、`ctex` 与 `booktabs`。

## 1.7 默认约定

- 版本号 0.1.0，尚未发布到 PyPI，源码安装是唯一途径。
- 显著性星号默认档位：`* p<0.10`、`** p<0.05`、`*** p<0.01`，与多数中文
  经济学期刊习惯一致，可通过 `star_levels` 自定义。
- 表注第一段默认带 `注：` 前缀（`notes_prefix="注："`）。不需要时设为空串。
