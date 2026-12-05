# 第六章 · 旧接口速查

旧脚本不需要改动就能继续跑。新代码请用 [第三章](03-regression-plots.md)和
[第四章](04-latex-tables.md)的新入口。

## 6.1 旧名与新名对照

| 旧名称（`stats_utils.utils` 仍可导入） | 实际实现 |
| --- | --- |
| `regtable_latex(...)` | `stats_utils.latex.regtable_latex`，旧版回归表入口，直接写 `.tex` 文件 |
| `regout_latex(...)` | `stats_utils.latex.regout_latex`，把 `summary2().as_latex()` 写入文件 |
| `LATEX_SIGNIFICANCE_STARS` | `stats_utils.latex.STAR_LEVELS`，显著性档位默认值 |
| `LATEX_STAT_LABELS` | `stats_utils.latex.STAT_LABELS`，内置统计量标签表 |

## 6.2 `regtable_latex(path, caption, label, models, ...)`

旧版"一步写文件"入口，参数按位置传入，内部转调 `regression_table` 后直接写盘：

```python
from stats_utils.latex import regtable_latex   # 或 from stats_utils.utils import ...

regtable_latex(
    "tables/baseline.tex",
    "基准回归结果",
    "tab:baseline",
    [{"label": "(1)", "res": m1}, {"label": "(2)", "res": m2}],
    stats=("nobs", "r2"),
)
```

与 `regression_table` 的主要差异：模型列表按惯例每项是含 `label` 与 `res` 的
字典（`ModelSpec` 和裸结果对象实际也能透传）。`float_opts` 默认 `"[htbp]"`。
`star_map` 是旧参数名（等价 `star_levels`）。没有 `below`/`extra_rows`/
`add_stars_note` 等新参数。返回 `None`（直接写文件）。

## 6.3 `regout_latex(path, regres, mode="w+")`

不走本库排版，直接写 statsmodels 自带的 `regres.summary2().as_latex()`，父目录
自动创建。适合"就要 statsmodels 默认版式"的场景。
