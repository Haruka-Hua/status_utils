"""XLSX 工作簿解析与模板生成。

本模块是 ``stats_utils.authoring`` 中唯一直接导入 ``openpyxl`` 的模块；
基础回归用户不会导入它，因此也不会安装或加载 openpyxl。
"""

from __future__ import annotations

import warnings
from collections.abc import Mapping
from datetime import date, datetime, time
from pathlib import Path
from typing import Any
from zipfile import BadZipFile

try:
    from openpyxl import Workbook, load_workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    from openpyxl.utils.exceptions import InvalidFileException
except ModuleNotFoundError as exc:
    raise ModuleNotFoundError(
        "制表模块需要可选依赖 openpyxl。"
        "请运行 `uv sync --extra authoring`，或 "
        '`pip install "stats-utils[authoring]"`。'
    ) from exc

from stats_utils.authoring.model import (
    AuthoringError,
    TableDocument,
    escape_authoring_text,
)
from stats_utils.authoring.numbers import format_excel_number
from stats_utils.latex.core import Cell, NotesStyle

__all__ = [
    "read_xlsx",
    "render_xlsx",
    "write_template",
]

_KNOWN_META_KEYS: frozenset[str] = frozenset(
    {
        "caption",
        "label",
        "notes",
        "notes_style",
        "notes_prefix",
        "header_rows",
        "align",
        "top_rule",
        "bottom_rule",
        "auto_cmidrule",
        "escape_mode",
        "font",
        "float_opts",
        "tabcolsep",
        "arraystretch",
    }
)

_TOP_RULES: frozenset[str] = frozenset({"toprule", "hline"})
_BOTTOM_RULES: frozenset[str] = frozenset(
    {"toprule", "midrule", "bottomrule", "hline"}
)


def _find_sheet(workbook: Any, name: str) -> Any | None:
    """按名称查找工作表，允许大小写不同。"""
    if name in workbook.sheetnames:
        return workbook[name]
    matches = [sheet for sheet in workbook.sheetnames if sheet.lower() == name.lower()]
    if len(matches) == 1:
        return workbook[matches[0]]
    if len(matches) > 1:
        raise AuthoringError(f"工作簿中存在多个大小写不同的 {name!r} 工作表")
    return None


def _load_workbook(path: Path, *, data_only: bool) -> Any:
    """加载工作簿并把 openpyxl 异常转换为 AuthoringError。"""
    try:
        return load_workbook(path, data_only=data_only)
    except (InvalidFileException, BadZipFile, OSError, ValueError) as exc:
        raise AuthoringError(
            f"无法读取工作簿 {path}：{exc}。请确认文件未损坏且未被其他程序占用。"
        ) from exc


def _read_meta(workbook: Any) -> dict[str, tuple[Any, int]]:
    """读取 Meta 工作表，返回 key -> (value, row) 的映射。"""
    sheet = _find_sheet(workbook, "Meta")
    if sheet is None:
        return {}

    meta: dict[str, tuple[Any, int]] = {}
    first_data_row = True
    for row in sheet.iter_rows(min_row=1, max_col=2):
        key_cell = row[0]
        value_cell = row[1] if len(row) > 1 else None
        raw_key = key_cell.value
        if raw_key is None or not str(raw_key).strip():
            continue
        key = str(raw_key).strip().lower()
        if first_data_row and key in {"key", "键"}:
            first_data_row = False
            continue
        first_data_row = False

        if key not in _KNOWN_META_KEYS:
            warnings.warn(
                f"Meta!A{key_cell.row} 中的未知键 {key!r} 已忽略",
                UserWarning,
                stacklevel=2,
            )
            continue
        if key in meta:
            raise AuthoringError(
                f"Meta 中重复的键 {key!r}（第 {key_cell.row} 行）"
            )
        meta[key] = (
            value_cell.value if value_cell is not None else None,
            key_cell.row,
        )
    return meta


def _meta_value(
    meta: Mapping[str, tuple[Any, int]],
    key: str,
    default: Any = None,
) -> Any:
    """读取 Meta 的原始值。"""
    if key not in meta:
        return default
    return meta[key][0]


