"""可选的 xlsx 制表模块。

基础安装不会导入本模块；只有需要 xlsx 工作簿制表时才安装
``authoring`` extra 并调用其中的函数。
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from stats_utils.authoring.model import (
    AuthoringError,
    TableDocument,
    escape_authoring_text,
)

if TYPE_CHECKING:
    from pathlib import Path

__all__ = [
    "AuthoringError",
    "TableDocument",
    "escape_authoring_text",
    "read_xlsx",
    "render_xlsx",
    "write_template",
]


def read_xlsx(path: str | Path) -> TableDocument:
    """读取工作簿；首次调用时才导入 openpyxl。

    参数
    ----
    path : str | Path
        .xlsx 文件路径。

    返回
    ----
    TableDocument
        解析后的表格文档。

    副作用
    ----
    读取文件；缺少 openpyxl 时抛带安装提示的 ModuleNotFoundError。
    """
    from stats_utils.authoring.xlsx import read_xlsx as _read_xlsx

    return _read_xlsx(path)


def render_xlsx(
    input_path: str | Path,
    output_path: str | Path | None = None,
) -> Path:
    """读取工作簿并写出 .tex；首次调用时才导入 openpyxl。

    参数
    ----
    input_path : str | Path
        输入工作簿。
    output_path : str | Path | None, default None
        输出路径；None 时使用同名 .tex。

    返回
    ----
    Path
        输出路径。

    副作用
    ----
    读取并写文件。
    """
    from stats_utils.authoring.xlsx import render_xlsx as _render_xlsx

    return _render_xlsx(input_path, output_path)


def write_template(path: str | Path, *, force: bool = False) -> Path:
    """生成空白模板；首次调用时才导入 openpyxl。

    参数
    ----
    path : str | Path
        输出 .xlsx 路径。
    force : bool, default False
        是否覆盖已有文件。

    返回
    ----
    Path
        模板路径。

    副作用
    ----
    写文件。
    """
    from stats_utils.authoring.xlsx import write_template as _write_template

    return _write_template(path, force=force)
