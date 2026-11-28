# SPDX-FileCopyrightText: 2026 PSA_OVNCR
# SPDX-License-Identifier: Apache-2.0
"""Nhận dạng chữ (OCR) cho trang PDF **không có lớp chữ** (bản scan), để bộ dò dữ liệu cá nhân có chữ mà dò.

Dùng Tesseract (Apache-2.0) như một **chương trình độc lập** (giải đáp G2 của BTC): worker gọi tệp chạy
``tesseract`` qua ``subprocess``, không shell, không mạng, ảnh vào qua stdin và kết quả TSV ra stdout. Không
thêm thư viện Python nào: ảnh trang dựng bằng PDFium (đã có), mã hóa PNG bằng ``pii.png`` (thư viện chuẩn).

Toạ độ: trang được dựng ở khổ **đang hiển thị** (đã xoay, đã cắt), như ``pii.redact``. Hộp TSV tính bằng điểm
ảnh, gốc trên-trái; đổi sang PDF point, gốc dưới-trái, đúng quy ước ``pii.detect.Box``. Nhờ vậy bản che (dựng
lại trang thành ảnh rồi tô đen hộp) che đúng chỗ trên bản scan mà không cần biết hộp đến từ OCR.

Chữ của trang được ghép từ các từ: từ trong một dòng nối bằng một dấu cách, các dòng nối bằng ``\\n``. Hộp
từng ký tự là hộp của từ chia đều theo số ký tự (chữ số có độ rộng gần đều); ký tự ngăn cách có hộp ``None``.
Bản che nở thêm ``pad_pt`` quanh hộp nên sai số chia đều được phủ.

Fail-closed: mọi lỗi (thiếu chương trình, hết giờ, mã thoát khác 0, TSV hỏng) ném ``OcrError``; bên gọi ghi
lần dò là ``FAILED`` (cần người rà, bản gốc giữ khóa), không bao giờ coi trang không đọc được là "không có dữ
liệu cá nhân". Không ghi nội dung nhận dạng được vào log hay thông báo lỗi (I5).
"""

import os
import shlex
import subprocess
from collections.abc import Sequence
from dataclasses import dataclass

import pypdfium2 as pdfium

from dxos_core.objects import pdfcheck
from dxos_core.pii.detect import Box
from dxos_core.pii.png import encode_png

_MAX_TSV_BYTES = 8 * 1024 * 1024
_MAX_PX = 6000


class OcrError(Exception):
    """Không nhận dạng được một trang. Thông báo không chứa nội dung trang."""


@dataclass(frozen=True)
class OcrConfig:
    """Cấu hình OCR của worker (``Settings.ocr_*``). ``langs`` dạng ``vie+eng``."""

    langs: str
    command: str = "tesseract"
    dpi: int = 300
    max_pages: int = 50
    timeout_s: float = 120.0


@dataclass(frozen=True)
class Word:
    """Một từ trong TSV của Tesseract: khối, đoạn, dòng và hộp điểm ảnh (gốc trên-trái)."""

    block: int
    par: int
    line: int
    left: int
    top: int
    width: int
    height: int
    text: str


def parse_tsv(tsv: str) -> list[Word]:
    """Các từ (level 5, chữ khác rỗng) theo thứ tự Tesseract trả. Dòng tiêu đề và dòng cấp khác bị bỏ qua.
    TSV hỏng (thiếu cột, số không đọc được) thì ném ``OcrError``."""
    words: list[Word] = []
    lines = tsv.splitlines()
    if not lines or not lines[0].startswith("level\t"):
        raise OcrError("TSV của Tesseract không có dòng tiêu đề")
    for raw in lines[1:]:
        if not raw.strip():
            continue
        cols = raw.split("\t")
        if len(cols) < 12:
            raise OcrError("TSV của Tesseract thiếu cột")
        try:
            level = int(cols[0])
            block, par, line = int(cols[2]), int(cols[3]), int(cols[4])
            left, top, width, height = int(cols[6]), int(cols[7]), int(cols[8]), int(cols[9])
        except ValueError as exc:
            raise OcrError("TSV của Tesseract có cột số không hợp lệ") from exc
        text = "\t".join(cols[11:]).strip()
        if level != 5 or not text or width <= 0 or height <= 0:
            continue
        words.append(Word(block, par, line, left, top, width, height, text))
    return words