def _meta_row(meta: Mapping[str, tuple[Any, int]], key: str) -> int:
    """返回 Meta 键所在行号；不存在时返回 1。"""
    return meta[key][1] if key in meta else 1


def _parse_escape_mode(meta: Mapping[str, tuple[Any, int]]) -> str:
    """解析 escape_mode。"""
    raw = _meta_value(meta, "escape_mode", "text")
    value = str(raw).strip().lower() if raw is not None else "text"
    if value not in {"text", "raw"}:
        raise AuthoringError(
            f"Meta!B{_meta_row(meta, 'escape_mode')} 的 escape_mode 必须是 "
            "text 或 raw"
        )
    return value


def _format_text(text: str, escape_mode: str) -> str:
    """按转义模式处理文本。"""
    return escape_authoring_text(text) if escape_mode == "text" else text


def _parse_header_rows(meta: Mapping[str, tuple[Any, int]]) -> int:
    """解析表头行数。"""
    raw = _meta_value(meta, "header_rows", 1)
    if raw is None or str(raw).strip() == "":
        return 1
    if isinstance(raw, bool):
        raise AuthoringError("Meta 的 header_rows 必须是非负整数")
    if isinstance(raw, float) and not raw.is_integer():
        raise AuthoringError(
            f"Meta!B{_meta_row(meta, 'header_rows')} 的 header_rows "
            "必须是非负整数"
        )
    try:
        value = int(raw)
    except (TypeError, ValueError) as exc:
        try:
            numeric = float(str(raw).strip())
        except ValueError:
            numeric = None
        if numeric is None or not numeric.is_integer():
            raise AuthoringError(
                f"Meta!B{_meta_row(meta, 'header_rows')} 的 header_rows "
                "必须是非负整数"
            ) from exc
        value = int(numeric)
    if value < 0:
        raise AuthoringError("Meta 的 header_rows 必须是非负整数")
    return value


def _parse_bool(
    meta: Mapping[str, tuple[Any, int]],
    key: str,
    default: bool,
) -> bool:
    """解析布尔型 Meta。"""
    raw = _meta_value(meta, key, default)
    if isinstance(raw, bool):
        return raw
    if isinstance(raw, (int, float)) and raw in (0, 1):
        return bool(raw)
    if raw is None:
        return default
    value = str(raw).strip().lower()
    if value in {"true", "yes", "1"}:
        return True
    if value in {"false", "no", "0"}:
        return False
    raise AuthoringError(
        f"Meta!B{_meta_row(meta, key)} 的 {key} 必须是 true/false"
    )


def _parse_rule(
    meta: Mapping[str, tuple[Any, int]],
    key: str,
    default: str | None,
    allowed: frozenset[str],
) -> str | None:
    """解析 top_rule / bottom_rule。"""
    raw = _meta_value(meta, key, default)
    if raw is None:
        return None
    value = str(raw).strip().lower()
    if value == "none":
        return None
    if value not in allowed:
        allowed_text = "、".join(sorted(allowed))
        raise AuthoringError(
            f"Meta!B{_meta_row(meta, key)} 的 {key} 必须是 "
            f"{allowed_text} 或 none"
        )
    return value


def _parse_align(
    meta: Mapping[str, tuple[Any, int]],
    ncols: int,
) -> str:
    """解析列对齐方式。"""
    raw = _meta_value(meta, "align", None)
    if raw is None or str(raw).strip() == "":
        return "l" + "c" * (ncols - 1)
    value = str(raw).strip().lower()
    if any(char not in "lcr" for char in value):
        raise AuthoringError(
            f"Meta!B{_meta_row(meta, 'align')} 的 align 仅支持 l、c、r"
        )
    if len(value) != ncols:
        raise AuthoringError(
            f"Meta 的 align 长度为 {len(value)}，但表格有 {ncols} 列"
        )
    return value


