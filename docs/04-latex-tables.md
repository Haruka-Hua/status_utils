# 第四章 · LaTeX 表格

两个入口：回归结果表用 `regression_table()`，手工表（描述统计、分组表）用
`LatexTable`。转义规则和排错在章末，随查随用。

| 场景 | 入口 |
| --- | --- |
| 论文基准回归表（多列、系数+标准误+星号+统计量） | `regression_table()`，见 4.1 |
| 描述统计表、分组统计表、任意手工三线表 | `LatexTable` + `Cell`，见 4.4 |
| 只要 `tabular` 源码嵌入自己的浮动体 | `LatexTable.to_tabular()` |
| 自定义统计量行（如组内 R²、组数） | `StatSpec`，见 4.2 |
| 旧脚本不改代码继续跑 | [第六章](06-legacy-api.md) |

## 4.1 回归表：先看完整例子

```python
import numpy as np
import pandas as pd

from stats_utils.latex import regression_table
from stats_utils.utils import quick_ols

rng = np.random.default_rng(42)
n = 200
df = pd.DataFrame({
    "treat": rng.binomial(1, 0.5, n).astype(float),
    "x_1": rng.normal(size=n),
})
df["y"] = 1.0 + 0.5 * df["treat"] - 0.3 * df["x_1"] + rng.normal(size=n)

m1 = quick_ols(df, ["treat"], "y")
m2 = quick_ols(df, ["treat", "x_1"], "y", cov_type="HC1")

table = regression_table(
    [{"label": "(1)", "res": m1}, {"label": "(2)", "res": m2}],
    caption="基准回归结果",
    label="tab:baseline",
    var_names={"treat": "处理变量", "x_1": r"$x_1$"},
    stats=("nobs", "r2", "ar2"),
    extra_rows=[("个体固定效应", ["否", "是"])],
    note="括号内为稳健标准误。",
    add_stars_note=True,
)
print(table.to_latex())
```

实测输出：

```latex
\begin{table}[htbp]
\centering
\caption{基准回归结果}
\label{tab:baseline}
\small
\begin{tabular}{lcc}
\toprule
 & (1) & (2)\\
\midrule
const & 0.9566$^{***}$ & 0.9060$^{***}$\\
 & (0.1029) & (0.1051)\\
\addlinespace
处理变量 & 0.4597$^{***}$ & 0.5746$^{***}$\\
 & (0.1485) & (0.1453)\\
\addlinespace
$x_1$ &  & $-$0.2770$^{***}$\\
 &  & (0.0744)\\
\midrule
观测值数 & 200 & 200\\
$R^2$ & 0.046 & 0.113\\
调整 $R^2$ & 0.041 & 0.104\\
个体固定效应 & 否 & 是\\
\bottomrule
\end{tabular}
\par\vspace{3pt}
{\footnotesize 注：括号内为稳健标准误。\par ***、**、* 分别表示在 1%、5%、10% 的水平上显著。}
\end{table}
```

读这张表时注意几点：表头行第一格为空是 `first_col_title=""` 的默认效果，每个
变量的第二行（标准误行）首列同样是空格子。负系数排版为数学减号 `$-$0.2770`。
要把自定义行放在统计量**之前**，用 `extra_rows`。事后 `add_row` 只会追加在表体
尾部（`\bottomrule` 之前）。

### 模型列直接排版

