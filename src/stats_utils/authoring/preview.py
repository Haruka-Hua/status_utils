"""可选制表模块的 XeLaTeX 预览支持。

预览只依赖外部 xelatex 可执行文件，不引入 Python 依赖。
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import webbrowser
from pathlib import Path

__all__ = ["PreviewError", "preview_table"]

_DOCUMENT_TEMPLATE = r"""\documentclass[UTF8]{{ctexart}}
\usepackage{{booktabs}}
\usepackage{{threeparttable}}
\begin{{document}}
{table_source}
\end{{document}}
"""


class PreviewError(RuntimeError):
    """预览编译或打开 PDF 失败时抛出的异常。"""


def _open_pdf(path: Path) -> None:
    """用系统默认方式打开 PDF。"""
    try:
        if sys.platform == "win32":
            os.startfile(path)  # type: ignore[attr-defined]
            return
        if sys.platform == "darwin":
            command = ["open", str(path)]
        else:
            opener = shutil.which("xdg-open")
            if opener is None:
                if webbrowser.open(path.as_uri()):
                    return
                raise PreviewError(f"无法自动打开 PDF，请手动打开: {path}")
            command = [opener, str(path)]
        subprocess.Popen(
            command,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    except OSError as exc:
        raise PreviewError(f"无法打开 PDF: {path}；{exc}") from exc


def preview_table(
    table_source: str,
    *,
    keep: bool = False,
    open_pdf: bool = True,
    engine: str = "xelatex",
) -> Path:
    """编译 LaTeX 表格并返回 PDF 路径。

    参数
    ----
    table_source : str
        已生成的表格 LaTeX 源码。
    keep : bool, default False
        是否保留临时构建目录（包括 .tex、.log 文件）。
    open_pdf : bool, default True
        编译成功后是否自动打开 PDF。
    engine : str, default "xelatex"
        LaTeX 引擎命令名。

    返回
    ----
    Path
        PDF 路径。``keep=False`` 时 PDF 会被复制到系统临时目录，
        构建目录会被清理。

    副作用
    ----
    写临时文件、运行外部 LaTeX 编译器，并可能启动 PDF 查看器。
    """
    if not isinstance(table_source, str):
        raise TypeError("table_source 必须是 str")
    compiler = shutil.which(engine)
    if compiler is None:
        raise PreviewError(
            f"找不到 LaTeX 引擎 {engine!r}；请安装 TeX Live 并确保 "
            f"{engine} 在 PATH 中"
        )

    build_dir = Path(tempfile.mkdtemp(prefix="stats_utils_preview_"))
    document = _DOCUMENT_TEMPLATE.format(table_source=table_source)
    tex_path = build_dir / "document.tex"
    tex_path.write_text(document, encoding="utf-8")

    try:
        completed = subprocess.run(
            [
                compiler,
                "-no-shell-escape",
                "-interaction=nonstopmode",
                "-halt-on-error",
                "document.tex",
            ],
            cwd=build_dir,
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise PreviewError("LaTeX 编译超时（120 秒）") from exc
    pdf_path = build_dir / "document.pdf"
    if completed.returncode != 0 or not pdf_path.is_file():
        log_path = build_dir / "document.log"
        log = ""
        if log_path.is_file():
            log = log_path.read_text(encoding="utf-8", errors="replace")[-3000:]
        raise PreviewError(
            "LaTeX 编译失败。\n"
            f"退出码：{completed.returncode}\n"
            f"日志尾部：\n{log or (completed.stdout + completed.stderr)[-3000:]}"
        )

    if keep:
        result = pdf_path
    else:
        fd, name = tempfile.mkstemp(prefix="stats_utils_preview_", suffix=".pdf")
        os.close(fd)
        result = Path(name)
        shutil.copy2(pdf_path, result)
        shutil.rmtree(build_dir, ignore_errors=True)

    if open_pdf:
        _open_pdf(result)
    return result
