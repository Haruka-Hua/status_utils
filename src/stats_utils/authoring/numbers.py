"""把 Excel 数值及其显示格式转换为 LaTeX 文本。"""

from __future__ import annotations

import math
from datetime import date, datetime, time
from typing import Any

__all__ = ["format_excel_number"]

_DATE_TOKENS: tuple[str, ...] = ("yy", "dd", "hh", "ss")


def _trim_decimal(text: str) -> str:
    """去掉小数末尾无意义的零。"""
    if "." not in text:
        return text
    return text.rstrip("0").rstrip(".")


def _general_number(number: float) -> str:
    """按近似 Excel General 的方式格式化数值。"""
    if math.isnan(number) or math.isinf(number):
        return "--"
    if number.is_integer() and abs(number) < 1e15:
        return str(int(number))
    return format(number, ".12g")


def _decimal_spec(number_format: str) -> tuple[int, bool]:
    """从数字格式中提取小数位数与是否去掉尾零。

    只处理小数点后的连续 ``0`` / ``#``；其他符号视为格式结束。
    """
    if "." not in number_format:
        return 0, False
    tail = number_format.split(".", 1)[1]
    digits = 0
    trim = True
    for char in tail:
        if char in "0#":
            digits += 1
            if char == "0":
                trim = False
        else:
            break
    return digits, trim


def format_excel_number(value: Any, number_format: str | None = None) -> str:
    """把数值按常见 Excel 数字格式转换成表格文本。

    参数
    ----
    value : Any
        Excel 单元格的值；非数值会按字符串处理。
    number_format : str | None, default None
        Excel 的 ``number_format`` 字符串。

    返回
    ----
    str
        可放入 LaTeX 表格的文本。百分比会输出 ``\\%``，避免被 LaTeX
        当作注释。

    副作用
    ----
    无。仅支持常见单段格式；复杂格式、日期格式与多段条件格式回退到
    General 形式。
    """
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, (datetime, date, time)):
        return str(value)
    if not isinstance(value, (int, float)):
        return str(value)

    number = float(value)
    if math.isnan(number) or math.isinf(number):
        return "--"

    fmt = (number_format or "General").strip()
    lower_fmt = fmt.lower()
    if (
        not fmt
        or lower_fmt in {"general", "@"}
        or ";" in fmt
        or "[" in fmt
        or "(" in fmt
        or ")" in fmt
        or "\\" in fmt
        or any(token in lower_fmt for token in _DATE_TOKENS)
    ):
        return _general_number(number)

    if "%" in fmt:
        digits, trim = _decimal_spec(fmt)
        text = f"{number * 100:.{digits}f}"
        if trim:
            text = _trim_decimal(text)
        return text + r"\%"

    upper_fmt = fmt.upper()
    if "E+" in upper_fmt or "E-" in upper_fmt:
        digits, _ = _decimal_spec(fmt)
        return f"{number:.{digits}E}"

    digits, trim = _decimal_spec(fmt)
    grouping = "," in fmt
    text = f"{number:,.{digits}f}" if grouping else f"{number:.{digits}f}"
    if trim:
        text = _trim_decimal(text)
    return text