第三章的拟合结果可以直接传进来（`[03-regression-plots.md 的 3.6 节](03-regression-plots.md#36-与制表衔接)）。

## 4.2 `regression_table()` 参数

```python
regression_table(
    models, *, caption=None, label=None, var_names=None, depvar_title=None,
    first_col_title="", note=None, coef_digits=4, se_digits=None, t_digits=None,
    stat_digits=3, stats=("nobs", "r2"), star_levels=STAR_LEVELS, below="se",
    include_intercept=True, var_order=None, drop_vars=(), extra_rows=(),
    add_stars_note=False, escape_default_names=True, float_opts="htbp",
    font=r"\small", tabcolsep=None, arraystretch=None,
    notes_style="plain", notes_prefix="注：",
) -> LatexTable
```

| 参数 | 默认 | 说明 |
| --- | --- | --- |
| `models` | 必填 | 模型列序列，见下方"模型规格" |
| `caption` / `label` | `None` | 表题/标签，原始 LaTeX |
| `var_names` | `None` | `{变量名: 显示名}` 映射。值按原始 LaTeX 处理，未映射的变量名默认自动转义 |
| `depvar_title` | `None` | 跨列被解释变量标题。仅多模型时输出，并自动加 `\cmidrule` |
| `first_col_title` | `""` | 表头第一列文字 |
| `note` | `None` | 表注（str 或 str 序列），原始 LaTeX |
| `coef_digits` / `se_digits` / `t_digits` | `4` / `None` / `None` | 系数小数位 / 标准误行小数位 / t 值行小数位（`None` 时跟随前者） |
| `stat_digits` | `3` | 表尾统计量小数位 |
| `stats` | `("nobs", "r2")` | 表尾统计量：内置名或 `StatSpec`，见下表 |
| `star_levels` | `STAR_LEVELS` | 显著性档位 `((0.10,"*"),(0.05,"**"),(0.01,"***"))`，优先匹配最严格档 |
| `below` | `"se"` | 系数下方第二行：`"se"` 标准误、`"t"` t 值、`"none"` 省略；也可传序列同时报告两者，如 `below=("se", "t")`，此时每个系数输出两行，标准误用 `()`、t 值用 `[]` 包裹，单数据源时统一为 `()` |
| `include_intercept` | `True` | 是否保留常数项（识别 `const`/`Intercept` 等名称） |
| `var_order` | `None` | 显式变量顺序，即表内行序。包含不存在的变量时报错 |
| `drop_vars` | `()` | 排除的变量名 |
| `extra_rows` | `()` | 表尾附加行 `(标签, 值)`。值为标量字符串时自动复制到所有模型列，为序列时长度必须等于模型数 |
| `add_stars_note` | `False` | 自动追加显著性说明句（`significance_note()` 生成） |
| `escape_default_names` | `True` | 未映射变量名是否转义 |
| `float_opts` / `font` / `tabcolsep` / `arraystretch` / `notes_style` / `notes_prefix` | 同 `LatexTable` | 透传给底层表对象。回归表 `font` 默认就是 `r"\small"` |

### 模型规格：三种写法

```python
from stats_utils.latex import ModelSpec

# 1) ModelSpec 对象（字段名是 result）
models = [ModelSpec(result=m1, label="(1)"), ModelSpec(m2)]

# 2) 字典：res/result 任一 + 可选 label
models = [{"label": "(1)", "res": m1}, {"label": "(2)", "res": m2}]

# 3) 裸结果对象：标签自动编号 (1)、(2)…
models = [m1, m2]
```

`label` 为 `None`/空串时自动用 `(index+1)`。结果对象只要有 `params`（必须）、
`bse`、`pvalues` 等属性就能读，因此 statsmodels 的常见结果（OLS、面板模型等）
都适用。某模型缺某个变量时，对应单元格留空。

### 内置统计量与自定义统计量

| 名称 | 标签 | 读取的属性 | 小数位 |
| --- | --- | --- | --- |
| `nobs` | 观测值数 | `nobs` | 固定 0 位 |
| `r2` | `$R^2$` | `rsquared` | `stat_digits` |
| `ar2` | 调整 $R^2$ | `rsquared_adj` | `stat_digits` |
| `f` | `$F$ 统计量` | `fvalue` | `stat_digits` |
| `aic` | AIC | `aic` | `stat_digits` |
| `bic` | BIC | `bic` | `stat_digits` |
| `llf` | 对数似然 | `llf` | `stat_digits` |

自定义统计量用 `StatSpec(label, getter, digits=None, na="--")`。`getter` 接收
结果对象，返回数值或字符串（字符串原样输出），取不到值（异常或 `None`）显示
`na`：

```python
from stats_utils.latex import StatSpec

stats = (
    "nobs",
    StatSpec(label=r"组数", getter=lambda res: 30, digits=0),
    StatSpec(label="政策时点", getter=lambda res: "2015"),  # 字符串原样输出
)
```

### 行序与结构规则

- 变量行顺序：按模型依次取并集（首个模型优先），可用 `var_order` 强制。
- 显著性星号以 `0.4597$^{***}$` 形式上标附加。缺失值 `--` 不加星。
- 每个变量行之间自动 `\addlinespace`，统计量区域前有 `\midrule`。
- 表结构固定为：（可选 depvar 行）→ 表头+`\midrule` → 系数行（+第二行）→
  `\midrule` → 统计量 → 附加行。`\toprule`/`\bottomrule` 由构造参数在渲染时补上。

## 4.3 转义速查

不同入口对"要不要转义"的处理不一样：

| 内容 | 默认处理 | 想要另一种时 |
| --- | --- | --- |
| `add_row` 等传入的普通 `str` 单元格 | 原始 LaTeX，不转义 | 传 `escape=True`，或用 `Cell.plain()` / `escape_latex()` |
| `Cell.plain(text)` | 自动 `escape_latex` | 改用 `Cell(text)` 即原始 |
| `regression_table` 的 `var_names` 值 | 原始 LaTeX（可写 `r"$x_1$"`） | 无 |
| 未出现在 `var_names` 的变量名 | 自动转义（`escape_default_names=True`） | 传 `escape_default_names=False` |
| `caption` / `label` / `note` / `extra_rows` | 原始 LaTeX | 需要转义时自己调用 `escape_latex()` |
| `note` 第一段 | 自动加前缀 `注：`（`notes_prefix`） | `notes_prefix=""` 取消。正文已含"注："时务必清空 |

`escape_latex` 转义这十个字符：`\ & % $ # _ { } ~ ^`。注意它**连 `$` 也转义**，
所以数学公式必须按"原始 LaTeX"写入，不要经过转义。

