# stats_utils 使用手册

基于 `stats_utils`（`stats-utils` v0.1.0，仓库 `git.nju.edu.cn:Haruka-Hua/stats_utils`）源代码整理。
所有接口说明与示例输出均与当前 `dev` 分支实现核对过。

> [!Warning]
> 本项目由 AI 辅助生成（vibe coding），代码审计与测试仍在进行中。生产环境使用请自行评估风险。

## 你要做什么，就去哪一章

| 你想做的事 | 去这里 |
| --- | --- |
| 装好这个库 | [第二章 安装与导入](02-installation.md) |
| 跑一个回归，看系数 | [第三章 快速回归与画图](03-regression-plots.md) |
| 画散点图、残差图 | [第三章 快速回归与画图](03-regression-plots.md) |
| 把回归结果排成论文表格 | [第四章 LaTeX 表格](04-latex-tables.md) |
| 手工做描述统计表、分组表 | [第四章 LaTeX 表格](04-latex-tables.md) |
| 让不会写代码的人用 Excel 改表 | [第五章 Excel 制表](05-excel-tables.md) |
| 改旧脚本、查旧接口 | [第六章 旧接口速查](06-legacy-api.md) |
| 查实现细节、工程行为 | [Engineering reference](engineering-reference.en.md)（英文） |

## 60 秒上手

装好之后（见[第二章](02-installation.md)），下面几行就是本库的核心用法：拟合两个回归，
直接排版成论文用的三线表。

```python
import pandas as pd
from stats_utils.utils import quick_ols
from stats_utils.latex import regression_table

df = pd.read_csv("data.csv")
models = [
    {"label": "(1)", "res": quick_ols(df, ["treat"], "y")},
    {"label": "(2)", "res": quick_ols(df, ["treat", "x_1"], "y", cov_type="HC1")},
]

regression_table(
    models, caption="基准回归结果", label="tab:baseline", stats=("nobs", "r2")
).write("tables/baseline.tex")
```

如果合作者在 Excel 里维护表格，用命令行（需要 `authoring` extra）：

```bash
uv run stats-utils table template -o mytable.xlsx   # 生成模板工作簿
# ……用 Excel/WPS 编辑 mytable.xlsx，改数字、改表头……
uv run stats-utils table check mytable.xlsx         # 校验
uv run stats-utils table render mytable.xlsx        # 生成 mytable.tex
uv run stats-utils table preview mytable.xlsx       # 编译并打开 PDF 预览
```

## 约定

- 手册中的**原始 LaTeX**：字符串不做转义，直接拼进 LaTeX 源码（公式、`\textbf{}` 可以直接写）。
- 手册中的**普通文本**：需要用 `escape_latex()` 或 `Cell.plain()` 处理 `_`、`%`、`&` 等特殊字符的文本。各入口默认走哪条通道，见[第四章的转义速查表](04-latex-tables.md#43-转义速查)。
- 参数表中的默认值取自函数签名。带 `*` 的参数是仅关键字参数（keyword-only）。
- 示例输出均为实际运行结果（随机数据除外），可以直接信赖。
- 实现细节、模块内部行为、异常清单集中在 [engineering-reference.en.md](engineering-reference.en.md)。
