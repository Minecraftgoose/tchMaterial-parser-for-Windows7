from __future__ import annotations
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from contextvars import copy_context

import pytest
from pypdf import PdfReader, PdfWriter
try: # pypdf 6.18+ 才有按任务放宽流上限的配置接口；Win7 锁定 5.9.0，没有这组 API
    from pypdf import apply_configuration, get_configuration
    from pypdf.errors import LimitReachedError
except ImportError:
    apply_configuration = get_configuration = LimitReachedError = None
HAS_STREAM_LIMIT = apply_configuration is not None and LimitReachedError is not None

from src.tchmaterial_parser import bookmarks


def test_large_image_keeps_content_and_nested_bookmarks(image_pdf):
    original = PdfReader(image_pdf)
    image_data = original.pages[0]["/Resources"]["/XObject"]["/Im0"].get_data()
    chapters = [{"title": "第一章", "page_index": 1,
                 "children": [{"title": "第一节", "page_index": 1}]}]

    config = apply_configuration(maximum_declared_stream_length=1024) if HAS_STREAM_LIMIT else nullcontext()
    with config as configuration:
        bookmarks.add_bookmarks(str(image_pdf), chapters)
        if HAS_STREAM_LIMIT:
            assert get_configuration() == configuration

    result = PdfReader(image_pdf)
    assert len(result.pages) == 1
    assert result.outline[0].title == "第一章"
    assert result.outline[1][0].title == "第一节"
    assert result.get_destination_page_number(result.outline[1][0]) == 0
    assert result.pages[0]["/Resources"]["/XObject"]["/Im0"].get_data() == image_data


def test_open_download_keeps_valid_bookmarks_below_a_parent_without_a_page(image_pdf):
    chapters = [{"title": "第一章", "page_index": 1, "children": [
        {"title": "单元标题", "children": [{"title": "第一节", "page_index": 1}]},
    ]}]
    with image_pdf.open("r+b") as file:
        bookmarks.add_bookmarks(file, chapters)
        file.seek(0)
        result = PdfReader(file)
        assert result.outline[0].title == "第一章"
        assert result.outline[1][0].title == "第一节"
        assert result.get_destination_page_number(result.outline[1][0]) == 0


def test_aes_encrypted_pdf_keeps_content_and_bookmarks(image_pdf):
    original = PdfReader(image_pdf)
    image_data = original.pages[0]["/Resources"]["/XObject"]["/Im0"].get_data()

    # 只设置所有者密码，模拟平台教材的空用户密码 AES 加密。
    writer = PdfWriter()
    writer.append_pages_from_reader(original)
    writer.encrypt("", "owner", algorithm="AES-256")
    encrypted_pdf = image_pdf.with_name("encrypted.pdf")
    writer.write(encrypted_pdf)
    assert PdfReader(encrypted_pdf).is_encrypted

    bookmarks.add_bookmarks(str(encrypted_pdf), [{"title": "第一章", "page_index": 1}])

    result = PdfReader(encrypted_pdf)
    assert len(result.pages) == 1
    assert result.outline[0].title == "第一章"
    assert result.get_destination_page_number(result.outline[0]) == 0
    assert result.pages[0]["/Resources"]["/XObject"]["/Im0"].get_data() == image_data


@pytest.mark.skipif(not HAS_STREAM_LIMIT, reason="pypdf 5.9 没有声明流上限与 LimitReachedError，该限制由 6.18+ 引入")
def test_declared_length_beyond_file_size_is_rejected(image_pdf):
    data = image_pdf.read_bytes()
    assert b"/Length 4096" in data
    assert len(data) < 9999
    # 保持数字位数不变，避免影响 PDF 的交叉引用偏移。
    data = data.replace(b"/Length 4096", b"/Length 9999", 1)
    image_pdf.write_bytes(data)

    with apply_configuration(maximum_declared_stream_length=1024) as configuration:
        with pytest.raises(RuntimeError, match="写入 PDF 书签失败") as error:
            bookmarks.add_bookmarks(str(image_pdf), [{"title": "第一章", "page_index": 1}])
        assert isinstance(error.value.__cause__, LimitReachedError)
        assert get_configuration() == configuration

    assert image_pdf.read_bytes() == data


@pytest.mark.skipif(not HAS_STREAM_LIMIT, reason="pypdf 5.9 没有按任务隔离的配置上下文，该行为由 6.18+ 引入")
def test_bookmark_limit_does_not_affect_another_thread(image_pdf, monkeypatch):
    entered = threading.Event()
    release = threading.Event()

    def read_pdf(*args, **kwargs):
        entered.set()
        assert release.wait(timeout=5)
        return PdfReader(*args, **kwargs)

    monkeypatch.setattr("pypdf.PdfReader", read_pdf)
    with apply_configuration(maximum_declared_stream_length=1024) as configuration:
        with ThreadPoolExecutor(max_workers=1) as executor:
            future = executor.submit(copy_context().run, bookmarks.add_bookmarks, str(image_pdf),
                                     [{"title": "第一章", "page_index": 1}])
            try:
                assert entered.wait(timeout=5)
                assert get_configuration() == configuration
                with pytest.raises(LimitReachedError):
                    PdfReader(image_pdf).pages[0]["/Resources"]["/XObject"]["/Im0"].get_data()
            finally:
                release.set()
            future.result(timeout=5)

    assert PdfReader(image_pdf).outline[0].title == "第一章"