def _parse_notes(
    meta: Mapping[str, tuple[Any, int]],
    escape_mode: str,
) -> tuple[str, ...]:
    """解析多行表注。"""
    raw = _meta_value(meta, "notes", None)
    if raw is None:
        return ()
    text = str(raw).replace("\r\n", "\n").replace("\r", "\n")
    lines = [line.strip() for line in text.splitlines()]
    return tuple(
        _format_text(line, escape_mode) for line in lines if line
    )


def _parse_caption(
    meta: Mapping[str, tuple[Any, int]],
    escape_mode: str,
) -> str | None:
    """解析表题。"""
    raw = _meta_value(meta, "caption", None)
    if raw is None:
        return None
    text = str(raw).strip()
    return _format_text(text, escape_mode) if text else None


def _parse_label(meta: Mapping[str, tuple[Any, int]]) -> str | None:
    """解析表标签；标签不转义。"""
    raw = _meta_value(meta, "label", None)
    if raw is None:
        return None
    text = str(raw).strip()
    return text or None


def _parse_notes_style(meta: Mapping[str, tuple[Any, int]]) -> NotesStyle:
    """解析表注版式。"""
    raw = _meta_value(meta, "notes_style", "plain")
    value = str(raw).strip().lower() if raw is not None else "plain"
    if value not in {"plain", "threeparttable"}:
        raise AuthoringError(
            f"Meta!B{_meta_row(meta, 'notes_style')} 的 notes_style 必须是 "
            "plain 或 threeparttable"
        )
    return "plain" if value == "plain" else "threeparttable"


def _parse_optional_raw(
    meta: Mapping[str, tuple[Any, int]],
    key: str,
    default: str | None = None,
) -> str | None:
    """解析不转义的原始 LaTeX 配置值。"""
    raw = _meta_value(meta, key, default)
    if raw is None:
        return default
    text = str(raw).strip()
    return text or None


def _parse_notes_prefix(
    meta: Mapping[str, tuple[Any, int]],
    escape_mode: str,
) -> str:
    """解析表注前缀；显式空值表示取消默认前缀。"""
    if "notes_prefix" not in meta:
        return _format_text("注：", escape_mode)
    raw = _meta_value(meta, "notes_prefix", None)
    if raw is None:
        return ""
    text = str(raw).strip()
    return _format_text(text, escape_mode) if text else ""


def _used_bounds(sheet: Any) -> tuple[int, int, int, int]:
    """计算实际使用区域，包含合并单元格。"""
    min_row: int | None = None
    max_row: int | None = None
    min_col: int | None = None
    max_col: int | None = None

    for row in sheet.iter_rows():
        for cell in row:
            if cell.value is None:
                continue
            row_index = cell.row
            col_index = cell.column
            min_row = row_index if min_row is None else min(min_row, row_index)
            max_row = row_index if max_row is None else max(max_row, row_index)
            min_col = col_index if min_col is None else min(min_col, col_index)
            max_col = col_index if max_col is None else max(max_col, col_index)

    for merged in sheet.merged_cells.ranges:
        min_row = merged.min_row if min_row is None else min(min_row, merged.min_row)
        max_row = merged.max_row if max_row is None else max(max_row, merged.max_row)
        min_col = merged.min_col if min_col is None else min(min_col, merged.min_col)
        max_col = merged.max_col if max_col is None else max(max_col, merged.max_col)

    if min_row is None or max_row is None or min_col is None or max_col is None:
        raise AuthoringError("Table 工作表没有可用的表格内容")
    return min_row, max_row, min_col, max_col


def _merge_layout(
    sheet: Any,
) -> tuple[dict[tuple[int, int], int], set[tuple[int, int]]]:
    """收集横向合并信息，并拒绝纵向合并。"""
    top_left: dict[tuple[int, int], int] = {}
    covered: set[tuple[int, int]] = set()
    for merged in sheet.merged_cells.ranges:
        if merged.max_row != merged.min_row:
            raise AuthoringError(
                f"Table!{merged.coord} 是纵向合并；当前仅支持横向合并"
            )
        width = merged.max_col - merged.min_col + 1
        top_left[(merged.min_row, merged.min_col)] = width
        for col in range(merged.min_col, merged.max_col + 1):
            if col != merged.min_col:
                covered.add((merged.min_row, col))
    return top_left, covered


