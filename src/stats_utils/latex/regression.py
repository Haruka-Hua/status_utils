"""statsmodels 回归结果的 LaTeX 表格适配。

本模块把回归结果转换为 :class:`~stats_utils.latex.core.LatexTable`，
再由表格对象渲染或写文件。它不直接导入 statsmodels，而是通过
``params``、``bse``、``pvalues`` 等属性鸭子类型读取结果对象，
因此对常见的 statsmodels 结果和其他兼容对象都适用。
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from stats_utils.latex.core import Cell, LatexTable
from stats_utils.latex.formatting import (
    LATEX_SIGNIFICANCE_STARS,
    STAR_LEVELS,
    escape_latex,
    format_number,
    format_stars,
    significance_note,
)

__all__ = [
    "LATEX_SIGNIFICANCE_STARS",
    "LATEX_STAT_LABELS",
    "STAT_LABELS",
    "ModelSpec",
    "StatSpec",
    "regout_latex",
    "regression_table",
    "regtable_latex",
]

STAT_LABELS: dict[str, str] = {
    "nobs": "观测值数",
    "r2": r"$R^2$",
    "ar2": r"调整 $R^2$",
    "f": r"$F$ 统计量",
    "aic": "AIC",
    "bic": "BIC",
    "llf": "对数似然",
}

# 旧名称，保持 from stats_utils.utils import LATEX_STAT_LABELS 可用。
LATEX_STAT_LABELS = STAT_LABELS

_CONSTANT_NAMES: frozenset[str] = frozenset(
    {"const", "Intercept", "intercept", "Constant", "constant"}
)


@dataclass(frozen=True, slots=True)
class ModelSpec:
    """一个回归表列所需的模型信息。

    参数
    ----
    result : Any
        statsmodels 风格的结果对象，至少需要 ``params`` 属性。
    label : str | None, default None
        列标签，原始 LaTeX；None 或空字符串时自动使用 ``(1)``、``(2)``。

    副作用
    ----
    构造时校验类型；result 为 None 或 label 非字符串时抛异常。
    """

    result: Any
    label: str | None = None

    def __post_init__(self) -> None:
        if self.result is None:
            raise ValueError("ModelSpec.result 不能为 None")
        if self.label is not None and not isinstance(self.label, str):
            raise TypeError("ModelSpec.label 必须是 str 或 None")


@dataclass(frozen=True, slots=True)
class StatSpec:
    """自定义表尾统计量。

    参数
    ----
    label : str
        统计量在表中显示的标签，原始 LaTeX。
    getter : Callable[[Any], float | int | str | None]
        从结果对象提取统计量的函数；返回字符串时原样输出。
    digits : int | None, default None
        小数位数；None 时使用 ``regression_table`` 的 ``stat_digits``。
    na : str, default "--"
        取不到值时的占位符。

    副作用
    ----
    构造时校验基本类型。
    """

    label: str
    getter: Callable[[Any], float | int | str | None]
    digits: int | None = None
    na: str = "--"

    def __post_init__(self) -> None:
        if not isinstance(self.label, str):
            raise TypeError("StatSpec.label 必须是 str")
        if not callable(self.getter):
            raise TypeError("StatSpec.getter 必须可调用")
        if self.digits is not None and (
            not isinstance(self.digits, int)
            or isinstance(self.digits, bool)
            or self.digits < 0
        ):
            raise ValueError("StatSpec.digits 必须是非负整数或 None")
        if not isinstance(self.na, str):
            raise TypeError("StatSpec.na 必须是 str")


def _get_container(result: Any, name: str) -> Any:
    """安全读取结果对象上的 Series/数组属性。"""
    try:
        return getattr(result, name)
    except (AttributeError, KeyError, TypeError):
        return None


def _parameter_names(result: Any) -> list[str]:
    """提取结果对象的参数名称列表。"""
    params = _get_container(result, "params")
    if params is None:
        raise TypeError("回归结果缺少 params 属性")

    index = getattr(params, "index", None)
    if index is not None and not callable(index):
        return [str(name) for name in index]

    if isinstance(params, Mapping):
        return [str(name) for name in params]

    exog_names = getattr(getattr(result, "model", None), "exog_names", None)
    if exog_names is not None:
        names = [str(name) for name in exog_names]
        try:
            if len(names) == len(params):
                return names
        except TypeError:
            pass

    try:
        length = len(params)
    except TypeError as exc:
        raise TypeError("无法确定回归结果的参数名称") from exc
    return [f"x{index + 1}" for index in range(length)]


def _value_at(container: Any, name: str, position: int) -> Any:
    """按名称优先、位置兜底读取一个系数/标准误/p 值。"""
    if container is None:
        return None
    index = getattr(container, "index", None)
    if index is not None and not callable(index):
        try:
            return container[name]
        except (KeyError, IndexError, TypeError):
            try:
                return container.iloc[position]
            except (AttributeError, IndexError, TypeError):
                return None
    if isinstance(container, Mapping):
        return container.get(name)
    try:
        return container[position]
    except (IndexError, KeyError, TypeError):
        return None


def _coerce_model(
    model: ModelSpec | Mapping[str, Any] | Any,
    index: int,
) -> ModelSpec:
    """把 ModelSpec、字典或裸结果对象统一为 ModelSpec。"""
    if isinstance(model, ModelSpec):
        return model
    if isinstance(model, Mapping):
        result = model.get("res", model.get("result"))
        if result is None:
            raise ValueError(f"第 {index + 1} 个模型缺少 res/result")
        return ModelSpec(result=result, label=model.get("label"))
    # 兼容直接传 statsmodels 结果对象的写法。
    if hasattr(model, "params"):
        return ModelSpec(result=model)
    raise TypeError(
        f"第 {index + 1} 个模型必须是 ModelSpec、字典或带 params 的结果对象"
    )


def _normalize_note_text(note: str | Sequence[str] | None) -> tuple[str, ...]:
    """把 note 参数整理为非空字符串元组。"""
    if note is None:
        return ()
    if isinstance(note, str):
        items: tuple[object, ...] = (note,)
    elif isinstance(note, Sequence) and not isinstance(note, (bytes, bytearray)):
        items = tuple(note)
    else:
        raise TypeError("note 必须是 str、字符串序列或 None")
    if not all(isinstance(item, str) for item in items):
        raise TypeError("note 中的每一项都必须是 str")
    return tuple(item for item in items if isinstance(item, str) and item)


def _format_stat_value(
    spec: StatSpec,
    result: Any,
    stat_digits: int,
) -> str:
    """按 StatSpec 提取并格式化统计量。"""
    try:
        value = spec.getter(result)
    except (AttributeError, KeyError, TypeError, ValueError, OverflowError):
        return spec.na
    if value is None:
        return spec.na
    if isinstance(value, str):
        return value
    digits = stat_digits if spec.digits is None else spec.digits
    return format_number(value, digits, na=spec.na)


_BUILTIN_STATS: dict[str, StatSpec] = {
    "nobs": StatSpec(
        STAT_LABELS["nobs"],
        lambda result: _get_container(result, "nobs"),
        digits=0,
    ),
    "r2": StatSpec(
        STAT_LABELS["r2"],
        lambda result: _get_container(result, "rsquared"),
    ),
    "ar2": StatSpec(
        STAT_LABELS["ar2"],
        lambda result: _get_container(result, "rsquared_adj"),
    ),
    "f": StatSpec(
        STAT_LABELS["f"],
        lambda result: _get_container(result, "fvalue"),
    ),
    "aic": StatSpec(
        STAT_LABELS["aic"],
        lambda result: _get_container(result, "aic"),
    ),
    "bic": StatSpec(
        STAT_LABELS["bic"],
        lambda result: _get_container(result, "bic"),
    ),
    "llf": StatSpec(
        STAT_LABELS["llf"],
        lambda result: _get_container(result, "llf"),
    ),
}


def _resolve_stat(spec: str | StatSpec) -> StatSpec:
    """把统计量名称或 StatSpec 统一为 StatSpec。"""
    if isinstance(spec, StatSpec):
        return spec
    if isinstance(spec, str):
        try:
            return _BUILTIN_STATS[spec]
        except KeyError as exc:
            raise ValueError(f"不支持的统计量: {spec}") from exc
    raise TypeError("stats 中的每一项必须是 str 或 StatSpec")


def _extra_row_cells(
    values: Sequence[str | None] | str,
    ncols: int,
    label: str,
) -> list[str | None]:
    """把 extra_rows 的单元格值扩展为模型列数。"""
    if isinstance(values, str):
        return [values] * ncols
    if isinstance(values, Sequence) and not isinstance(values, (bytes, bytearray)):
        cells = list(values)
        if len(cells) != ncols:
            raise ValueError(
                f"extra_rows 中 {label!r} 的列数为 {len(cells)}，应为 {ncols}"
            )
        for cell in cells:
            if cell is not None and not isinstance(cell, str):
                raise TypeError(
                    f"extra_rows 中 {label!r} 的单元格必须是 str 或 None"
                )
        return cells
    raise TypeError(
        f"extra_rows 中 {label!r} 的值必须是 str 或字符串序列"
    )


def _normalize_below(
    below: Literal["se", "t", "none"] | Sequence[Literal["se", "t"]],
) -> tuple[str, ...]:
    """把 below 参数整理为第二行数据源元组；``"none"`` 返回空元组。"""
    if isinstance(below, str):
        if below == "none":
            return ()
        if below in {"se", "t"}:
            return (below,)
        raise ValueError(f"不支持的 below 取值: {below!r}")
    if isinstance(below, Sequence) and not isinstance(below, (bytes, bytearray)):
        if not below:
            raise ValueError('below 序列不能为空；如需省略第二行请传 "none"')
        sources: list[str] = []
        for item in below:
            if not isinstance(item, str) or item not in {"se", "t"}:
                raise ValueError(f"不支持的 below 取值: {item!r}")
            if item not in sources:
                sources.append(item)
        return tuple(sources)
    raise TypeError('below 必须是 "se"、"t"、"none" 或由它们组成的序列')


def regression_table(
    models: Sequence[ModelSpec | Mapping[str, Any] | Any],
    *,
    caption: str | None = None,
    label: str | None = None,
    var_names: Mapping[str, str] | None = None,
    depvar_title: str | None = None,
    first_col_title: str = "",
    note: str | Sequence[str] | None = None,
    coef_digits: int = 4,
    se_digits: int | None = None,
    t_digits: int | None = None,
    stat_digits: int = 3,
    stats: Sequence[str | StatSpec] = ("nobs", "r2"),
    star_levels: Sequence[tuple[float, str]] = STAR_LEVELS,
    below: Literal["se", "t", "none"] | Sequence[Literal["se", "t"]] = "se",
    include_intercept: bool = True,
    var_order: Sequence[str] | None = None,
    drop_vars: Sequence[str] = (),
    extra_rows: Sequence[tuple[str, Sequence[str | None] | str]] = (),
    add_stars_note: bool = False,
    escape_default_names: bool = True,
    float_opts: str = "htbp",
    font: str | None = r"\small",
    tabcolsep: str | None = None,
    arraystretch: str | None = None,
    notes_style: Literal["plain", "threeparttable"] = "plain",
    notes_prefix: str = "注：",
) -> LatexTable:
    """把若干回归结果排版为 booktabs 风格表格对象。

    参数
    ----
    models : Sequence[ModelSpec | Mapping[str, Any] | Any]
        模型列。推荐使用 :class:`ModelSpec` 或 ``{"label": "(1)", "res": res}``；
        也可直接传 statsmodels 结果对象，此时列标签自动为 ``(1)``、``(2)``。
    caption : str | None, default None
        表题，原始 LaTeX。
    label : str | None, default None
        表标签，原始 LaTeX。
    var_names : Mapping[str, str] | None, default None
        回归元显示名映射。映射值按原始 LaTeX 处理，可写公式；未映射的变量名
        默认转义。
    depvar_title : str | None, default None
        跨列被解释变量标题；只在多模型时输出，保留旧行为。
    first_col_title : str, default ""
        表头第一列文字，原始 LaTeX。
    note : str | Sequence[str] | None, default None
        表注；字符串或字符串序列。
    coef_digits : int, default 4
        系数与标准误的小数位数。
    se_digits : int | None, default None
        标准误行的小数位数；None 时跟随 ``coef_digits``。
    t_digits : int | None, default None
        t 值行的小数位数；None 时跟随 ``se_digits``（解析后）。
    stat_digits : int, default 3
        表尾统计量的小数位数。
    stats : Sequence[str | StatSpec], default ("nobs", "r2")
        表尾统计量。内置 ``nobs``、``r2``、``ar2``、``f``、``aic``、
        ``bic``、``llf``，也可传自定义 :class:`StatSpec`。
    star_levels : Sequence[tuple[float, str]], default STAR_LEVELS
        显著性星号档位。
    below : {"se", "t", "none"} 或其序列, default "se"
        系数行下方第二行的数据源：``"se"`` 标准误、``"t"`` t 值、
        ``"none"`` 省略。也可传序列同时报告两者，例如
        ``below=("se", "t")``，此时每个系数输出两行，标准误用 ``()``、
        t 值用 ``[]`` 包裹以便区分；单一数据源时统一为 ``()``。
    include_intercept : bool, default True
        是否保留常数项。
    var_order : Sequence[str] | None, default None
        显式变量顺序；包含不存在的变量时报错。
    drop_vars : Sequence[str], default ()
        需要排除的变量名。
    extra_rows : Sequence[tuple[str, Sequence[str | None] | str]], default ()
        表尾附加行，例如固定效应；标量值会自动复制到所有模型列。
    add_stars_note : bool, default False
        是否自动追加显著性说明。默认关闭以保持旧输出不变。
    escape_default_names : bool, default True
        未出现在 ``var_names`` 中的变量名是否转义。
    float_opts : str, default "htbp"
        浮动体位置参数；``"htbp"``、``"[htbp]"`` 均可。
    font : str | None, default r"\\small"
        表格字号命令；None 表示不输出。
    tabcolsep : str | None, default None
        列间距值或完整命令。
    arraystretch : str | None, default None
        行高倍数或完整命令。
    notes_style : {"plain", "threeparttable"}, default "plain"
        表注版式。
    notes_prefix : str, default "注："
        第一段表注的前缀；设为空字符串可取消。

    返回
    ----
    LatexTable
        已构建好表头、系数行、第二行（标准误/t 值）、统计量和表注的表格对象。
        可通过 ``.to_latex()``、``.to_tabular()`` 或 ``.write()`` 使用。

    副作用
    ----
    不写文件。表对象仍可继续追加行；自动 ``bottom_rule`` 会保证新增行
    位于 ``\\bottomrule`` 之前。
    """
    if not models:
        raise ValueError("models 不能为空")
    below_sources = _normalize_below(below)
    if not isinstance(first_col_title, str):
        raise TypeError("first_col_title 必须是 str")
    if var_names is not None and not isinstance(var_names, Mapping):
        raise TypeError("var_names 必须是 Mapping 或 None")
    if depvar_title is not None and not isinstance(depvar_title, str):
        raise TypeError("depvar_title 必须是 str 或 None")

    model_specs = [_coerce_model(model, index) for index, model in enumerate(models)]
    ncols = len(model_specs)
    labels = [
        spec.label if spec.label else f"({index + 1})"
        for index, spec in enumerate(model_specs)
    ]

    # 变量顺序：首个模型优先，后续新增变量追加；再按 var_order/drop_vars 过滤。
    param_names: list[list[str]] = []
    ordered_names: list[str] = []
    seen: set[str] = set()
    for spec in model_specs:
        names = _parameter_names(spec.result)
        param_names.append(names)
        for name in names:
            if name not in seen:
                seen.add(name)
                ordered_names.append(name)

    if var_order is not None:
        requested = list(var_order)
        if not all(isinstance(name, str) for name in requested):
            raise TypeError("var_order 中的每一项都必须是 str")
        if len(set(requested)) != len(requested):
            raise ValueError("var_order 中不能有重复变量")
        missing = [name for name in requested if name not in seen]
        if missing:
            raise ValueError(f"var_order 中的变量不存在: {', '.join(missing)}")
        ordered_names = requested

    if not all(isinstance(name, str) for name in drop_vars):
        raise TypeError("drop_vars 中的每一项都必须是 str")
    dropped = set(drop_vars)
    if not include_intercept:
        dropped |= _CONSTANT_NAMES
    ordered_names = [name for name in ordered_names if name not in dropped]

    if not ordered_names:
        raise ValueError("没有可输出的变量")

    stat_specs = [_resolve_stat(spec) for spec in stats]
    resolved_var_names = var_names or {}
    for name in resolved_var_names:
        if not isinstance(name, str):
            raise TypeError("var_names 的键必须是 str")
        if not isinstance(resolved_var_names[name], str):
            raise TypeError("var_names 的值必须是 str")

    notes = list(_normalize_note_text(note))
    if add_stars_note:
        stars_note = significance_note(star_levels)
        if stars_note:
            notes.append(stars_note)

    table = LatexTable(
        ["l"] + ["c"] * ncols,
        top_rule="toprule",
        bottom_rule="bottomrule",
        caption=caption,
        label=label,
        float_opts=float_opts,
        font=font,
        tabcolsep=tabcolsep,
        arraystretch=arraystretch,
        notes=tuple(notes) if notes else None,
        notes_style=notes_style,
        notes_prefix=notes_prefix,
    )

    if depvar_title and ncols > 1:
        table.add_row(Cell(""), Cell(depvar_title, colspan=ncols, align="c"))
        table.add_rule("cmidrule", start=2, end=ncols + 1)

    table.add_header(first_col_title, *labels)

    positions = [
        {name: index for index, name in enumerate(names)}
        for names in param_names
    ]
    second_digits = coef_digits if se_digits is None else se_digits
    t_row_digits = second_digits if t_digits is None else t_digits
    source_attrs = {"se": "bse", "t": "tvalues"}
    source_digits = {"se": second_digits, "t": t_row_digits}
    # 多个第二行数据源时用括号区分：标准误 ()、t 值 []；单一数据源维持 ()。
    wrap_pairs = (
        {"se": ("(", ")"), "t": ("[", "]")}
        if len(below_sources) > 1
        else {"se": ("(", ")"), "t": ("(", ")")}
    )

    for variable_index, variable in enumerate(ordered_names):
        coef_cells: list[str] = []
        below_cells: list[list[str]] = [[] for _ in below_sources]
        for model_index, spec in enumerate(model_specs):
            position = positions[model_index].get(variable)
            if position is None:
                coef_cells.append("")
                for cells in below_cells:
                    cells.append("")
                continue

            result = spec.result
            coefficient = _value_at(_get_container(result, "params"), variable, position)
            coefficient_text = format_number(coefficient, coef_digits)
            pvalue = _value_at(_get_container(result, "pvalues"), variable, position)
            stars = format_stars(pvalue, star_levels)
            if stars and coefficient_text != "--":
                coefficient_text += rf"$^{{{stars}}}$"
            coef_cells.append(coefficient_text)

            for source_index, source in enumerate(below_sources):
                second_value = _value_at(
                    _get_container(result, source_attrs[source]),
                    variable,
                    position,
                )
                if second_value is None:
                    below_cells[source_index].append("--")
                    continue
                left, right = wrap_pairs[source]
                below_cells[source_index].append(
                    f"{left}{format_number(second_value, source_digits[source])}{right}"
                )

        display_name = resolved_var_names.get(variable)
        if display_name is None:
            display_name = (
                escape_latex(variable) if escape_default_names else variable
            )

        table.add_row(display_name, *coef_cells)
        for cells in below_cells:
            table.add_row("", *cells)
        if variable_index < len(ordered_names) - 1:
            table.add_rule("addlinespace")

    if stat_specs or extra_rows:
        table.add_rule("midrule")

        for stat_spec in stat_specs:
            stat_cells = [
                _format_stat_value(stat_spec, spec.result, stat_digits)
                for spec in model_specs
            ]
            table.add_row(stat_spec.label, *stat_cells)

        for extra_label, values in extra_rows:
            if not isinstance(extra_label, str):
                raise TypeError("extra_rows 的行标签必须是 str")
            table.add_row(
                extra_label,
                *_extra_row_cells(values, ncols, extra_label),
            )

    return table


def regtable_latex(
    path: str,
    caption: str,
    label: str,
    models: Sequence[Mapping[str, Any]],
    var_names: dict[str, str] | None = None,
    depvar_title: str | None = None,
    note: str | None = None,
    coef_digits: int = 4,
    stat_digits: int = 3,
    stats: Sequence[str] = ("nobs", "r2"),
    star_map: Sequence[tuple[float, str]] = LATEX_SIGNIFICANCE_STARS,
    float_opts: str = "[htbp]",
    font: str = r"\small",
    tabcolsep: str | None = None,
    mode: str = "w+",
) -> None:
    """兼容旧版接口：生成回归表并直接写入 .tex 文件。

    参数
    ----
    path : str
        输出文件路径。
    caption : str
        表题。
    label : str
        表标签。
    models : Sequence[Mapping[str, Any]]
        旧式模型列表，每项包含 ``"label"`` 与 ``"res"``。
    var_names : dict[str, str] | None, default None
        回归元显示名映射。
    depvar_title : str | None, default None
        跨列被解释变量标题。
    note : str | None, default None
        表注。
    coef_digits : int, default 4
        系数小数位数。
    stat_digits : int, default 3
        统计量小数位数。
    stats : Sequence[str], default ("nobs", "r2")
        表尾统计量。
    star_map : Sequence[tuple[float, str]], default LATEX_SIGNIFICANCE_STARS
        显著性星号档位。
    float_opts : str, default "[htbp]"
        浮动体位置参数。
    font : str, default r"\\small"
        表格字号命令。
    tabcolsep : str | None, default None
        列间距命令或值。
    mode : str, default "w+"
        文件写入模式。

    返回
    ----
    None

    副作用
    ----
    创建父目录并写 ``path``。
    """
    table = regression_table(
        models,
        caption=caption,
        label=label,
        var_names=var_names,
        depvar_title=depvar_title,
        note=note,
        coef_digits=coef_digits,
        stat_digits=stat_digits,
        stats=stats,
        star_levels=star_map,
        float_opts=float_opts,
        font=font,
        tabcolsep=tabcolsep,
    )
    table.write(path, mode=mode)


def regout_latex(path: str, regres: Any, mode: str = "w+") -> None:
    """把 statsmodels 的 ``summary2().as_latex()`` 写入文件。

    参数
    ----
    path : str
        输出文件路径。
    regres : Any
        带 ``summary2()`` 的 statsmodels 结果对象。
    mode : str, default "w+"
        文件写入模式。

    返回
    ----
    None

    副作用
    ----
    创建父目录并写 ``path``；输出内容保持 statsmodels 自带版式。
    """
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open(mode, encoding="utf-8", newline="\n") as fp:
        fp.write(regres.summary2().as_latex())
        fp.write("\n")