def words_to_page(words: Sequence[Word], number: int, height_pt: float, scale: float
                  ) -> tuple[str, list[Box | None]]:
    """Chữ của trang ``number`` (từ 1) và hộp từng ký tự (``len(text) == len(boxes)``), PDF point gốc
    dưới-trái. ``scale`` là số điểm ảnh trên một point của ảnh đã đưa cho Tesseract."""
    text: list[str] = []
    boxes: list[Box | None] = []
    prev: tuple[int, int, int] | None = None
    for w in words:
        key = (w.block, w.par, w.line)
        if prev is not None:
            text.append(" " if key == prev else "\n")
            boxes.append(None)
        prev = key
        left, right = w.left / scale, (w.left + w.width) / scale
        top, bottom = height_pt - w.top / scale, height_pt - (w.top + w.height) / scale
        step = (right - left) / len(w.text)
        for i, ch in enumerate(w.text):
            text.append(ch)
            boxes.append(Box(number, left + i * step, bottom, left + (i + 1) * step, top))
    return "".join(text), boxes


def _render_png(page: pdfium.PdfPage, dpi: int) -> tuple[bytes, float, float]:
    """PNG của trang ở khổ hiển thị, ``dpi`` (hạ nếu quá ``_MAX_PX`` mỗi chiều). Trả (png, scale, cao pt).
    Bên gọi giữ ``pdfcheck._LOCK``."""
    width, height = page.get_size()
    scale = dpi / 72
    longest = max(width, height)
    if longest * scale > _MAX_PX:
        scale = _MAX_PX / longest
    bitmap = page.render(scale=scale, rev_byteorder=True)
    try:
        w, h, stride, channels = bitmap.width, bitmap.height, bitmap.stride, bitmap.n_channels
        view = memoryview(bitmap.buffer).cast("B")
        if channels == 3 and stride == 3 * w:
            rgb = bytes(view[: 3 * w * h])
        elif channels == 3:
            rgb = b"".join(bytes(view[y * stride: y * stride + 3 * w]) for y in range(h))
        else:                                   # có kênh alpha/đệm: bỏ byte thứ tư của mỗi điểm ảnh
            rgb = b"".join(bytes(view[y * stride + x * channels: y * stride + x * channels + 3])
                           for y in range(h) for x in range(w))
    finally:
        bitmap.close()
    return encode_png(w, h, rgb), scale, height


def run_tesseract(png: bytes, cfg: OcrConfig) -> str:
    """Chạy Tesseract trên một ảnh PNG, trả TSV. Không shell; môi trường tối giản (một luồng OpenMP để worker
    không chiếm hết CPU). Mọi lỗi thành ``OcrError`` không kèm nội dung ảnh."""
    argv = [*shlex.split(cfg.command), "stdin", "stdout", "-l", cfg.langs, "--psm", "3",
            "--dpi", str(cfg.dpi), "tsv"]
    env = {"OMP_THREAD_LIMIT": "1", "PATH": os.environ.get("PATH", "/usr/bin:/bin")}
    if "TESSDATA_PREFIX" in os.environ:
        env["TESSDATA_PREFIX"] = os.environ["TESSDATA_PREFIX"]
    try:
        proc = subprocess.run(argv, input=png, capture_output=True, timeout=cfg.timeout_s, env=env,  # noqa: S603
                              check=False)
    except FileNotFoundError as exc:
        raise OcrError("không tìm thấy chương trình OCR") from exc
    except subprocess.TimeoutExpired as exc:
        raise OcrError(f"OCR quá {cfg.timeout_s:g} giây") from exc
    if proc.returncode != 0:
        raise OcrError(f"OCR thoát với mã {proc.returncode}")
    if len(proc.stdout) > _MAX_TSV_BYTES:
        raise OcrError("kết quả OCR quá lớn")
    return proc.stdout.decode("utf-8", errors="replace")


def ocr_pages(data: bytes, numbers: Sequence[int], cfg: OcrConfig) -> dict[int, tuple[str, list[Box | None]]]:
    """Chữ và hộp của các trang ``numbers`` (từ 1) qua OCR. Quá ``cfg.max_pages`` trang cần OCR thì ném
    ``OcrError`` (bên gọi ghi ``FAILED``: cần người rà). Khóa PDFium chỉ giữ khi dựng ảnh từng trang;
    Tesseract chạy ngoài khóa."""
    if len(numbers) > cfg.max_pages:
        raise OcrError(f"cần OCR {len(numbers)} trang, quá giới hạn {cfg.max_pages}")
    out: dict[int, tuple[str, list[Box | None]]] = {}
    if not numbers:
        return out
    with pdfcheck._LOCK:
        doc = pdfium.PdfDocument(data)
    try:
        for number in numbers:
            with pdfcheck._LOCK:
                page = doc[number - 1]
                try:
                    png, scale, height = _render_png(page, cfg.dpi)
                finally:
                    page.close()
            words = parse_tsv(run_tesseract(png, cfg))
            out[number] = words_to_page(words, number, height, scale)
    finally:
        with pdfcheck._LOCK:
            doc.close()
    return out