def _cell_text(
    sheet: Any,
    formula_sheet: Any,
    row: int,
    col: int,
    escape_mode: str,
) -> str:
    """读取并格式化一个单元格。"""
    data_cell = sheet.cell(row=row, column=col)
    formula_cell = formula_sheet.cell(row=row, column=col)
    value = data_cell.value

    if value is None:
        if formula_cell.data_type == "f":
            warnings.warn(
                f"Table!{data_cell.coordinate} 的公式没有缓存值，已按空值处理；"
                "请在 Excel 中复制为值后重试",
                UserWarning,
                stacklevel=3,
            )
        return ""

    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, (int, float)):
        return format_excel_number(value, data_cell.number_format)
    if isinstance(value, (datetime, date, time)):
        return _format_text(str(value), escape_mode)

    text = str(value).replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\n", " ").strip()
    if not text:
        return ""
    return _format_text(text, escape_mode)


def _row_cells(
    sheet: Any,
    formula_sheet: Any,
    row: int,
    min_col: int,
    max_col: int,
    top_left: Mapping[tuple[int, int], int],
    covered: set[tuple[int, int]],
    escape_mode: str,
) -> tuple[Cell, ...]:
    """把一行解析为 Cell 序列，自动补齐尾部空单元格。"""
    cells: list[Cell] = []
    col = min_col
    while col <= max_col:
        if (row, col) in top_left:
            width = top_left[(row, col)]
            text = _cell_text(sheet, formula_sheet, row, col, escape_mode)
            cells.append(Cell(text, colspan=width))
            col += width
            continue
        if (row, col) in covered:
            col += 1
            continue
        text = _cell_text(sheet, formula_sheet, row, col, escape_mode)
        cells.append(Cell(text))
        col += 1
    return tuple(cells)


def _parse_table(
    sheet: Any,
    formula_sheet: Any,
    meta: Mapping[str, tuple[Any, int]],
) -> TableDocument:
    """把 Table 工作表解析成 TableDocument。"""
    escape_mode = _parse_escape_mode(meta)
    min_row, max_row, min_col, max_col = _used_bounds(sheet)
    top_left, covered = _merge_layout(sheet)
    ncols = max_col - min_col + 1

    raw_rows: list[tuple[Cell, ...]] = []
    for row_index in range(min_row, max_row + 1):
        raw_rows.append(
            _row_cells(
                sheet,
                formula_sheet,
                row_index,
                min_col,
                max_col,
                top_left,
                covered,
                escape_mode,
            )
        )

    header_rows = _parse_header_rows(meta)
    if header_rows > len(raw_rows):
        raise AuthoringError(
            f"header_rows={header_rows} 超过 Table 的实际行数 {len(raw_rows)}"
        )

    for index in range(header_rows):
        if not any(cell.text for cell in raw_rows[index]):
            raise AuthoringError(f"Table 第 {min_row + index} 行是空白表头")

    body_rows = raw_rows[header_rows:]
    while body_rows and not any(cell.text for cell in body_rows[-1]):
        body_rows.pop()

    rows: list[tuple[Cell, ...]] = list(raw_rows[:header_rows])
    for body_row in body_rows:
        if any(cell.text for cell in body_row):
            rows.append(body_row)
        else:
            rows.append(())

    if not rows:
        raise AuthoringError("Table 工作表没有有效行")

    align = _parse_align(meta, ncols)
    caption = _parse_caption(meta, escape_mode)
    label = _parse_label(meta)
    notes = _parse_notes(meta, escape_mode)
    notes_prefix = _parse_notes_prefix(meta, escape_mode)
    notes_style = _parse_notes_style(meta)
    top_rule = _parse_rule(meta, "top_rule", "toprule", _TOP_RULES)
    bottom_rule = _parse_rule(meta, "bottom_rule", "bottomrule", _BOTTOM_RULES)
    auto_cmidrule = _parse_bool(meta, "auto_cmidrule", True)
    font = _parse_optional_raw(meta, "font", None)
    float_opts = _parse_optional_raw(meta, "float_opts", "htbp") or "htbp"
    tabcolsep = _parse_optional_raw(meta, "tabcolsep", None)
    arraystretch = _parse_optional_raw(meta, "arraystretch", None)

    return TableDocument(
        columns=align,
        header_rows=header_rows,
        rows=tuple(rows),
        caption=caption,
        label=label,
        notes=notes,
        notes_style=notes_style,
        notes_prefix=notes_prefix,
        top_rule=top_rule,
        bottom_rule=bottom_rule,
        auto_cmidrule=auto_cmidrule,
        font=font,
        float_opts=float_opts,
        tabcolsep=tabcolsep,
        arraystretch=arraystretch,
    )


