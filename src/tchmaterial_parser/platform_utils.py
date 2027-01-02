# -*- coding: utf-8 -*-
"""平台相关的基础设施：错误输出、只读资源定位、操作系统判定与 Windows 专有库。"""
from __future__ import annotations

import os
import subprocess
import sys, platform, traceback
from pathlib import Path

def print_error(e: Exception) -> None: # 打印错误信息到控制台
    if sys.stderr: # 无控制台运行时 sys.stderr 可能为 None
        # Python 3.8 的 print_exception 要求三个位置参数（3.10 起才允许只传异常对象）。
        traceback.print_exception(type(e), e, e.__traceback__)

def resource_path(*parts: str) -> Path: # 获取源码或 PyInstaller 打包后的只读资源路径
    bundle_root = getattr(sys, "_MEIPASS", None)

    if bundle_root: # PyInstaller 中数据被放在 tchmaterial_parser/assets/
        package_root = Path(bundle_root) / "tchmaterial_parser"
    else: # 源码运行或 wheel 安装
        package_root = Path(__file__).resolve().parent

    return package_root.joinpath(*parts)


def open_folder(directory: str) -> None:
    if os_name == "Windows":
        os.startfile(directory)
    else:
        subprocess.Popen(["open" if os_name == "Darwin" else "xdg-open", directory])


os_name = platform.system() # 获取操作系统类型
if os_name == "Windows": # 在 Windows 操作系统下，导入 Windows 相关库
    try:
        import win32con, ctypes, winreg
    except Exception as e:
        print_error(e)
        win32con = ctypes = winreg = None
else:
    win32con = ctypes = winreg = None


def removeprefix(text, prefix):
    """Python 3.8 没有 str/bytes.removeprefix（3.9+）；Win7 适配的等价实现。"""
    return text[len(prefix):] if text.startswith(prefix) else text
