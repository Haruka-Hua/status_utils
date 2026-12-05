# Engineering reference

This file collects the implementation details of `stats-utils` v0.1.0: package layout,
import behavior, the LaTeX table internals, and the Excel workbook pipeline. For
day-to-day use, read the Chinese manual first. Each chapter there ends with a link to
the matching section here.

The user-facing chapters are:

- [README](README.md): task routing and a 60-second example.
- [Chapter 2](02-installation.md): install and import.
- [Chapter 3](03-regression-plots.md): quick OLS and plots.
- [Chapter 4](04-latex-tables.md): regression tables and hand-built tables.
- [Chapter 5](05-excel-tables.md): the Excel workbook workflow.
- [Chapter 6](06-legacy-api.md): legacy entry points.

## Package layout and import behavior

The repository uses a `src/` layout. Package code lives in `src/stats_utils/`, and
project metadata lives in `pyproject.toml` (project name `stats-utils`, build backend
`uv_build`). The consequence: importing `stats_utils` from the repository root fails.
Install the package, or point `PYTHONPATH` at `src/`:

```bash
export PYTHONPATH=/path/to/stats_utils/src
python -c "from stats_utils.latex import LatexTable; print(LatexTable)"
```

The PYTHONPATH route skips installation only. The runtime dependencies (pandas,
statsmodels, matplotlib, numpy, plus openpyxl when you touch xlsx files) must still be
installed in the environment.

Module map:

```text
stats_utils/
├── utils.py            # quick regression / plotting / text output; legacy re-exports
├── cli.py              # stats-utils CLI entry point
├── __main__.py         # enables python -m stats_utils
├── latex/              # LaTeX typesetting (core, stdlib only)
│   ├── core.py         #   LatexTable / Cell builders
│   ├── formatting.py   #   escaping, number formatting, significance stars
│   └── regression.py   #   regression_table and stat specs
└── authoring/          # optional: xlsx workbook tables (needs openpyxl)
    ├── model.py        #   TableDocument intermediate model
    ├── xlsx.py         #   workbook parsing and template generation
    ├── numbers.py      #   Excel number formats to LaTeX text
    ├── commands.py     #   CLI subcommand implementations
    └── preview.py      #   XeLaTeX preview compilation
```

Import costs per module:

- `stats_utils.utils` loads `matplotlib.pyplot`, `pandas`, and `statsmodels` at import
  time. Import it only when you need estimation or plots.
- `stats_utils.latex` depends on the standard library alone.
- `import stats_utils.authoring` works without `openpyxl`. Only calls that trigger
  `stats_utils.authoring.xlsx` (`read_xlsx`, `render_xlsx`, `write_template`) load it.
  When it is missing, the raised `ModuleNotFoundError` carries the install command.
  `TableDocument`, `escape_authoring_text`, and `AuthoringError` are pure Python and
  need nothing extra.
- The top-level package `stats_utils` currently provides a single `hello()` placeholder.
  There is no reason to import it directly.

## CLI internals

The installed package provides the `stats-utils` console script (entry point
`stats_utils.cli:main`); `python -m stats_utils` goes through `__main__.py` and behaves
the same.

The CLI top level imports only the standard library. The `authoring` package loads when
you run the `table` subcommand, so users on a base install (no openpyxl) still get the
launcher. Running `table` without the extra prints
`请运行：uv sync --extra authoring` and exits with code 1, without a traceback. The
global `--debug` flag prints the Python traceback on error.

## latex internals

### formatting layer

`escape_latex(text)` escapes the ten special characters `\ & % $ # _ { } ~ ^` in a
single `str.translate` pass. It never double-escapes the backslashes it inserts.
Example: `escape_latex("GDP 100%_growth & $x$")` returns
`GDP 100\%\_growth \& \$x\$`. Because `$` is escaped, math must go through the raw
channel (see the escape table in Chapter 4 of the manual), never through
`escape_latex`.

