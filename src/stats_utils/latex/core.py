"""通用 LaTeX 表格构建器。

``LatexTable`` 负责把逐行构造的表格渲染成 booktabs 风格的 LaTeX 源码。
本模块不依赖 pandas / statsmodels，也不假设表格一定用于回归结果，
因此既可以构造描述统计表、面板表，也可以作为回归表适配器的底层实现。

字符串单元格默认按原始 LaTeX 处理；若内容是普通文本（可能含 ``_``、``%``
等字符），请使用 :func:`escape_latex` 或 :meth:`Cell.plain`。
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Self

from stats_utils.latex.formatting import escape_latex

__all__ = [
    "Cell",
    "CellLike",
    "LatexTable",
    "LatexTableError",
    "NotesStyle",
]

NotesStyle = Literal["plain", "threeparttable"]

_SIMPLE_RULES: frozenset[str] = frozenset(
    {"toprule", "midrule", "bottomrule", "hline"}
)
_TOP_RULES: frozenset[str] = frozenset({"toprule", "hline"})
_BOTTOM_RULES: frozenset[str] = frozenset(
    {"toprule", "midrule", "bottomrule", "hline"}
)
_RULE_KINDS: frozenset[str] = _SIMPLE_RULES | {"cmidrule", "addlinespace"}


class LatexTableError(ValueError):
    """表格结构、列数或规则参数不合法时抛出的异常。"""


@dataclass(frozen=True, slots=True)
class Cell:
    r"""一个表格单元格。

    参数
    ----
    text : str, default ""
        单元格内容，按原始 LaTeX 处理。
    colspan : int, default 1
        跨列数，必须为正整数；大于 1 时自动生成 ``\multicolumn``。
    align : str | None, default None
        跨列对齐方式，例如 ``"c"``、``"l"`` 或 ``"p{3cm}"``。
        None 时跨列单元格默认居中。
    bold : bool, default False
        是否用 ``\textbf{}`` 包裹内容。

    副作用
    ----
    构造时会校验 ``colspan`` 与 ``align``；非法值抛 :class:`LatexTableError`。
    """

    text: str = ""
    colspan: int = 1
    align: str | None = None
    bold: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.text, str):
            raise TypeError("Cell.text 必须是 str")
        if (
            not isinstance(self.colspan, int)
            or isinstance(self.colspan, bool)
            or self.colspan < 1
        ):
            raise LatexTableError("Cell.colspan 必须是正整数")
        if self.align is not None and (
            not isinstance(self.align, str) or not self.align.strip()
        ):
            raise LatexTableError("Cell.align 必须是非空字符串或 None")

    @classmethod
    def plain(
        cls,
        text: str,
        *,
        colspan: int = 1,
        align: str | None = None,
        bold: bool = False,
    ) -> Self:
        r"""用转义后的普通文本创建单元格。

        参数
        ----
        text : str
            普通文本；特殊字符会被 :func:`escape_latex` 转义。
        colspan : int, default 1
            跨列数。
        align : str | None, default None
            跨列对齐方式。
        bold : bool, default False
            是否加粗。

        返回
        ----
        Cell
            内容已转义的单元格。

        副作用
        ----
        无。
        """
        return cls(
            escape_latex(text),
            colspan=colspan,
            align=align,
            bold=bold,
        )

    def render(self) -> str:
        r"""渲染为单个 LaTeX 单元格片段。

        返回
        ----
        str
            可能包含 ``\multicolumn`` 与 ``\textbf`` 的片段。

        副作用
        ----
        无。
        """
        content = self.text
        if self.bold and content:
            content = rf"\textbf{{{content}}}"
        if self.colspan > 1 or self.align is not None:
            align = self.align if self.align is not None else "c"
            return rf"\multicolumn{{{self.colspan}}}{{{align}}}{{{content}}}"
        return content


CellLike = str | Cell | None


def _normalize_float_opts(value: str) -> str:
    """把浮动体位置参数统一成 ``[htbp]`` 形式。"""
    if not isinstance(value, str):
        raise TypeError("float_opts 必须是 str")
    value = value.strip()
    if not value:
        return ""
    if value.startswith("[") and value.endswith("]"):
        return value
    if value.startswith("[") or value.endswith("]"):
        raise LatexTableError(f"float_opts 的方括号不匹配: {value!r}")
    return f"[{value}]"


def _normalize_prelude(
    value: str | None,
    wrapper: Callable[[str], str],
    name: str,
) -> str | None:
    """把值或完整命令统一成一行可输出的 LaTeX 命令。"""
    if value is None:
        return None
    if not isinstance(value, str):
        raise TypeError(f"{name} 必须是 str 或 None")
    value = value.strip()
    if not value:
        return None
    if value.startswith("\\"):
        return value
    return wrapper(value)


def _normalize_notes(notes: str | Sequence[str] | None) -> tuple[str, ...]:
    """把注释参数整理为非空字符串元组。"""
    if notes is None:
        return ()
    if isinstance(notes, str):
        items: tuple[object, ...] = (notes,)
    elif isinstance(notes, Sequence) and not isinstance(notes, (bytes, bytearray)):
        items = tuple(notes)
    else:
        raise TypeError("notes 必须是 str、字符串序列或 None")
    if not all(isinstance(item, str) for item in items):
        raise TypeError("notes 中的每一项都必须是 str")
    return tuple(item for item in items if isinstance(item, str) and item)


def _render_rule(
    kind: str,
    *,
    start: int | None = None,
    end: int | None = None,
    trim: str = "lr",
    width: str | None = None,
) -> str:
    """校验并渲染一条横线/间距命令。"""
    if not isinstance(kind, str) or kind not in _RULE_KINDS:
        raise LatexTableError(f"不支持的规则类型: {kind!r}")

    if kind in _SIMPLE_RULES:
        if start is not None or end is not None or width is not None:
            raise LatexTableError(f"{kind} 不接受 start/end/width 参数")
        return rf"\{kind}"

    if kind == "cmidrule":
        if start is None or end is None:
            raise LatexTableError("cmidrule 需要同时指定 start 和 end")
        if width is not None:
            raise LatexTableError("cmidrule 不接受 width 参数")
        if (
            not isinstance(start, int)
            or isinstance(start, bool)
            or not isinstance(end, int)
            or isinstance(end, bool)
            or start < 1
            or end < start
        ):
            raise LatexTableError("cmidrule 的 start/end 必须是合法列号")
        trim_part = f"({trim})" if trim else ""
        return rf"\cmidrule{trim_part}{{{start}-{end}}}"

    # addlinespace
    if start is not None or end is not None:
        raise LatexTableError("addlinespace 不接受 start/end 参数")
    if width:
        return rf"\addlinespace[{width}]"
    return r"\addlinespace"


class LatexTable:
    r"""按行构建 LaTeX 表格。

    参数
    ----
    columns : str | Sequence[str]
        列格式。字符串如 ``"lccc"``；序列如 ``["l", "c", "c"]``，
        使用序列时可以自动推断列数并校验每一行。
    ncols : int | None, default None
        显式列数，主要用于字符串列格式需要校验的场景。
    top_rule : str | None, default None
        渲染时自动放在表体前的规则，可选 ``"toprule"``、``"hline"``。
    bottom_rule : str | None, default None
        渲染时自动放在表体后的规则，可选 ``"toprule"``、``"midrule"``、
        ``"bottomrule"``、``"hline"``。自动尾规则使返回的表格对象在
        渲染前仍可继续 ``add_row``，新增行不会落到尾规则之后。
    caption : str | None, default None
        表题，原始 LaTeX。
    label : str | None, default None
        表标签，原始 LaTeX。
    float_opts : str, default "htbp"
        浮动体位置参数；``"htbp"``、``"[htbp]"`` 与 ``""`` 均可。
    environment : {"table", "table*"}, default "table"
        浮动体环境；双栏文档可用 ``"table*"``。
    centering : bool, default True
        是否输出 ``\centering``。
    font : str | None, default None
        表格字号命令，如 ``r"\small"``；None 或空字符串表示不输出。
    tabcolsep : str | None, default None
        列间距。``"4pt"`` 会生成 ``\setlength{\tabcolsep}{4pt}``；
        以反斜杠开头的字符串按完整命令原样输出。
    arraystretch : str | None, default None
        行高倍数。``"1.1"`` 会生成 ``\renewcommand{\arraystretch}{1.1}``；
        以反斜杠开头的字符串按完整命令原样输出。
    notes : str | Sequence[str] | None, default None
        表注。字符串视为一段，序列视为多段；自动过滤空字符串。
    notes_style : {"plain", "threeparttable"}, default "plain"
        表注版式。``"threeparttable"`` 会使用 tablenotes 环境，适合长注释。
    notes_prefix : str, default "注："
        第一段注释的前缀；设为空字符串可取消。
    strict : bool, default True
        已知列数时是否严格要求每行列数一致。False 时不足列自动补空。

    副作用
    ----
    构造时只校验参数，不写文件。渲染与写文件的副作用分别见
    :meth:`to_latex` 与 :meth:`write`。
    """

    def __init__(
        self,
        columns: str | Sequence[str],
        *,
        ncols: int | None = None,
        top_rule: str | None = None,
        bottom_rule: str | None = None,
        caption: str | None = None,
        label: str | None = None,
        float_opts: str = "htbp",
        environment: Literal["table", "table*"] = "table",
        centering: bool = True,
        font: str | None = None,
        tabcolsep: str | None = None,
        arraystretch: str | None = None,
        notes: str | Sequence[str] | None = None,
        notes_style: NotesStyle = "plain",
        notes_prefix: str = "注：",
        strict: bool = True,
    ) -> None:
        if isinstance(columns, str):
            colspec = columns.strip()
            if not colspec:
                raise LatexTableError("columns 不能为空")
            inferred_ncols: int | None = None
        elif isinstance(columns, Sequence):
            parts = list(columns)
            if not parts:
                raise LatexTableError("columns 不能为空")
            if not all(isinstance(part, str) and part.strip() for part in parts):
                raise LatexTableError("columns 中的每一项都必须是非空字符串")
            colspec = "".join(parts)
            inferred_ncols = len(parts)
        else:
            raise TypeError("columns 必须是 str 或字符串序列")

        if ncols is not None:
            if (
                not isinstance(ncols, int)
                or isinstance(ncols, bool)
                or ncols < 1
            ):
                raise LatexTableError("ncols 必须是正整数")
            if inferred_ncols is not None and ncols != inferred_ncols:
                raise LatexTableError(
                    f"ncols={ncols} 与 columns 的列数 {inferred_ncols} 不一致"
                )
        self._ncols = inferred_ncols if ncols is None else ncols

        if top_rule is not None and (
            not isinstance(top_rule, str) or top_rule not in _TOP_RULES
        ):
            raise LatexTableError(f"不支持的 top_rule: {top_rule!r}")
        if bottom_rule is not None and (
            not isinstance(bottom_rule, str) or bottom_rule not in _BOTTOM_RULES
        ):
            raise LatexTableError(f"不支持的 bottom_rule: {bottom_rule!r}")

        if caption is not None and not isinstance(caption, str):
            raise TypeError("caption 必须是 str 或 None")
        if label is not None and not isinstance(label, str):
            raise TypeError("label 必须是 str 或 None")
        if not isinstance(environment, str) or environment not in {"table", "table*"}:
            raise LatexTableError(f"不支持的 environment: {environment!r}")
        if not isinstance(notes_prefix, str):
            raise TypeError("notes_prefix 必须是 str")
        if not isinstance(notes_style, str) or notes_style not in {
            "plain",
            "threeparttable",
        }:
            raise LatexTableError(f"不支持的 notes_style: {notes_style!r}")

        if font is not None:
            if not isinstance(font, str):
                raise TypeError("font 必须是 str 或 None")
            font = font.strip() or None

        self._columns = colspec
        self._caption = caption
        self._label = label
        self._float_opts = _normalize_float_opts(float_opts)
        self._environment = environment
        self._centering = bool(centering)
        self._font = font
        self._tabcolsep = _normalize_prelude(
            tabcolsep,
            lambda value: rf"\setlength{{\tabcolsep}}{{{value}}}",
            "tabcolsep",
        )
        self._arraystretch = _normalize_prelude(
            arraystretch,
            lambda value: rf"\renewcommand{{\arraystretch}}{{{value}}}",
            "arraystretch",
        )

        self._notes = _normalize_notes(notes)
        self._notes_style = notes_style
        self._notes_prefix = notes_prefix
        self._strict = bool(strict)
        self._top_rule = top_rule
        self._bottom_rule = bottom_rule
        self._body: list[str] = []
        self._rows_added = 0

    @property
    def ncols(self) -> int | None:
        """返回已知列数；列格式为字符串且未显式指定 ncols 时返回 None。"""
        return self._ncols

    def _coerce_cell(self, value: CellLike, *, escape: bool) -> Cell:
        """把单元格输入转换为 Cell。"""
        if isinstance(value, Cell):
            return value
        if value is None:
            return Cell()
        if isinstance(value, str):
            return Cell(escape_latex(value) if escape else value)
        raise TypeError(
            f"单元格必须是 str、Cell 或 None，收到 {type(value).__name__}"
        )

    @staticmethod
    def _flatten_cells(cells: tuple[CellLike, ...]) -> tuple[CellLike, ...]:
        """支持 ``add_row(("a", "b"))`` 这种单序列写法。"""
        if (
            len(cells) == 1
            and isinstance(cells[0], Sequence)
            and not isinstance(cells[0], (str, bytes, bytearray, Cell))
        ):
            return tuple(cells[0])
        return cells

    def add_row(
        self,
        *cells: CellLike,
        bold: bool = False,
        escape: bool = False,
        addlinespace: bool = False,
    ) -> Self:
        """追加一行。

        参数
        ----
        *cells : CellLike
            单元格内容。字符串默认作为原始 LaTeX；``None`` 表示空格子。
        bold : bool, default False
            是否把该行所有单元格内容加粗。
        escape : bool, default False
            是否对普通字符串单元格做 LaTeX 转义；Cell 内容保持原样。
        addlinespace : bool, default False
            行后是否追加 ``\addlinespace``。

        返回
        ----
        LatexTable
            当前对象，便于链式调用。

        副作用
        ----
        修改内部行缓冲区；若列数不符合预期会抛 :class:`LatexTableError`。
        """
        raw_cells = self._flatten_cells(cells)
        normalized: list[Cell] = []
        for value in raw_cells:
            cell = self._coerce_cell(value, escape=escape)
            if bold and not cell.bold:
                cell = Cell(
                    cell.text,
                    colspan=cell.colspan,
                    align=cell.align,
                    bold=True,
                )
            normalized.append(cell)

        actual = sum(cell.colspan for cell in normalized)
        if self._ncols is not None:
            if actual > self._ncols:
                raise LatexTableError(
                    f"第 {self._rows_added + 1} 行有 {actual} 列，"
                    f"超过表格的 {self._ncols} 列"
                )
            if actual < self._ncols:
                if self._strict:
                    raise LatexTableError(
                        f"第 {self._rows_added + 1} 行有 {actual} 列，"
                        f"应为 {self._ncols} 列"
                    )
                normalized.append(Cell("", colspan=self._ncols - actual))

        self._body.append(" & ".join(cell.render() for cell in normalized) + r"\\")
        self._rows_added += 1
        if addlinespace:
            self._body.append(r"\addlinespace")
        return self

    def add_header(
        self,
        *cells: CellLike,
        bold: bool = False,
        rule: str | None = "midrule",
    ) -> Self:
        """追加表头行，并可在其后自动追加一条规则。

        参数
        ----
        *cells : CellLike
            表头单元格。
        bold : bool, default False
            是否加粗表头。
        rule : str | None, default "midrule"
            表头后的规则；None 表示不加。

        返回
        ----
        LatexTable
            当前对象。

        副作用
        ----
        修改内部行缓冲区。
        """
        if rule is not None:
            _render_rule(rule)
        self.add_row(*cells, bold=bold)
        if rule is not None:
            self.add_rule(rule)
        return self

    def add_group_header(
        self,
        title: str,
        start: int,
        end: int,
        *,
        cmidrule: bool = True,
        trim: str = "lr",
        bold: bool = False,
    ) -> Self:
        r"""追加跨列分组表头，并可选追加 ``\cmidrule``。

        参数
        ----
        title : str
            分组标题，原始 LaTeX。
        start : int
            分组起始列号（从 1 开始，含）。
        end : int
            分组结束列号（含）。
        cmidrule : bool, default True
            是否在分组标题下追加 ``\cmidrule``。
        trim : str, default "lr"
            cmidrule 的左右缩进参数；空字符串表示不缩进。
        bold : bool, default False
            是否加粗标题。

        返回
        ----
        LatexTable
            当前对象。

        副作用
        ----
        修改内部行缓冲区；未知列数或列号越界时抛 :class:`LatexTableError`。
        """
        if self._ncols is None:
            raise LatexTableError("add_group_header 需要已知列数，请传入 ncols")
        if not isinstance(title, str):
            raise TypeError("title 必须是 str")
        if (
            not isinstance(start, int)
            or isinstance(start, bool)
            or not isinstance(end, int)
            or isinstance(end, bool)
            or start < 1
            or end < start
            or end > self._ncols
        ):
            raise LatexTableError(
                f"分组列号必须在 1..{self._ncols} 之间，且 start <= end"
            )

        cells: list[Cell] = []
        if start > 1:
            cells.append(Cell("", colspan=start - 1))
        cells.append(
            Cell(
                title,
                colspan=end - start + 1,
                align="c",
                bold=bold,
            )
        )
        if end < self._ncols:
            cells.append(Cell("", colspan=self._ncols - end))

        self.add_row(*cells)
        if cmidrule:
            self.add_rule("cmidrule", start=start, end=end, trim=trim)
        return self

    def add_rule(
        self,
        kind: str = "midrule",
        *,
        start: int | None = None,
        end: int | None = None,
        trim: str = "lr",
        width: str | None = None,
    ) -> Self:
        """追加一条横线、cmidrule 或行间距命令。

        参数
        ----
        kind : str, default "midrule"
            ``toprule``、``midrule``、``bottomrule``、``hline``、
            ``cmidrule`` 或 ``addlinespace``。
        start : int | None, default None
            cmidrule 的起始列号（从 1 开始）。
        end : int | None, default None
            cmidrule 的结束列号。
        trim : str, default "lr"
            cmidrule 的缩进参数，例如 ``"lr"``、``"r"``；空字符串取消。
        width : str | None, default None
            addlinespace 的可选间距，例如 ``"0.5em"``。

        返回
        ----
        LatexTable
            当前对象。

        副作用
        ----
        修改内部行缓冲区；参数不合法时抛 :class:`LatexTableError`。
        """
        line = _render_rule(
            kind,
            start=start,
            end=end,
            trim=trim,
            width=width,
        )
        if kind == "cmidrule" and self._ncols is not None:
            assert start is not None and end is not None
            if end > self._ncols:
                raise LatexTableError(
                    f"cmidrule 结束列 {end} 超过表格的 {self._ncols} 列"
                )
        self._body.append(line)
        return self

    def add_raw(self, line: str) -> Self:
        """追加任意原始 LaTeX 行，绕过列数校验。

        参数
        ----
        line : str
            一行或多行原始 LaTeX。

        返回
        ----
        LatexTable
            当前对象。

        副作用
        ----
        修改内部行缓冲区；调用者需自行保证 LaTeX 合法性。
        """
        if not isinstance(line, str):
            raise TypeError("line 必须是 str")
        lines = line.splitlines()
        self._body.extend(lines if lines else [""])
        return self

    def blank_row(self) -> Self:
        """追加一行全空单元格。

        返回
        ----
        LatexTable
            当前对象。

        副作用
        ----
        修改内部行缓冲区；未知列数时抛 :class:`LatexTableError`。
        """
        if self._ncols is None:
            raise LatexTableError("blank_row 需要已知列数，请传入 ncols")
        return self.add_row(*([""] * self._ncols))

    def _render_notes(self) -> list[str]:
        """渲染表注行。"""
        if not self._notes:
            return []
        first = f"{self._notes_prefix}{self._notes[0]}"
        rest = self._notes[1:]
        if self._notes_style == "threeparttable":
            lines = [
                r"\begin{tablenotes}[flushleft]",
                r"\footnotesize",
                rf"\item {first}",
            ]
            lines.extend(rf"\item {note}" for note in rest)
            lines.append(r"\end{tablenotes}")
            return lines

        content = first
        for note in rest:
            content += r"\par " + note
        return [r"\par\vspace{3pt}", rf"{{\footnotesize {content}}}"]

    def to_tabular(self) -> str:
        r"""渲染 tabular 环境源码。

        返回
        ----
        str
            仅包含 ``\begin{tabular}...\end{tabular}`` 的源码，末尾带换行；
            不含 caption、浮动体、字号和表注。

        副作用
        ----
        无；不会修改表格状态。
        """
        lines = [rf"\begin{{tabular}}{{{self._columns}}}"]
        if self._top_rule is not None:
            lines.append(rf"\{self._top_rule}")
        lines.extend(self._body)
        if self._bottom_rule is not None:
            lines.append(rf"\{self._bottom_rule}")
        lines.append(r"\end{tabular}")
        return "\n".join(lines) + "\n"

    def to_latex(self) -> str:
        r"""渲染完整 table 浮动体源码。

        返回
        ----
        str
            可直接写入 .tex 文件的源码，末尾带换行。

        副作用
        ----
        无；不会修改表格状态。
        """
        lines = [rf"\begin{{{self._environment}}}{self._float_opts}"]
        if self._centering:
            lines.append(r"\centering")

        use_threeparttable = (
            self._notes_style == "threeparttable" and bool(self._notes)
        )
        if use_threeparttable:
            lines.append(r"\begin{threeparttable}")
        if self._caption is not None:
            lines.append(rf"\caption{{{self._caption}}}")
        if self._label is not None:
            lines.append(rf"\label{{{self._label}}}")
        if self._font is not None:
            lines.append(self._font)
        if self._tabcolsep is not None:
            lines.append(self._tabcolsep)
        if self._arraystretch is not None:
            lines.append(self._arraystretch)

        lines.extend(self.to_tabular().rstrip("\n").splitlines())
        lines.extend(self._render_notes())
        if use_threeparttable:
            lines.append(r"\end{threeparttable}")
        lines.append(rf"\end{{{self._environment}}}")
        return "\n".join(lines) + "\n"

    def write(
        self,
        path: str | Path,
        *,
        mode: str = "w",
        encoding: str = "utf-8",
    ) -> Path:
        """把完整 LaTeX 源码写入文件。

        参数
        ----
        path : str | Path
            目标 .tex 文件路径。
        mode : str, default "w"
            传给 ``open()`` 的模式；旧兼容入口可能传 ``"w+"``。
        encoding : str, default "utf-8"
            文件编码。

        返回
        ----
        Path
            实际写入的路径对象。

        副作用
        ----
        自动创建父目录，并写文件系统。
        """
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open(mode, encoding=encoding, newline="\n") as fp:
            fp.write(self.to_latex())
        return target

    def __str__(self) -> str:
        return self.to_latex()

    def __repr__(self) -> str:
        return (
            f"LatexTable(ncols={self._ncols!r}, "
            f"rows={self._rows_added}, caption={self._caption!r})"
        )
