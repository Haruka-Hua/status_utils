"""计量经济学常用快速封装与 LaTeX 兼容入口。

LaTeX 制表实现已迁移到 :mod:`stats_utils.latex`；本模块保留旧名称，
方便已有脚本继续使用。
"""

import os
from typing import Any

import matplotlib.pyplot as plt
import pandas as pd
import numpy as np
import statsmodels.api as sm
import statsmodels.stats.stattools as st

from stats_utils.latex import (
    LATEX_SIGNIFICANCE_STARS,
    LATEX_STAT_LABELS,
    regout_latex,
    regtable_latex,
)

__all__ = [
    "LATEX_SIGNIFICANCE_STARS",
    "LATEX_STAT_LABELS",
    "quick_ols",
    "quick_plot",
    "regout",
    "regout_latex",
    "regtable_latex",
    "residual_plot",
]


def regout(
    path: str,
    regres: Any,
    mode: str = "w+",
    has_const: bool = True,
) -> None:
    """把回归摘要与线性表达式写入文本文件。

    参数
    ----
    path : str
        输出文件路径；不存在的父目录会自动创建。
    regres : Any
        statsmodels 回归结果对象。
    mode : str, default "w+"
        文件打开模式。
    has_const : bool, default True
        是否把第一个参数视为常数项；False 时按普通回归元书写。

    返回
    ----
    None

    副作用
    ----
    写文件系统。
    """
    d = os.path.dirname(path)
    if d:
        os.makedirs(d, exist_ok=True)
    with open(path, mode, encoding="utf-8") as fp:
        fp.write(regres.summary().as_text())
        fp.write("\n")
        coeff = regres.params.values
        var_name = regres.params.index
        if has_const:
            model = f"model: {regres.model.endog_names} = ({coeff[0]:.4f})"
        else:
            model = f"model: ({coeff[0]:.4f}){var_name[0]}"
        for i in range(1, len(coeff)):
            model += f" + ({coeff[i]:.4f}){var_name[i]}"
        fp.write(model)
        fp.write("\n")


def quick_ols(
    data: pd.DataFrame,
    x_n: list[str],
    y_n: str,
    missing: str = "drop",
    hasconst: bool = True,
    cov_type: str = "nonrobust",
) -> Any:
    """快速拟合一个 OLS 模型。

    参数
    ----
    data : pandas.DataFrame
        包含被解释变量与解释变量的数据。
    x_n : list[str]
        解释变量列名；``hasconst=True`` 时自动添加常数项。
    y_n : str
        被解释变量列名。
    missing : str, default "drop"
        缺失值处理方式，传给 ``statsmodels.OLS``。
    hasconst : bool, default True
        是否添加常数项。
    cov_type : str, default "nonrobust"
        协方差类型，例如 ``"HC1"``。

    返回
    ----
    Any
        statsmodels 的回归结果对象。

    副作用
    ----
    无；不修改输入 DataFrame。
    """
    if hasconst:
        X = sm.add_constant(data[x_n])
    else:
        X = data[x_n]
    y = data[y_n]
    res = sm.OLS(y, X, missing=missing, hasconst=hasconst).fit(cov_type=cov_type)
    return res


def quick_plot(
    data: pd.DataFrame,
    x_n: str,
    y_n: str,
    reg_res: Any,
    scatter: bool = True,
    reg_line: bool = True,
    line: bool = False,
) -> None:
    """绘制解释变量与被解释变量的散点图及可选拟合线。

    参数
    ----
    data : pandas.DataFrame
        输入数据。
    x_n : str
        横轴变量列名。
    y_n : str
        纵轴变量列名。
    reg_res : Any
        回归结果，用于读取 ``fittedvalues``。
    scatter : bool, default True
        是否绘制散点。
    reg_line : bool, default True
        是否绘制拟合值线。
    line : bool, default False
        是否按原始顺序连线。

    返回
    ----
    None

    副作用
    ----
    修改当前 matplotlib figure，不调用 ``show()``。
    """
    x = data[x_n]
    y = data[y_n]
    plt.xlabel(x_n)
    plt.ylabel(y_n)
    if scatter:
        plt.scatter(x, y)
    if reg_line:
        y_f = reg_res.fittedvalues
        plt.plot(x, y_f)
    if line:
        plt.plot(x, y)


def residual_plot(data: pd.DataFrame, x_n: str, reg_res: Any) -> None:
    """绘制残差对某个解释变量的散点图。

    参数
    ----
    data : pandas.DataFrame
        输入数据。
    x_n : str
        横轴变量列名。
    reg_res : Any
        回归结果，使用 ``resid`` 残差。

    返回
    ----
    None

    副作用
    ----
    修改当前 matplotlib figure，不调用 ``show()``。
    """
    residual = reg_res.resid
    plt.scatter(data[x_n], residual)
    plt.xlabel(x_n)
    plt.ylabel("residual")
    plt.axhline()

def ar_plot(residual: Any) -> None:
    """绘制残差自相关的检验图像。

    参数
    ----
    residual: Any
        残差序列。
    
    返回
    ----
    None

    副作用
    ----
    修改当前 matplotlib figure，不调用 ``show()``。
    """
    plt.scatter(residual[:-1],residual[1:])
    plt.xlabel("RESIDUAL(-1)")
    plt.ylabel("RESIDUAL")
    plt.axhline(c="black")
    plt.axvline(c="black")

def dw_value(reg_res: Any, is_gls: bool = False) -> float:
    """获取回归的 durbin-watson 值。

    参数
    ----
    reg_res : Any
        回归结果。
    is_gls : bool
        是否为广义线性回归。
    
    返回
    ----
    NDArray[float64] : 模型的 dw 值。

    副作用
    ----
    无。
    """
    if(is_gls):
        resids = reg_res.wresid
    else:
        resids = reg_res.resid
    return st.durbin_watson(resids)