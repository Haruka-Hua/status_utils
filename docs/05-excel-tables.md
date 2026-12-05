# 第五章 · Excel 制表

这条通道给不会写代码的合作者（导师、同学）用：你在 Excel 里维护表格，命令行负责
校验和生成 LaTeX。基础回归不涉及本章内容，xlsx 功能需要先安装 extra：
`uv sync --extra authoring`。

## 5.1 完整工作流

```bash
# 1. 生成模板工作簿
uv run stats-utils table template -o mytable.xlsx

# 2. 用 Excel/WPS 打开，改数字、改表头、改表题（结构规则见 5.2）

# 3. 校验（只检查，不生成）
uv run stats-utils table check mytable.xlsx

# 4. 生成 LaTeX 源码
uv run stats-utils table render mytable.xlsx        # 默认生成 mytable.tex
uv run stats-utils table render mytable.xlsx --stdout   # 只打印源码

# 5. 看 PDF 效果（需要本机 TeX Live）
uv run stats-utils table preview mytable.xlsx
```

模板生成的表格长什么样、渲染成什么 LaTeX，见 5.3 的对照。

> [!Note]
> 当前仅支持 `.xlsx`（`.xls`、CSV 不支持），仅支持**横向**合并单元格（纵向合并
> 直接报错）。

## 5.2 工作簿结构规则

`write_template()` 生成的模板包含三个工作表：

| 工作表 | 作用 |
| --- | --- |
| `Table` | 表格主体。**横向合并**的单元格表示 LaTeX 跨列（`\multicolumn`），前 `header_rows` 行是表头 |
| `Meta` | 配置键值对（`key`/`value` 两列，见 5.4） |
| `说明` | 使用说明，不参与渲染 |

编辑 `Table` 时按这些规则：

- **使用区域**：取所有非空单元格与合并范围构成的最小矩形，四周多余的空白行列
  自动忽略。
- **表头**：前 `header_rows` 行。任何一行完全空白会报"空白表头"错误。跨列的
  表头单元格默认生成配套 `\cmidrule`（`Meta` 里 `auto_cmidrule=false` 可关闭）。
- **表体**：其余行。**完全空白的一行渲染为 `\addlinespace`**，可以用作分组间距。
  表体末尾的连续空行会被丢弃。
- **数值**：按单元格的 Excel 显示格式转换（见 5.5），如 `0.000` 固定 3 位小数、
  `#,##0` 千分位整数、`0.00%` 百分比（输出 `xx.xx\%`，避免被 LaTeX 当注释）。
- **公式**：只读取**缓存值**（Excel 上次计算保存的结果）。没有缓存值时按空值
  处理并发出警告，请在 Excel 中"复制为值"后重试。
- **布尔值**显示为 `TRUE`/`FALSE`，日期/时间转为字符串。

## 5.3 端到端示例（实测输出）

命令行之外也可以走 Python（与上面命令等价）：

```python
from stats_utils.authoring import read_xlsx, write_template

write_template("mytable.xlsx")                 # 1. 生成模板
document = read_xlsx("mytable.xlsx")           # 2. 读回并校验
table = document.to_latex_table()              # 3. 渲染为 LatexTable
print(table.to_latex())                        # 4. 预览源码
table.write("mytable.tex")                     # 5. 落盘
```

用默认模板（`Table` 中第 1 行 B1:C1 合并为"描述统计"、`header_rows=2`、数值设
`0.000`/`#,##0` 格式）实际渲染结果：

```latex
\begin{table}[htbp]
\centering
\caption{描述统计示例}
\label{tab:desc}
\small
\begin{tabular}{lccc}
\toprule
 & \multicolumn{2}{c}{描述统计} & \\
\cmidrule(lr){2-3}
变量 & 均值 & 标准差 & 样本量\\
\midrule
收益率\_1 & 0.012 & 0.034 & 1,000\\
$R^2$ & 0.123 &  & 1,000\\
\addlinespace
样本量 & 1,000 &  & \\
\bottomrule
\end{tabular}
\par\vspace{3pt}
{\footnotesize 注：括号内为标准差。\par ***、**、* 分别表示在 1\%、5\%、10\% 的水平上显著。}
\end{table}
```

对照可以看出各条规则的效果：合并单元格变成 `\multicolumn{2}{c}` 加自动
`\cmidrule`。`收益率_1` 中的下划线被自动转义，而 `$R^2` 数学片段原样保留。
`#,##0` 格式输出 `1,000`。表体第 5 行全空，渲染成 `\addlinespace`。表注中的
`%` 转成了 `\%`。

## 5.4 `Meta` 工作表键位

在 `Meta` 表里改配置。未知键会发警告并忽略，重复键报错。布尔值接受
`true/false`、`yes/no`、`1/0`。