def read_xlsx(path: str | Path) -> TableDocument:
    """读取 xlsx 工作簿并生成 :class:`TableDocument`。

    参数
    ----
    path : str | Path
        工作簿路径；当前仅支持 ``.xlsx``。

    返回
    ----
    TableDocument
        已校验并完成文本/数字格式转换的表格文档。

    副作用
    ----
    读取文件系统；对公式无缓存值、未知 Meta 键等情况发出 warning。
    """
    source = Path(path)
    if not source.is_file():
        raise AuthoringError(f"工作簿不存在: {source}")
    if source.suffix.lower() != ".xlsx":
        raise AuthoringError("当前仅支持 .xlsx 文件；.xls 和 .csv 暂不支持")

    workbook = None
    formula_workbook = None
    try:
        workbook = _load_workbook(source, data_only=True)
        formula_workbook = _load_workbook(source, data_only=False)

        sheet = _find_sheet(workbook, "Table")
        if sheet is None:
            sheets = "、".join(workbook.sheetnames)
            raise AuthoringError(
                f"工作簿缺少 Table 工作表；现有工作表：{sheets}"
            )
        formula_sheet = _find_sheet(formula_workbook, sheet.title)
        if formula_sheet is None:
            raise AuthoringError("无法读取 Table 工作表的公式信息")

        meta = _read_meta(workbook)
        return _parse_table(sheet, formula_sheet, meta)
    finally:
        if workbook is not None:
            workbook.close()
        if formula_workbook is not None:
            formula_workbook.close()


def render_xlsx(
    input_path: str | Path,
    output_path: str | Path | None = None,
) -> Path:
    """读取 xlsx 并写出 LaTeX 文件。

    参数
    ----
    input_path : str | Path
        输入工作簿。
    output_path : str | Path | None, default None
        输出 .tex 路径；None 时使用输入文件的同名 ``.tex``。

    返回
    ----
    Path
        实际写出的 .tex 路径。

    副作用
    ----
    读取工作簿并写文件。
    """
    source = Path(input_path)
    target = (
        Path(output_path)
        if output_path is not None
        else source.with_suffix(".tex")
    )
    if target.resolve() == source.resolve():
        raise AuthoringError("输出路径不能与输入工作簿相同")
    document = read_xlsx(source)
    return document.to_latex_table().write(target)