`format_number(value, digits=4, *, na="--", trim=False, math_minus=True)` formats any
float-convertible value as table text:

| Input | Output | Rule |
| --- | --- | --- |
| `-0.0327`, `digits=4` | `$-$0.0327` | Math minus by default. `math_minus=False` gives `-0.0327`. |
| `-0.00001` | `0.0000` | Values that round to zero lose the sign. |
| `None` / NaN / inf / unconvertible | `--` | Placeholder set by `na`. |
| `0.123456`, `digits=3, trim=True` | `0.123` | `trim` strips trailing zeros (`0.100` becomes `0.1`). |

`format_stars(pvalue, levels=STAR_LEVELS, *, strict=True)` returns the star string of
the first matching level, checked from strictest to loosest: `p=0.005` gives `"***"`,
`p=0.03` gives `"**"`, `p=0.2` gives `""`. With `strict=True` the comparison is
`p < threshold` (this matches the legacy implementation); with `strict=False` it is
`p <= threshold`. `None`, NaN, and inf return an empty string. A level with a
threshold outside `[0, 1]` or an empty star raises `ValueError`.

`significance_note(levels=STAR_LEVELS)` produces the Chinese sentence used by
`add_stars_note`:

```text
***、**、* 分别表示在 1%、5%、10% 的水平上显著。
```

Constants: `STAR_LEVELS` (legacy name `LATEX_SIGNIFICANCE_STARS`) holds
`((0.10, "*"), (0.05, "**"), (0.01, "***"))`; `STAT_LABELS` (legacy name
`LATEX_STAT_LABELS`) holds the built-in statistic labels.

### core layer

`Cell(text, colspan, align, bold)` is an immutable dataclass. Construction validates
its arguments: `colspan` must be a positive integer and `align` a non-empty string when
given, otherwise the constructor raises `LatexTableError`. `Cell.plain(text)` runs
`escape_latex` over the content; `Cell(text)` keeps it raw.

`top_rule` and `bottom_rule` are appended at render time, never during `add_row`. This
is why a table returned by `regression_table()` accepts further `add_row()` calls and
the new rows land above `\bottomrule`. Two ways to get a duplicated rule exist; avoid
both: calling `add_rule("bottomrule")` while `bottom_rule="bottomrule"` is set, and the
same combination with `top_rule`.

`repr(table)` reads like `LatexTable(ncols=3, rows=2, caption='描述统计')`. The
`ncols` attribute is `None` when the table was built from a string column spec without
an explicit `ncols`.

### regression layer

Model specs are normalized before use. Three input forms are accepted: `ModelSpec`
objects (the dataclass field is named `result`), dictionaries with `res` or `result`
plus an optional `label`, and bare result objects (labels auto-number as `(1)`, `(2)`,
and so on). A `label` of `None` or `""` also falls back to `(index + 1)`.

Result objects are read by duck typing. `params` is required; `bse`, `tvalues`, and
`pvalues` are optional attributes. Anything with this shape works, which covers the
common statsmodels results (OLS, panel models). When a model lacks a variable that
appears in the table, that cell stays blank.

Table assembly rules:

- Variable rows take the union of variables across models, in model order, first model
  first. `var_order` overrides the order; naming a variable that no model contains is
  an error.
- Stars attach as a superscript, as in `0.4597$^{***}$`. Missing values (`--`) get no
  stars.
- Every variable row is followed by `\addlinespace`. A `\midrule` precedes the
  statistics block.
- Fixed structure: optional depvar row, then header plus `\midrule`, then coefficient
  rows with their second line, then `\midrule`, then statistics, then extra rows.
  `\toprule` and `\bottomrule` come from the constructor parameters at render time.
- Negative coefficients use the math minus sign, as in `$-$0.2770`.

## authoring internals

### TableDocument

`stats_utils.authoring.model.TableDocument` is a frozen dataclass describing one table:

| Field | Type / default | Notes |
| --- | --- | --- |
| `columns` | `str` | Column spec, only `l/c/r`. Its length is the column count. |
| `header_rows` | `int` | Header row count. 0 means no header. |
| `rows` | `tuple[tuple[Cell, ...], ...]` | Header plus body rows. An empty tuple renders as `\addlinespace`. |
| `caption` / `label` / `notes` | already escaped | Per the escape mode. |
| `notes_style` / `notes_prefix` | `"plain"` / `"注："` | Note layout and prefix. |
| `top_rule` / `bottom_rule` | `"toprule"` / `"bottomrule"` | First and last rules. |
| `auto_cmidrule` | `True` | Adds cmidrule under merged header cells. |
| `font` / `float_opts` / `tabcolsep` / `arraystretch` | same as LatexTable | Passed through. |

Methods: `to_latex_table()` renders to a Chapter 4 table object without writing a file;
`ncols` and `body_rows` expose the column count and the body row count (blank rows
included); `str(document)` equals `to_latex_table().to_latex()`.

Constructor validation: every row span must equal the column count (empty body rows are
exempt), no header row may be entirely blank, and `header_rows` may not exceed the total
row count. Violations raise `AuthoringError`.

### Workbook parsing

The used region is the minimal bounding rectangle over all non-empty cells and merge
ranges; blank rows and columns around it are ignored. Formula cells are read from their
cached values only (what Excel saved after its last calculation). A formula without a
cached value becomes an empty cell plus a warning; copy the cell as a value in Excel and
retry. Booleans render as `TRUE`/`FALSE`; dates and times convert to strings.

Merged header cells get a matching `\cmidrule` unless `auto_cmidrule` is false. A fully
blank body row renders as `\addlinespace`; trailing blank rows are dropped.

`write_template(path, *, force=False)` requires an `.xlsx` suffix and refuses to
overwrite an existing target unless `force=True`; both violations raise
`AuthoringError`. `read_xlsx(path)` raises `AuthoringError` with a specific message for
a missing file, a wrong suffix, or a workbook without a `Table` sheet. `render_xlsx`
combines both and errors when input and output resolve to the same path.

### Text escaping

`escape_authoring_text()` implements `escape_mode="text"`: paired `$...$` segments pass
through untouched (so `$R^2$` works), everything else goes through `escape_latex`. An
odd number of `$` characters disables the math channel for that string and escapes the
whole text. This is the main behavioral difference from the latex module, where cell
strings are raw by default: workbook users are non-programmers, so the safe direction is
the default.

### Number conversion

`stats_utils.authoring.numbers.format_excel_number(value, number_format=None)` maps an
Excel display format to LaTeX text. Complex formats (anything containing `;`, `[`, `(`,
`\`, or date tokens) fall back to General-style output: integers print as integers,
everything else keeps 12 significant digits. Decimal detection reads only consecutive
`0`/`#` after the decimal point; any other character ends the format. NaN and Inf
become `--`. The full format table is in Chapter 5 of the manual.

### Preview

`stats_utils.authoring.preview.preview_table(table_source, *, keep=False,
open_pdf=True, engine="xelatex") -> Path` accepts any table source string, with no
binding to xlsx. It writes a temporary `ctexart` document preloading `booktabs` and
`threeparttable`, calls the engine, and allows 120 seconds before timeout. On failure
the error message carries the log tail. By default the PDF is copied to the system temp
directory and the build directory is removed; `keep=True` preserves the directory with
its `.tex` and `.log` files.

### Exceptions

- `AuthoringError(ValueError)`: invalid workbook structure or metadata. The CLI catches
  it and prints the Chinese error message.
- `PreviewError(RuntimeError)`: preview compilation or PDF opening failed.

## Packaging notes

Version 0.1.0, not published to PyPI; source install is the only route. The base wheel
still ships the authoring source files without importing them. Full isolation of the
optional path would require splitting the distribution, which has not been done. The
project is AI-assisted (vibe coding) and code audit plus tests are in progress; assess
the risk yourself before production use.
