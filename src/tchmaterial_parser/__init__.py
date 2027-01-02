# -*- coding: utf-8 -*-
"""
Module: tchmaterial-parser
Description: 国家中小学智慧教育平台 资源下载工具，支持批量下载电子课本和配套音频，也可按课时下载视频、课件和教案。
Author: 肥宅水水呀、晨叶梦春 以及其他为本工具作出贡献的用户
License: MIT
Notes:
    项目地址：https://github.com/Minecraftgoose/tchMaterial-parser-for-Windows7
"""
from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("tchMaterial-parser-for-Windows7") # 已 pip install 时从包元数据读取
except PackageNotFoundError:
    # Win7 适配：源码直接运行（未 pip install）时没有包元数据，退回硬编码版本号，避免导入即崩溃。
    # 改动版本号时记得同步 pyproject.toml 与 version_info.txt。
    __version__ = "5.0"