"""可选制表模块的 CLI 子命令实现。"""

from __future__ import annotations

import argparse
import sys
import warnings
from pathlib import Path
from typing import Any

from stats_utils.authoring import read_xlsx, write_template
from stats_utils.authoring.model import AuthoringError, TableDocument
from stats_utils.authoring.preview import preview_table

__all__ = ["dispatch"]


def _read_document(input_path: str) -> TableDocument:
    """读取工作簿，并把 warning 打印到 stderr。"""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        document = read_xlsx(input_path)
    for warning in caught:
        print(f"警告：{warning.message}", file=sys.stderr)
    return document


def _template(args: argparse.Namespace) -> int:
    """执行 table template。"""
    target = write_template(args.output, force=args.force)
    print(target)
    return 0


def _check(args: argparse.Namespace) -> int:
    """执行 table check。"""
    document = _read_document(args.input)
    print(f"列数：{document.ncols}")
    print(f"行数：{len(document.rows)}（表头 {document.header_rows} 行）")
    print(f"caption：{document.caption or '（无）'}")
    print(f"label：{document.label or '（无）'}")
    print("校验通过")
    return 0


def _render(args: argparse.Namespace) -> int:
    """执行 table render。"""
    if args.stdout and args.output:
        raise AuthoringError("--stdout 不能与 -o/--output 同时使用")

    if args.stdout:
        document = _read_document(args.input)
        sys.stdout.write(document.to_latex_table().to_latex())
        return 0

    document = _read_document(args.input)
    output = Path(args.output) if args.output else Path(args.input).with_suffix(".tex")
    if output.resolve() == Path(args.input).resolve():
        raise AuthoringError("输出路径不能与输入工作簿相同")
    target = document.to_latex_table().write(output)
    print(target)
    return 0


def _preview(args: argparse.Namespace) -> int:
    """执行 table preview。"""
    document = _read_document(args.input)
    table = document.to_latex_table()
    pdf = preview_table(
        table.to_latex(),
        keep=args.keep,
        open_pdf=not args.no_open,
        engine=args.engine,
    )
    print(pdf)
    return 0


def dispatch(args: argparse.Namespace) -> int:
    """根据 argparse 命名空间执行对应子命令。

    参数
    ----
    args : argparse.Namespace
        由 ``stats_utils.cli`` 解析出的参数。

    返回
    ----
    int
        成功时为 0。

    副作用
    ----
    读取/写入文件，预览时运行外部 LaTeX 编译器。
    """
    handlers: dict[str, Any] = {
        "template": _template,
        "check": _check,
        "render": _render,
        "preview": _preview,
    }
    handler = handlers.get(args.table_command)
    if handler is None:
        raise AuthoringError(f"未知的 table 子命令: {args.table_command!r}")
    return handler(args)
