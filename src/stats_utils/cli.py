"""stats-utils 命令行入口。

顶层只导入标准库；只有执行 ``table`` 子命令时才加载可选制表模块，
因此纯回归用户不会因 CLI 入口而加载 openpyxl。
"""

from __future__ import annotations

import argparse
import importlib.util
import sys
import traceback
from collections.abc import Sequence

__all__ = ["build_parser", "main"]

_MISSING_EXTRA_MESSAGE = (
    "错误：制表模块需要可选依赖 openpyxl。\n"
    "请运行：uv sync --extra authoring\n"
    '或：pip install "stats-utils[authoring]"'
)


def _authoring_available() -> bool:
    """检查可选依赖 openpyxl 是否可用。"""
    return importlib.util.find_spec("openpyxl") is not None


def build_parser() -> argparse.ArgumentParser:
    """构建命令行参数解析器。

    返回
    ----
    argparse.ArgumentParser
        包含 ``table template/check/render/preview`` 的解析器。

    副作用
    ----
    无；不导入 openpyxl。
    """
    parser = argparse.ArgumentParser(
        prog="stats-utils",
        description="stats_utils 命令行工具",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="出错时显示 Python traceback",
    )
    subparsers = parser.add_subparsers(dest="command")

    table_parser = subparsers.add_parser(
        "table",
        help="从 xlsx 工作簿生成 LaTeX 表格",
    )
    table_subparsers = table_parser.add_subparsers(
        dest="table_command",
        required=True,
    )

    template_parser = table_subparsers.add_parser(
        "template",
        help="生成可编辑的 xlsx 示例模板",
    )
    template_parser.add_argument(
        "-o",
        "--output",
        default="table.xlsx",
        help="输出 xlsx 路径（默认 table.xlsx）",
    )
    template_parser.add_argument(
        "--force",
        action="store_true",
        help="覆盖已存在的文件",
    )

    check_parser = table_subparsers.add_parser(
        "check",
        help="校验工作簿但不生成文件",
    )
    check_parser.add_argument("input", help="输入 .xlsx 路径")

    render_parser = table_subparsers.add_parser(
        "render",
        help="把工作簿转换为 .tex",
    )
    render_parser.add_argument("input", help="输入 .xlsx 路径")
    render_parser.add_argument(
        "-o",
        "--output",
        help="输出 .tex 路径；默认与输入同名",
    )
    render_parser.add_argument(
        "--stdout",
        action="store_true",
        help="把 LaTeX 源码输出到 stdout，不写文件",
    )

    preview_parser = table_subparsers.add_parser(
        "preview",
        help="生成并编译预览 PDF",
    )
    preview_parser.add_argument("input", help="输入 .xlsx 路径")
    preview_parser.add_argument(
        "--keep",
        action="store_true",
        help="保留包含 .tex/.log 的临时构建目录",
    )
    preview_parser.add_argument(
        "--no-open",
        action="store_true",
        help="编译后不自动打开 PDF",
    )
    preview_parser.add_argument(
        "--engine",
        default="xelatex",
        help="LaTeX 引擎命令（默认 xelatex）",
    )

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """执行命令行。

    参数
    ----
    argv : Sequence[str] | None, default None
        参数列表；None 时使用 ``sys.argv[1:]``。

    返回
    ----
    int
        成功为 0，用户错误或缺少可选依赖为 1。

    副作用
    ----
    读取/写入文件；预览时运行外部 LaTeX 编译器。
    """
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command is None:
        parser.print_help()
        return 0

    if not _authoring_available():
        print(_MISSING_EXTRA_MESSAGE, file=sys.stderr)
        return 1

    from stats_utils.authoring.commands import dispatch
    from stats_utils.authoring.model import AuthoringError
    from stats_utils.authoring.preview import PreviewError

    try:
        return dispatch(args)
    except (AuthoringError, PreviewError, OSError, ValueError) as exc:
        if args.debug:
            traceback.print_exc()
        else:
            print(f"错误：{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