| 键 | 默认值 | 可选值/说明 |
| --- | --- | --- |
| `caption` | 无 | 表题，按 `escape_mode` 处理 |
| `label` | 无 | 表标签，**不转义**（按 LaTeX 标识符处理） |
| `notes` | 无 | 表注。单元格内换行（Alt+Enter）拆成多段，每段按 `escape_mode` 处理 |
| `notes_prefix` | `注：` | 第一段前缀。显式留空值表示取消前缀 |
| `notes_style` | `plain` | `plain` / `threeparttable` |
| `header_rows` | `1` | 非负整数，允许 0。模板里预设为 2 |
| `align` | `l` + 其余 `c` | 仅 `l/c/r`，长度必须等于列数 |
| `top_rule` | `toprule` | `toprule` / `hline` / `none` |
| `bottom_rule` | `bottomrule` | `toprule` / `midrule` / `bottomrule` / `hline` / `none` |
| `auto_cmidrule` | `true` | 合并表头自动生成 cmidrule |
| `escape_mode` | `text` | `text`：普通文本转义但保留 `$...$` 数学。`raw`：完全不转义 |
| `font` | 无 | 原始 LaTeX 命令，如 `\small` |
| `float_opts` | `htbp` | 浮动体位置 |
| `tabcolsep` | 无 | 值（`4pt`）或完整命令 |
| `arraystretch` | 无 | 值（`1.1`）或完整命令 |

`escape_mode=text` 的具体行为：文本中成对的 `$...$` 片段原样保留（可以写
`$R^2$`），其余部分自动转义。若 `$` 个数为奇数（不配对），整个字符串按普通
文本全转义。这与第四章"单元格默认原始 LaTeX"不同，工作簿面向非程序员，默认
更安全。

## 5.5 数字格式对照

Excel 单元格格式如何变成 LaTeX 文本：

| Excel 格式 | 转换结果 |
| --- | --- |
| `General`、`@`、含 `;`/`[`/`(`/`\`/日期 token 的复杂格式 | 近似 Excel General：整数值直接输出整数，其余 12 位有效数字 |
| `0.000` / `0.##` | 固定 3 位小数 / 最多 2 位并去尾零（小数点后出现 `0` 即不裁剪，`0.00#` 仍固定 3 位） |
| `#,##0` | 千分位整数，如 `1,000` |
| `0.0%` / `0.00%` | 数值 ×100 后加 `\%`，如 `12.3\%` |
| `0.00E+00` 科学计数 | 保留位数输出科学计数法 |
| NaN / Inf | `--` |

## 5.6 命令行参考

入口三种等价写法：`uv run stats-utils`、`stats-utils`、`python -m stats_utils`
（见[第二章](02-installation.md#25-运行命令行)）。全局参数 `--debug` 在出错时
打印 traceback。所有子命令在缺少 `openpyxl` 时提示安装并返回码 1。

### `table template`：生成模板

```bash
uv run stats-utils table template -o mytable.xlsx [--force]
```

| 选项 | 默认 | 说明 |
| --- | --- | --- |
| `-o/--output` | `table.xlsx` | 输出路径 |
| `--force` | 关 | 覆盖已存在文件 |

成功后打印生成路径。

### `table check`：校验不生成

```bash
uv run stats-utils table check mytable.xlsx
```

实测输出（对模板文件）：

```text
列数：4
行数：6（表头 2 行）
caption：描述统计示例
label：tab:desc
校验通过
```

解析中的警告（未知 Meta 键、公式无缓存值）打到 stderr。

### `table render`：生成 `.tex`

```bash
uv run stats-utils table render mytable.xlsx              # 默认生成 mytable.tex
uv run stats-utils table render mytable.xlsx -o out.tex   # 指定输出
uv run stats-utils table render mytable.xlsx --stdout     # 只打印源码
```

`--stdout` 不能与 `-o` 同时使用（报错返回码 1）。

### `table preview`：编译 PDF 预览

```bash
uv run stats-utils table preview mytable.xlsx [--keep] [--no-open] [--engine xelatex]
```

- 生成临时 `ctexart` 文档（预载 `booktabs` 与 `threeparttable`）并调用引擎编译，
  成功后打印 PDF 路径并默认用系统方式打开。
- 需要本机安装 `xelatex`、`ctex` 宏包。找不到引擎时报错并提示安装 TeX Live。
- 编译超时上限 120 秒，失败时错误信息附带日志尾部便于排查。
- `--keep` 保留包含 `.tex`/`.log` 的临时构建目录（PDF 在其中）。默认关闭时
  PDF 会被复制到系统临时目录、构建目录清理掉。
- `--no-open` 只编译不打开。

## 5.7 已知限制

| 限制 | 说明 |
| --- | --- |
| 仅 `.xlsx` | `.xls`/CSV 暂不支持，报错明确 |
| 仅横向合并 | 纵向合并抛 `AuthoringError` |
| 公式无缓存值 | 按空值加警告。需先在 Excel 中"复制为值" |
| 复杂 Excel 格式 | 多段条件格式、日期格式等回退 General。日期文本按 `str()` 输出 |
| 图形界面 | 未实现，非程序员的入口就是 xlsx + 命令行 |

`TableDocument` 的字段与校验规则、`format_excel_number` 的解析规则、异常清单、
预览编译的程序化入口（`preview_table`）见[工程手册](engineering-reference.en.md)。
