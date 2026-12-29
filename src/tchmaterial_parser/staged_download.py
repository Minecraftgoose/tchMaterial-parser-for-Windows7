from __future__ import annotations
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
import os
from pathlib import Path
from typing import BinaryIO


def stage_download(save_path: str) -> AbstractContextManager[tuple[BinaryIO, Callable[[], None]]]:
    """在目标卷暂存下载，完成后提交本任务打开的文件。"""
    destination = Path(os.path.abspath(save_path))
    return _stage_windows(destination)


@contextmanager
def _stage_windows(destination: Path) -> Iterator[tuple[BinaryIO, Callable[[], None]]]:
    import msvcrt
    import win32con
    import win32file

    temporary = f"{destination}.tmp"
    handle = win32file.CreateFile(
        temporary, win32con.GENERIC_READ | win32con.GENERIC_WRITE | win32con.DELETE,
        0, None, win32con.CREATE_NEW, win32con.FILE_ATTRIBUTE_NORMAL, None,
    )
    try:
        fd = msvcrt.open_osfhandle(int(handle), os.O_RDWR | os.O_BINARY)
    except BaseException:
        try:
            win32file.SetFileInformationByHandle(handle, win32file.FileDispositionInfo, True)
        finally:
            handle.Close()
        raise
    native_handle = handle.Detach() # 由 Python 文件对象负责关闭句柄
    published = False
    with os.fdopen(fd, "w+b") as file:
        def publish() -> None:
            nonlocal published
            file.flush()
            win32file.SetFileInformationByHandle(native_handle, win32file.FileRenameInfo, {
                "ReplaceIfExists": True, "RootDirectory": None, "FileName": str(destination),
            })
            published = True

        try:
            yield file, publish
        finally:
            if not published:
                win32file.SetFileInformationByHandle(native_handle, win32file.FileDispositionInfo, True)