def write_template(path: str | Path, *, force: bool = False) -> Path:
    """生成可编辑的 xlsx 制表示例模板。

    参数
    ----
    path : str | Path
        输出路径。
    force : bool, default False
        目标已存在时是否覆盖。

    返回
    ----
    Path
        模板路径。

    副作用
    ----
    写文件系统；目标已存在且 ``force=False`` 时抛
    :class:`AuthoringError`。
    """
    target = Path(path)
    if target.suffix.lower() != ".xlsx":
        raise AuthoringError("模板文件必须使用 .xlsx 扩展名")
    if target.exists() and not force:
        raise AuthoringError(f"文件已存在: {target}；如需覆盖请使用 --force")

    workbook = Workbook()
    table_sheet = workbook.active
    table_sheet.title = "Table"
    meta_sheet = workbook.create_sheet("Meta")
    guide_sheet = workbook.create_sheet("说明")

    header_fill = PatternFill("solid", fgColor="D9E2F3")
    header_font = Font(bold=True)
    thin = Side(style="thin", color="B7B7B7")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    center = Alignment(horizontal="center", vertical="center")
    left = Alignment(horizontal="left", vertical="center")
    wrap = Alignment(wrap_text=True, vertical="top")

    table_sheet["B1"] = "描述统计"
    table_sheet.merge_cells("B1:C1")
    table_sheet["A1"] = ""
    table_sheet["D1"] = ""

    headers = ["变量", "均值", "标准差", "样本量"]
    for col, value in enumerate(headers, start=1):
        cell = table_sheet.cell(row=2, column=col, value=value)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = center
        cell.border = border

    for col in range(1, 5):
        for row in (1, 2):
            cell = table_sheet.cell(row=row, column=col)
            cell.border = border
            if row == 1:
                cell.fill = header_fill
                cell.font = header_font
                cell.alignment = center

    data = [
        (3, "收益率_1", 0.012, 0.034, 1000),
        (4, "$R^2$", 0.123, None, 1000),
        (6, "样本量", 1000, None, None),
    ]
    for row, name, mean, std, count in data:
        table_sheet.cell(row=row, column=1, value=name).alignment = left
        if mean is not None:
            cell = table_sheet.cell(row=row, column=2, value=mean)
            if row == 6:
                cell.number_format = "#,##0"
            else:
                cell.number_format = "0.000"
        if std is not None:
            table_sheet.cell(row=row, column=3, value=std).number_format = "0.000"
        if count is not None:
            table_sheet.cell(
                row=row,
                column=4,
                value=count,
            ).number_format = "#,##0"

    for row in range(1, 7):
        for col in range(1, 5):
            cell = table_sheet.cell(row=row, column=col)
            cell.border = border
            if row > 2:
                cell.alignment = left if col == 1 else center

    table_sheet.freeze_panes = "A3"
    table_sheet.column_dimensions["A"].width = 18
    for column in ("B", "C", "D"):
        table_sheet.column_dimensions[column].width = 14

    meta_rows = [
        ("key", "value"),
        ("caption", "描述统计示例"),
        ("label", "tab:desc"),
        ("notes", "括号内为标准差。\n***、**、* 分别表示在 1%、5%、10% 的水平上显著。"),
        ("align", "lccc"),
        ("header_rows", 2),
        ("font", r"\small"),
        ("auto_cmidrule", "true"),
    ]
    for row_index, (key, meta_value) in enumerate(meta_rows, start=1):
        key_cell = meta_sheet.cell(row=row_index, column=1, value=key)
        value_cell = meta_sheet.cell(row=row_index, column=2, value=meta_value)
        key_cell.alignment = left
        value_cell.alignment = wrap
        if row_index == 1:
            key_cell.fill = header_fill
            key_cell.font = header_font
            value_cell.fill = header_fill
            value_cell.font = header_font
    meta_sheet.column_dimensions["A"].width = 18
    meta_sheet.column_dimensions["B"].width = 60

    guide = [
        "stats_utils 可视化制表模板",
        "",
        "1. 在 Table 工作表中编辑表格；横向合并单元格表示 LaTeX 的跨列。",
        "2. 前 header_rows 行为表头，默认 2；其余行为表体。",
        r"3. 表体中完全空白行会生成 \addlinespace，可用于分组间距。",
        "4. 在 Meta 工作表中修改 caption、label、notes、align 等。",
        r"5. 文本默认转义；$...$ 中的数学公式保留；高级用户可设 escape_mode=raw。",
        "6. 生成命令：uv run stats-utils table render 本文件.xlsx",
        "7. 当前仅支持 .xlsx 与横向合并，不支持纵向合并。",
    ]
    for row_index, line in enumerate(guide, start=1):
        cell = guide_sheet.cell(row=row_index, column=1, value=line)
        cell.alignment = wrap
        if row_index == 1:
            cell.font = Font(bold=True, size=14)
    guide_sheet.column_dimensions["A"].width = 110

    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        workbook.save(target)
    except OSError as exc:
        raise AuthoringError(f"无法写入模板 {target}：{exc}") from exc
    finally:
        workbook.close()
    return target
