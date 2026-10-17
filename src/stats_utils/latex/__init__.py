"""LaTeX 制表模块的公共接口。

常用入口：

- :func:`regression_table`：从回归结果生成表格对象。
- :class:`LatexTable`：通用表格构建器。
- :func:`regtable_latex`：兼容旧版、直接写文件的回归表入口。
"""

from __future__ import annotations

from stats_utils.latex.core import (
    Cell,
    CellLike,
    LatexTable,
    LatexTableError,
    NotesStyle,
)
from stats_utils.latex.formatting import (
    LATEX_SIGNIFICANCE_STARS,
    STAR_LEVELS,
    escape_latex,
    format_number,
    format_stars,
    significance_note,
)
from stats_utils.latex.regression import (
    LATEX_STAT_LABELS,
    STAT_LABELS,
    ModelSpec,
    StatSpec,
    regout_latex,
    regression_table,
    regtable_latex,
)

__all__ = [
    "LATEX_SIGNIFICANCE_STARS",
    "LATEX_STAT_LABELS",
    "STAR_LEVELS",
    "STAT_LABELS",
    "Cell",
    "CellLike",
    "LatexTable",
    "LatexTableError",
    "ModelSpec",
    "NotesStyle",
    "StatSpec",
    "escape_latex",
    "format_number",
    "format_stars",
    "regout_latex",
    "regression_table",
    "regtable_latex",
    "significance_note",
]