## 4.4 手工表：`LatexTable` 与 `Cell`

先看一个描述统计表的完整例子（实测输出）：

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
    .add_group_header("分组 A", 2, 3, bold=True)
    .add_row("样本量", "1,000", "")
)
print(table.to_latex())
```

```latex
\begin{table}[htbp]
\centering
\caption{描述统计}
\label{tab:desc}
\small
\begin{tabular}{lcc}
\toprule
变量 & 均值 & 标准差\\
\midrule
收益率\_1 & 0.012 & (0.034)\\
 & \multicolumn{2}{c}{\textbf{分组 A}}\\
\cmidrule(lr){2-3}
样本量 & 1,000 & \\
\bottomrule
\end{tabular}
\par\vspace{3pt}
{\footnotesize 注：括号内为标准差。}
\end{table}
```

注意 `Cell.plain("收益率_1")` 把 `_` 转成了 `\_`，而 `add_row` 默认不转义。

### `Cell`

```python
Cell(text="", colspan=1, align=None, bold=False)
Cell.plain(text, *, colspan=1, align=None, bold=False) -> Cell   # 内容自动转义
```

| 字段 | 类型/默认 | 说明 |
| --- | --- | --- |
| `text` | `str = ""` | 内容，按原始 LaTeX 处理 |
| `colspan` | `int = 1` | 跨列数，必须正整数。`>1` 时渲染为 `\multicolumn` |
| `align` | `str \| None` | 跨列对齐，如 `"c"`、`"l"`、`"p{3cm}"`。`None` 时跨列默认居中 |
| `bold` | `bool = False` | 是否包裹 `\textbf{}` |

### 构造函数

```python
LatexTable(columns, *, ncols=None, top_rule=None, bottom_rule=None,
           caption=None, label=None, float_opts="htbp",
           environment="table", centering=True, font=None,
           tabcolsep=None, arraystretch=None, notes=None,
           notes_style="plain", notes_prefix="注：", strict=True)
