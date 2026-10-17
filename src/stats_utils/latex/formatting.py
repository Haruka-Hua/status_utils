"""LaTeX 制表所需的文本与数值格式化工具。

本模块只依赖标准库，不导入 pandas / statsmodels，便于在纯文本场景下复用。
所有返回 LaTeX 片段的函数默认不做额外包装，调用者可以把结果直接拼进表格单元格。
"""

from __future__ import annotations

import math
from collections.abc import Sequence

__all__ = [
    "LATEX_SIGNIFICANCE_STARS",
    "STAR_LEVELS",
    "escape_latex",
    "format_number",
    "format_stars",
    "significance_note",
]

# 与旧 utils.py 中的默认值保持一致：阈值从小到大排列，匹配时按阈值从大到小检查。
STAR_LEVELS: tuple[tuple[float, str], ...] = (
    (0.10, "*"),
    (0.05, "**"),
    (0.01, "***"),
)

# 旧名称，供 from stats_utils.utils import LATEX_SIGNIFICANCE_STARS 继续使用。
LATEX_SIGNIFICANCE_STARS = STAR_LEVELS

_LATEX_ESCAPE_MAP: dict[int, str] = str.maketrans(
    {
        "\\": r"\textbackslash{}",
        "&": r"\&",
        "%": r"\%",
        "$": r"\$",
        "#": r"\#",
        "_": r"\_",
        "{": r"\{",
        "}": r"\}",
        "~": r"\textasciitilde{}",
        "^": r"\textasciicircum{}",
    }
)


def escape_latex(text: str) -> str:
    """转义普通文本中的 LaTeX 特殊字符。

    参数
    ----
    text : str
        需要作为普通文本排版的字符串。

    返回
    ----
    str
        转义后的 LaTeX 片段，可安全放入文本模式。

    副作用
    ----
    无。使用单遍 ``str.translate``，不会把新插入的反斜杠和花括号再次转义。
    """
    return text.translate(_LATEX_ESCAPE_MAP)


def format_number(
    value: object,
    digits: int = 4,
    *,
    na: str = "--",
    trim: bool = False,
    math_minus: bool = True,
) -> str:
    """把数值格式化为表格单元格中的 LaTeX 文本。

    参数
    ----
    value : object
        任意可转换为 float 的数值；``None``、NaN、inf 或无法转换时返回 ``na``。
    digits : int, default 4
        小数位数，必须为非负整数。
    na : str, default "--"
        缺失值占位符，原样输出。
    trim : bool, default False
        是否去掉小数末尾无意义的零。
    math_minus : bool, default True
        是否把负号输出为数学模式 ``$-$``，以获得更接近排版习惯的减号。

    返回
    ----
    str
        格式化后的 LaTeX 文本。

    副作用
    ----
    无。``-0.0`` 以及四舍五入后为零的负数不会输出负号。
    """
    if not isinstance(digits, int) or isinstance(digits, bool) or digits < 0:
        raise ValueError("digits 必须是非负整数")
    if value is None:
        return na
    try:
        number = float(value)  # type: ignore[arg-type]
    except (TypeError, ValueError, OverflowError):
        return na
    if math.isnan(number) or math.isinf(number):
        return na

    formatted = f"{abs(number):.{digits}f}"
    if trim and "." in formatted:
        formatted = formatted.rstrip("0").rstrip(".")
        if not formatted:
            formatted = "0"

    # 避免把 -0.0000 之类的值输出成负号；同时兼容 trim 后只剩 "0" 的情况。
    try:
        is_nonzero = float(formatted) != 0.0
    except ValueError:
        is_nonzero = True
    if number < 0 and is_nonzero:
        return ("$-$" if math_minus else "-") + formatted
    return formatted


def _normalize_star_levels(
    levels: Sequence[tuple[float, str]],
) -> tuple[tuple[float, str], ...]:
    """校验并按阈值升序整理显著性档位。

    参数
    ----
    levels : Sequence[tuple[float, str]]
        每项为 ``(p 值上限, 星号)``。

    返回
    ----
    tuple[tuple[float, str], ...]
        阈值从小到大排序后的不可变序列；先检查严格档位。

    副作用
    ----
    无。阈值必须在 ``[0, 1]`` 内，星号不能为空，否则抛 ``ValueError``。
    """
    normalized: list[tuple[float, str]] = []
    for threshold, mark in levels:
        try:
            p_limit = float(threshold)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"显著性阈值不合法: {threshold!r}") from exc
        if not 0.0 <= p_limit <= 1.0:
            raise ValueError(f"显著性阈值必须在 [0, 1] 内: {threshold!r}")
        if not mark:
            raise ValueError("显著性星号不能为空")
        normalized.append((p_limit, str(mark)))
    normalized.sort(key=lambda item: item[0])
    return tuple(normalized)


def format_stars(
    pvalue: float | None,
    levels: Sequence[tuple[float, str]] = STAR_LEVELS,
    *,
    strict: bool = True,
) -> str:
    """根据 p 值返回显著性星号。

    参数
    ----
    pvalue : float | None
        p 值；``None``、NaN 或 inf 时返回空字符串。
    levels : Sequence[tuple[float, str]], default STAR_LEVELS
        ``(p 值上限, 星号)`` 序列；内部会按阈值升序检查，
        即优先匹配最严格的档位。
    strict : bool, default True
        True 表示使用严格小于（``p < threshold``），与旧实现一致；
        False 表示使用 ``p <= threshold``。

    返回
    ----
    str
        匹配到的星号；未达到任何阈值时返回空字符串。

    副作用
    ----
    无。非法档位定义会抛 ``ValueError``。
    """
    if pvalue is None:
        return ""
    try:
        p = float(pvalue)
    except (TypeError, ValueError, OverflowError):
        return ""
    if math.isnan(p) or math.isinf(p):
        return ""

    for threshold, mark in _normalize_star_levels(levels):
        matched = p < threshold if strict else p <= threshold
        if matched:
            return mark
    return ""


def _format_percent(threshold: float) -> str:
    """把 0~1 的显著性阈值格式化为百分比文本。"""
    return f"{threshold * 100:g}%"


def significance_note(
    levels: Sequence[tuple[float, str]] = STAR_LEVELS,
) -> str:
    """生成中文显著性说明句。

    参数
    ----
    levels : Sequence[tuple[float, str]], default STAR_LEVELS
        ``(p 值上限, 星号)`` 序列，支持自定义档位。

    返回
    ----
    str
        例如 ``"***、**、* 分别表示在 1%、5%、10% 的水平上显著。"``。
        空档位序列返回空字符串。

    副作用
    ----
    无。非法档位定义会抛 ``ValueError``。
    """
    normalized = _normalize_star_levels(levels)
    if not normalized:
        return ""
    # 注释按“最严格 -> 最宽松”的顺序书写，符合经济学论文的习惯。
    ordered = normalized
    marks = "、".join(mark for _, mark in ordered)
    percentages = "、".join(_format_percent(threshold) for threshold, _ in ordered)
    return f"{marks} 分别表示在 {percentages} 的水平上显著。"
