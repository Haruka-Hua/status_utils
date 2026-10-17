"""制表工作簿的中间模型。

``TableDocument`` 把“用户表格结构”和 LaTeX 渲染解耦：
xlsx 解析器、未来的网页编辑器都可以先生成这个对象，再交给现有
:class:`stats_utils.latex.LatexTable` 渲染。
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from stats_utils.latex.core import Cell, LatexTable, NotesStyle
from stats_utils.latex.formatting import escape_latex

__all__ = [
    "AuthoringError",
    "TableDocument",
    "escape_authoring_text",
]


class AuthoringError(ValueError):
    """工作簿结构或制表元数据不合法时抛出的异常。"""


def escape_authoring_text(text: str) -> str:
    """按普通文本转义，但保留 ``$...$`` 数学片段。

    参数
    ----
    text : str
        用户输入的文本。

    返回
    ----
    str
        可放入 LaTeX 文本模式的字符串；数学片段原样保留。
        ``$`` 数量不配对时，整个字符串按普通文本转义。

    副作用
    ----
    无。
    """
    if not isinstance(text, str):
        raise TypeError("text 必须是 str")
    if text.count("$") % 2:
        return escape_latex(text)

    parts = text.split("$")
    rendered: list[str] = []
    for index, part in enumerate(parts):
        if index % 2:
            rendered.append(f"${part}$")
        else:
            rendered.append(escape_latex(part))
    return "".join(rendered)


@dataclass(frozen=True, slots=True)
class TableDocument:
    """一张待渲染表格的完整描述。

    参数
    ----
    columns : str
        列格式，仅支持 ``l`` / ``c`` / ``r``，长度即列数。
    header_rows : int
        表头行数，0 表示无表头。
    rows : Sequence[Sequence[Cell]]
        按顺序排列的表头与表体行。完全空的表体行用空元组表示，
        渲染为 ``\\addlinespace``。
    caption : str | None, default None
        已按转义模式处理过的表题。
    label : str | None, default None
        表标签，按 LaTeX 标识符处理，不转义。
    notes : Sequence[str], default ()
        已处理过的表注。
    notes_style : {"plain", "threeparttable"}, default "plain"
        表注版式。
    notes_prefix : str, default "注："
        第一段表注前缀。
    top_rule : str | None, default "toprule"
        表格顶部规则。
    bottom_rule : str | None, default "bottomrule"
        表格底部规则。
    auto_cmidrule : bool, default True
        是否为跨列表头自动生成 cmidrule。
    font : str | None, default None
        字号命令。
    float_opts : str, default "htbp"
        浮动体位置。
    tabcolsep : str | None, default None
        列间距值或完整命令。
    arraystretch : str | None, default None
        行高值或完整命令。

    副作用
    ----
    构造时校验行结构；非法时抛 :class:`AuthoringError`。
    """

    columns: str
    header_rows: int
    rows: tuple[tuple[Cell, ...], ...]
    caption: str | None = None
    label: str | None = None
    notes: tuple[str, ...] = ()
    notes_style: NotesStyle = "plain"
    notes_prefix: str = "注："
    top_rule: str | None = "toprule"
    bottom_rule: str | None = "bottomrule"
    auto_cmidrule: bool = True
    font: str | None = None
    float_opts: str = "htbp"
    tabcolsep: str | None = None
    arraystretch: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.columns, str) or not self.columns:
            raise AuthoringError("columns 不能为空")
        if any(char not in "lcr" for char in self.columns):
            raise AuthoringError("columns 仅支持 l、c、r 三种列格式")
        if (
            not isinstance(self.header_rows, int)
            or isinstance(self.header_rows, bool)
            or self.header_rows < 0
        ):
            raise AuthoringError("header_rows 必须是非负整数")

        normalized_rows: list[tuple[Cell, ...]] = []
        for row in self.rows:
            if not isinstance(row, Sequence) or isinstance(row, (str, bytes)):
                raise AuthoringError("rows 的每一项必须是 Cell 序列")
            normalized_row = tuple(row)
            if not all(isinstance(cell, Cell) for cell in normalized_row):
                raise AuthoringError("rows 中只能包含 Cell")
            normalized_rows.append(normalized_row)
        object.__setattr__(self, "rows", tuple(normalized_rows))

        if not self.rows:
            raise AuthoringError("表格不能为空")
        if self.header_rows > len(self.rows):
            raise AuthoringError(
                f"header_rows={self.header_rows} 超过表格行数 {len(self.rows)}"
            )

        ncols = len(self.columns)
        for row_index, row in enumerate(self.rows):
            is_header = row_index < self.header_rows
            if not row:
                if is_header:
                    raise AuthoringError(f"第 {row_index + 1} 行是空白表头")
                continue
            span = sum(cell.colspan for cell in row)
            if span != ncols:
                raise AuthoringError(
                    f"第 {row_index + 1} 行跨度为 {span}，应为 {ncols}"
                )

        if not isinstance(self.notes, Sequence) or isinstance(
            self.notes, (str, bytes)
        ):
            raise AuthoringError("notes 必须是字符串序列")
        if not all(isinstance(note, str) for note in self.notes):
            raise AuthoringError("notes 中的每一项都必须是 str")
        object.__setattr__(self, "notes", tuple(self.notes))

        if not isinstance(self.auto_cmidrule, bool):
            raise AuthoringError("auto_cmidrule 必须是 bool")
        if not isinstance(self.notes_prefix, str):
            raise AuthoringError("notes_prefix 必须是 str")
        if self.notes_style not in {"plain", "threeparttable"}:
            raise AuthoringError(f"不支持的 notes_style: {self.notes_style!r}")

    @property
    def ncols(self) -> int:
        """返回列数。"""
        return len(self.columns)

    @property
    def body_rows(self) -> int:
        """返回表体行数（包含用于间距的空行）。"""
        return len(self.rows) - self.header_rows

    def to_latex_table(self) -> LatexTable:
        """渲染为现有 :class:`~stats_utils.latex.LatexTable`。

        返回
        ----
        LatexTable
            已添加表头、表体、cmidrule 与表注的表格对象；尚未写文件。

        副作用
        ----
        无文件写入。后续可调用 ``.write()`` 或 ``.to_latex()``。
        """
        table = LatexTable(
            list(self.columns),
            top_rule=self.top_rule,
            bottom_rule=self.bottom_rule,
            caption=self.caption,
            label=self.label,
            font=self.font,
            float_opts=self.float_opts,
            tabcolsep=self.tabcolsep,
            arraystretch=self.arraystretch,
            notes=self.notes or None,
            notes_style=self.notes_style,
            notes_prefix=self.notes_prefix,
        )

        for row in self.rows[: self.header_rows]:
            table.add_row(*row)
            if not self.auto_cmidrule:
                continue
            start = 1
            for cell in row:
                if 1 < cell.colspan < self.ncols:
                    table.add_rule(
                        "cmidrule",
                        start=start,
                        end=start + cell.colspan - 1,
                    )
                start += cell.colspan

        if self.header_rows:
            table.add_rule("midrule")

        for row in self.rows[self.header_rows :]:
            if not row:
                table.add_rule("addlinespace")
            else:
                table.add_row(*row)

        return table

    def __str__(self) -> str:
        return self.to_latex_table().to_latex()