```

| 参数 | 类型/默认 | 说明 |
| --- | --- | --- |
| `columns` | `str \| Sequence[str]` | 列格式。`"lccc"` 或 `["l","c","c"]`。传序列时可推断列数并按行校验 |
| `ncols` | `int \| None` | 显式列数。字符串列格式想启用行校验时使用 |
| `top_rule` | `str \| None` | 渲染时自动放在表体前：`"toprule"` / `"hline"` |
| `bottom_rule` | `str \| None` | 渲染时自动放在表体后：`"toprule"` / `"midrule"` / `"bottomrule"` / `"hline"` |
| `caption` / `label` | `str \| None` | 表题与标签，原始 LaTeX |
| `float_opts` | `str = "htbp"` | 浮动体位置。`"htbp"`、`"[htbp]"`、`""` 均可 |
| `environment` | `"table"` \| `"table*"` | 双栏文档可用 `"table*"` |
| `centering` | `bool = True` | 是否输出 `\centering` |
| `font` | `str \| None` | 字号命令，如 `r"\small"`。空/None 不输出 |
| `tabcolsep` | `str \| None` | `"4pt"` 生成 `\setlength{\tabcolsep}{4pt}`。以 `\` 开头视为完整命令原样输出 |
| `arraystretch` | `str \| None` | `"1.1"` 生成 `\renewcommand{\arraystretch}{1.1}`。同上 |
| `notes` | `str \| Sequence[str] \| None` | 表注。字符串为一段，序列为多段，空串自动过滤 |
| `notes_style` | `"plain"` \| `"threeparttable"` | `plain` 用 `\par\vspace` + `{\footnotesize ...}`。`threeparttable` 用 `tablenotes` 环境（每项一行 `\item`），需要 LaTeX 端加载 `threeparttable` |
| `notes_prefix` | `"注："` | 第一段注释前缀，空串取消 |
| `strict` | `bool = True` | 已知列数时行单元格数必须凑满列数。`False` 时不足自动补空格子 |

> [!Important]
> `top_rule` / `bottom_rule` 在**渲染时**才追加，不是 `add_row` 时写入。因此
> 表对象随时可以继续 `add_row()`，新行会出现在 `\bottomrule` 之前。若手动
> `add_rule("bottomrule")`，不要再设置 `bottom_rule="bottomrule"`，否则重复。

### 行操作（均返回自身，可链式调用）

| 方法 | 签名 | 行为 |
| --- | --- | --- |
| `add_row` | `(*cells, bold=False, escape=False, addlinespace=False)` | 追加一行。单元格可为 `str`（默认原始 LaTeX）、`Cell`、`None`（空格子），也可整行作为单一序列传入：`add_row(("a","b","c"))`。`bold` 整行加粗，`escape` 转义普通字符串（`Cell` 内容不受影响），`addlinespace` 在行后追加 `\addlinespace`。列数超限或不足（strict）抛 `LatexTableError` |
| `add_header` | `(*cells, bold=False, rule="midrule")` | 追加表头行，默认其后加 `\midrule`。`rule=None` 不加 |
| `add_group_header` | `(title, start, end, *, cmidrule=True, trim="lr", bold=False)` | 跨列分组表头：两侧自动补空、标题居中 `\multicolumn`，可选追加 `\cmidrule{start-end}`。列号从 1 开始（含两端），需要已知列数 |
| `add_rule` | `(kind="midrule", *, start=None, end=None, trim="lr", width=None)` | 追加规则。`kind` 为 `toprule`/`midrule`/`bottomrule`/`hline`/`cmidrule`/`addlinespace`。`cmidrule` 必须给 `start`、`end`，`trim="lr"` 左右缩进（空串取消），`addlinespace` 可用 `width="0.5em"` |
| `add_raw` | `(line)` | 插入任意原始 LaTeX（多行按行拆开），绕过列数校验 |
| `blank_row` | `()` | 追加一行全空格子（需要已知列数） |

### 输出

| 方法 | 说明 |
| --- | --- |
| `to_latex() -> str` | 完整浮动体源码：`\begin{table}[...]`…`\end{table}`，含 caption/label/字号/表注 |
| `to_tabular() -> str` | 仅 `\begin{tabular}{...}`…`\end{tabular}`，不含 caption、浮动体、字号与表注，便于嵌入自定义浮动体 |
| `write(path, *, mode="w", encoding="utf-8") -> Path` | 写 `.tex` 文件，自动创建父目录，固定 `\n` 换行 |
| `str(table)` | 等价于 `to_latex()` |
| `table.ncols` | 已知列数。字符串列格式且未传 `ncols` 时为 `None` |

### 只要 tabular 或事后加行

```python
table = regression_table(models, caption="基准回归结果", label="tab:baseline")

print(table.to_tabular())      # 只要 tabular，自己包 landscape/sidewaystable 等

# bottom_rule 渲染时才追加，新行不会掉到横线之后：
table.add_rule("midrule")
table.add_row("样本区间", "2010--2020", "2010--2020")
table.write("tables/baseline.tex")
```

## 4.5 排错

结构性错误都抛 `LatexTableError`（`ValueError` 子类），错误信息为中文并带行列定位：

| 报错示例 | 原因 | 处理 |
| --- | --- | --- |
| `第 2 行有 3 列，超过表格的 2 列` | 行单元格（按 colspan 计）多于列数 | 修正列数或减少单元格 |
| `第 2 行有 1 列，应为 3 列` | strict 模式列数不足 | 补 `None` 空格子，或 `strict=False` 自动补空 |
| `不支持的规则类型: 'hline '` | `add_rule` 类型拼写错误 | 合法值见上文行操作表 |
| `cmidrule 需要同时指定 start 和 end` | 列号缺失 | `add_rule("cmidrule", start=2, end=4)` |
| `add_group_header 需要已知列数` | 用字符串列格式建表 | 传序列 `columns` 或显式 `ncols` |
| `float_opts 的方括号不匹配` | 如 `"[htbp"` | 传 `"htbp"` 或完整 `"[htbp]"` |

`Cell.colspan` 非正整数、`var_order` 引用不存在的变量、`extra_rows` 值长度不等于
模型数等也会抛相应异常，按提示修正即可。

独立的转义/数值/星号工具函数（`escape_latex`、`format_number`、`format_stars`、
`significance_note`）的完整规则见
[工程手册](engineering-reference.en.md)。
