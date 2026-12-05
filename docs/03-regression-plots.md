# 第三章 · 快速回归与画图

这章覆盖四个函数：`quick_ols`（拟合）、`quick_plot` / `residual_plot`（画图）、
`regout`（保存文本摘要）。先看完整用法，再查参数。

## 3.1 完整示例：拟合、看图、存摘要

以下脚本已实测可运行（matplotlib 后端换 `"Agg"` 即可在无显示器环境出图）：

```python
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from stats_utils.utils import quick_ols, quick_plot, residual_plot, regout

# 1. 构造示例数据：y = 1 + 0.5*treat - 0.3*x_1 + noise
rng = np.random.default_rng(42)
n = 200
df = pd.DataFrame({
    "treat": rng.binomial(1, 0.5, n).astype(float),
    "x_1": rng.normal(size=n),
})
df["y"] = 1.0 + 0.5 * df["treat"] - 0.3 * df["x_1"] + rng.normal(size=n)

# 2. 快速 OLS + HC1 稳健标准误
res = quick_ols(df, ["treat", "x_1"], "y", cov_type="HC1")
print(res.params.round(4).to_dict())
# {'const': 0.906, 'treat': 0.5746, 'x_1': -0.277}

# 3. 可视化检查
quick_plot(df, "x_1", "y", res)
plt.title("散点与拟合值")
plt.savefig("figs/scatter.png", dpi=150)
plt.close()

residual_plot(df, "x_1", res)
plt.title("残差图")
plt.savefig("figs/residual.png", dpi=150)
plt.close()

# 4. 摘要存成文本文件（自动创建 outputs/ 目录）
regout("outputs/reg_summary.txt", res)
```

画图函数只往当前 figure 上画图、设轴标签，**不调用 `plt.show()`**，保存还是展示
由你决定。

拟合结果可以直接交给 `regression_table()` 排版成论文表格，见
[第四章](04-latex-tables.md#模型列直接排版)。

## 3.2 `quick_ols`：快速拟合 OLS

```python
quick_ols(
    data: pd.DataFrame,
    x_n: list[str],
    y_n: str,
    missing: str = "drop",
    hasconst: bool = True,
    cov_type: str = "nonrobust",
) -> statsmodels 回归结果对象
```

| 参数 | 类型/默认 | 说明 |
| --- | --- | --- |
| `data` | `pd.DataFrame` | 包含所有变量的数据框 |
| `x_n` | `list[str]` | 解释变量列名 |
| `y_n` | `str` | 被解释变量列名 |
| `missing` | `"drop"` | 缺失值处理方式，直接交给 `sm.OLS` |
| `hasconst` | `True` | 是否自动添加常数项（`sm.add_constant`） |
| `cov_type` | `"nonrobust"` | 协方差类型，如 `"HC1"`（稳健标准误）、`"HC3"` 等 |

- **返回**：statsmodels 的结果对象（`RegressionResultsWrapper`），带
  `params`、`bse`、`tvalues`、`pvalues`、`rsquared`、`nobs` 等属性。
- **副作用**：无。不修改输入 `data`。

## 3.3 `quick_plot`：散点图与拟合线

```python
quick_plot(
    data: pd.DataFrame,
    x_n: str,
    y_n: str,
    reg_res,                # 回归结果对象
    scatter: bool = True,
    reg_line: bool = True,
    line: bool = False,
) -> None
```

| 参数 | 类型/默认 | 说明 |
| --- | --- | --- |
| `data` | `pd.DataFrame` | 输入数据 |
| `x_n` / `y_n` | `str` | 横轴/纵轴变量列名 |
| `reg_res` | 回归结果 | 用于读取 `fittedvalues` 绘制拟合值线 |
| `scatter` | `True` | 是否画散点 |
| `reg_line` | `True` | 是否画拟合值线（`x` 对 `fittedvalues`） |
| `line` | `False` | 是否按原始顺序连接 `(x, y)` 观测点 |

多变量回归中 `reg_line` 画的是"拟合值对某个 x"的示意线，注意解读边界。

## 3.4 `residual_plot`：残差图

```python
residual_plot(data: pd.DataFrame, x_n: str, reg_res) -> None
```

以 `x_n` 为横轴、`reg_res.resid` 为纵轴画散点，叠加 `y=0` 水平线。
适合检查异方差与形态。

## 3.5 `regout`：回归摘要写入文本

```python
regout(
    path: str,
    regres,                     # 回归结果对象
    mode: str = "w+",
    has_const: bool = True,
) -> None
```

| 参数 | 类型/默认 | 说明 |
| --- | --- | --- |
| `path` | `str` | 输出文件路径。父目录自动创建 |
| `regres` | 回归结果 | 写入 `regres.summary().as_text()` 全文 |
| `mode` | `"w+"` | 文件打开模式 |
| `has_const` | `True` | 第一个系数是否视为常数项。`False` 时按普通回归元书写 |

文件末尾追加一行线性表达式（系数保留 4 位小数），实测输出：

```text
model: y = (0.9060) + (0.5746)treat + (-0.2770)x_1
```

## 3.6 与制表衔接

拟合结果可以直接喂给 `regression_table`：

```python
from stats_utils.latex import regression_table

m1 = quick_ols(df, ["treat"], "y")
m2 = quick_ols(df, ["treat", "x_1"], "y", cov_type="HC1")
table = regression_table(
    [{"label": "(1)", "res": m1}, {"label": "(2)", "res": m2}],
    caption="基准回归结果",
    label="tab:baseline",
    var_names={"treat": "处理变量", "x_1": r"$x_1$"},
    note="括号内为稳健标准误。",
    add_stars_note=True,
)
table.write("tables/baseline.tex")
```

完整参数见[第四章](04-latex-tables.md)。

> [!Note]
> 本模块导入时会加载 `matplotlib.pyplot`、`pandas`、`statsmodels`。
> 如果只做 LaTeX 排版，请导入 `stats_utils.latex`（纯标准库）。
> 旧接口 `regtable_latex` 等的用法见[第六章](06-legacy-api.md)。
