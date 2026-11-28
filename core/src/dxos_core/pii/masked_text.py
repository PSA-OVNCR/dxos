# SPDX-FileCopyrightText: 2026 PSA_OVNCR
# SPDX-License-Identifier: Apache-2.0
"""Chữ của một tệp PDF **đã che dữ liệu cá nhân**, dành cho tác tử AI và công cụ khác (``docs/tac-tu-ai.md``).

Đây là con đường duy nhất để một tác tử AI đọc nội dung văn bản: nó không có ``reveal_pii`` (F9), nên bản gốc
của tệp có phát hiện luôn khóa với nó, còn bản che là ảnh. Chữ trả về được che hai lớp:

1. Mọi ký tự nằm trong hộp của một phát hiện của bộ dò (CCCD, số điện thoại, số tài khoản) thành ``█``.
2. Thêm một lớp thô: mọi dãy từ 9 chữ số trở lên (cho phép một dấu cách, ``.`` hay ``-`` giữa các chữ số) cũng
   thành ``█``, để số mà bộ dò bỏ sót (điện thoại bàn ``02x``, ``84…`` không có ``+``, mã số thuế) không
   lọt ra. Số ngắn hơn (số ký hiệu, ngày tháng, số tiền ngắn) giữ nguyên để AI còn đọc hiểu văn bản.

Trang không có lớp chữ được nhận dạng bằng OCR nếu lõi bật OCR (``docs/ocr.md``); OCR lỗi thì trang đó trả
rỗng và ``ocr_failed`` liệt kê số trang, không bao giờ trả chữ chưa che. Tối đa ``MAX_TEXT_PAGES`` trang.

Hàm đồng bộ, chặn (PDFium, regex, Tesseract): bên gọi chạy trong ``asyncio.to_thread``.
"""

import re
from collections.abc import Sequence
from dataclasses import dataclass

from dxos_core.pii.detect import DETECTABLE, Box, detect_text
from dxos_core.pii.ocr import OcrConfig, OcrError, ocr_pages

MAX_TEXT_PAGES = 20
MASK = "█"
_LONG_DIGITS = re.compile(r"[0-9](?:[ .\-]?[0-9]){8,}")


@dataclass(frozen=True)
class MaskedPage:
    page: int
    text: str
    ocr: bool


@dataclass(frozen=True)
class MaskedText:
    pages: list[MaskedPage]
    masked_chars: int
    truncated: bool
    ocr_failed: list[int]


def _inside(box: Box, cover: Box, tol: float = 0.5) -> bool:
    cx, cy = (box.left + box.right) / 2, (box.bottom + box.top) / 2
    return (cover.left - tol <= cx <= cover.right + tol) and (cover.bottom - tol <= cy <= cover.top + tol)


def mask_page(text: str, boxes: Sequence[Box | None]) -> tuple[str, int]:
    """Chữ đã che của một trang và số ký tự đã che. ``len(text) == len(boxes)``."""
    covers = [b for f in detect_text(text, boxes, DETECTABLE) for b in f.boxes]
    out = list(text)
    masked = 0
    for i, box in enumerate(boxes):
        if box is not None and out[i].strip() and any(_inside(box, c) for c in covers):
            out[i] = MASK
            masked += 1
    joined = "".join(out)

    def _blot(m: re.Match) -> str:
        return "".join(MASK if ch.isdigit() else ch for ch in m.group(0))

    blotted = _LONG_DIGITS.sub(_blot, joined)
    masked += sum(1 for a, b in zip(joined, blotted, strict=True) if a != b)
    return blotted, masked


def _first_pages(data: bytes, limit: int) -> tuple[list[tuple[str, list[Box | None]]], int]:
    """Chữ và hộp của tối đa ``limit`` trang đầu, cùng tổng số trang. Khóa PDFium giữ từng trang."""
    import pypdfium2 as pdfium

    from dxos_core.objects import pdfcheck
    from dxos_core.pii.job import _extract_page  # tránh vòng import (job dùng ocr, ocr dùng detect)

    with pdfcheck._LOCK:
        doc = pdfium.PdfDocument(data)
        count = len(doc)
    try:
        pages = []
        for index in range(min(count, limit)):
            with pdfcheck._LOCK:
                page = doc[index]
                try:
                    pages.append(_extract_page(page, index + 1))
                finally:
                    page.close()
        return pages, count
    finally:
        with pdfcheck._LOCK:
            doc.close()


def masked_text(data: bytes, ocr: OcrConfig | None, max_pages: int = MAX_TEXT_PAGES) -> MaskedText:
    """Chữ đã che của tối đa ``max_pages`` trang đầu. Ném lỗi của PDFium nếu tệp không mở được."""
    pages, count = _first_pages(data, max_pages)
    truncated = count > max_pages
    from_ocr: set[int] = set()
    failed: list[int] = []
    if ocr is not None:
        blank = [i + 1 for i, (text, _) in enumerate(pages) if not text.strip()]
        for number in blank:
            try:
                recognized = ocr_pages(data, [number], ocr)
            except OcrError:
                failed.append(number)
                continue
            pages[number - 1] = recognized[number]
            from_ocr.add(number)
    out: list[MaskedPage] = []
    total = 0
    for index, (text, boxes) in enumerate(pages, start=1):
        if index in failed:
            out.append(MaskedPage(index, "", False))
            continue
        clean, n = mask_page(text, boxes)
        total += n
        out.append(MaskedPage(index, clean, index in from_ocr))
    return MaskedText(out, total, truncated, failed)
