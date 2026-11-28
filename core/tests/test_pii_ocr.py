# SPDX-FileCopyrightText: 2026 PSA_OVNCR
# SPDX-License-Identifier: Apache-2.0
"""OCR cho PDF scan (``docs/ocr.md``): đọc TSV, đổi toạ độ, ghép chữ, fail-closed, Tesseract thật nếu có."""

import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from dxos_core.objects.pdfcheck import check_pdf
from dxos_core.pii import job
from dxos_core.pii.detect import DETECTABLE, Box, detect_text
from dxos_core.pii.ocr import OcrConfig, OcrError, Word, ocr_pages, parse_tsv, run_tesseract, words_to_page
from helpers.files import fixture
from helpers.make_pii_pdf import build_scanned_pii_pdf

FAKE = Path(__file__).resolve().parent / "helpers" / "fake_tesseract.py"
HEADER = "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\theight\tconf\ttext"


def fake(*flags: str, **kw) -> OcrConfig:
    return OcrConfig(langs="vie+eng", command=" ".join([sys.executable, str(FAKE), *flags]), **kw)


def _has_tesseract_vie() -> bool:
    exe = shutil.which("tesseract")
    if exe is None:
        return False
    out = subprocess.run([exe, "--list-langs"], capture_output=True, text=True, check=False)
    return "vie" in out.stdout.split()


# ---------------------------------------------------------------- TSV và toạ độ
def test_parse_tsv_keeps_only_words_with_text():
    tsv = "\n".join([HEADER, "1\t1\t0\t0\t0\t0\t0\t0\t100\t100\t-1\t",
                     "4\t1\t1\t1\t1\t0\t10\t10\t50\t10\t-1\t",
                     "5\t1\t1\t1\t1\t1\t10\t10\t20\t10\t91\tCCCD:",
                     "5\t1\t1\t1\t1\t2\t40\t10\t0\t10\t91\tbỏ",          # rộng 0: bỏ
                     "5\t1\t1\t1\t1\t3\t40\t10\t20\t10\t91\t   ",          # rỗng: bỏ
                     "5\t1\t1\t1\t2\t1\t10\t30\t20\t10\t88\tSố"])
    words = parse_tsv(tsv)
    assert [w.text for w in words] == ["CCCD:", "Số"]
    assert words[1] == Word(1, 1, 2, 10, 30, 20, 10, "Số")


@pytest.mark.parametrize("tsv", ["", "không phải tsv", HEADER + "\n5\t1\t1",
                                 HEADER + "\n5\t1\tx\t1\t1\t1\t1\t1\t1\t1\t1\ta"])
def test_parse_tsv_rejects_malformed_output(tsv):
    with pytest.raises(OcrError):
        parse_tsv(tsv)


def test_words_to_page_converts_pixels_to_points_bottom_left_and_joins_lines():
    scale = 300 / 72
    words = [Word(1, 1, 1, 0, 0, 300, 50, "ab"), Word(1, 1, 1, 400, 0, 100, 50, "c"),
             Word(1, 1, 2, 0, 100, 100, 50, "d")]
    text, boxes = words_to_page(words, 3, 792.0, scale)
    assert text == "ab c\nd"
    assert len(text) == len(boxes)
    assert boxes[2] is None and boxes[4] is None
    a, b = boxes[0], boxes[1]
    assert a == Box(3, 0.0, pytest.approx(792 - 50 / scale), pytest.approx(150 / scale), 792.0)
    assert b.left == pytest.approx(a.right) and b.right == pytest.approx(300 / scale)
    d = boxes[5]
    assert d.top == pytest.approx(792 - 100 / scale) and d.bottom == pytest.approx(792 - 150 / scale)


def test_detector_finds_a_number_in_ocr_text():
    words = [Word(1, 1, 1, 200, 400, 150, 40, "CCCD:"), Word(1, 1, 1, 370, 400, 360, 40, "079203012345")]
    text, boxes = words_to_page(words, 1, 792.0, 300 / 72)
    (finding,) = detect_text(text, boxes, DETECTABLE)
    assert finding.type == "CCCD" and finding.page == 1
    box = finding.boxes[0]
    assert box.left == pytest.approx(370 * 72 / 300) and box.right == pytest.approx(730 * 72 / 300)


# ---------------------------------------------------------------- chạy chương trình OCR
def test_run_tesseract_feeds_png_on_stdin_and_reads_tsv():
    png = b"\x89PNG\r\n\x1a\n" + b"x" * 10
    words = parse_tsv(run_tesseract(png, fake()))
    assert [w.text for w in words] == ["CCCD:", "079203012345", "(hu", "cau)"]


@pytest.mark.parametrize("cfg", [
    OcrConfig(langs="vie", command="/khong/ton/tai/tesseract"),
    fake("--fail"),
    fake("--sleep", "5", timeout_s=0.5),
])
def test_run_tesseract_failures_raise_ocr_error_without_content(cfg):
    with pytest.raises(OcrError) as exc:
        run_tesseract(b"\x89PNG\r\n\x1a\n", cfg)
    assert "079203012345" not in str(exc.value)


def test_ocr_pages_refuses_more_pages_than_allowed():
    with pytest.raises(OcrError):
        ocr_pages(fixture("scanned-pii.pdf"), [1, 2], fake(max_pages=1))


# ---------------------------------------------------------------- _scan: bật, tắt, fail-closed
def test_scanned_fixture_has_no_text_layer_and_is_accepted_only_with_ocr():
    data = fixture("scanned-pii.pdf")
    assert data == build_scanned_pii_pdf() or data.startswith(b"%PDF-")   # tái lập phụ thuộc bản PDFium
    assert check_pdf(data, 10**8).reason == "NO_TEXT_LAYER"
    assert check_pdf(data, 10**8, allow_image_only=True).ok is True
    assert check_pdf(fixture("clean-text.pdf"), 10**8, allow_image_only=True).ok is True


def test_scan_without_ocr_keeps_the_old_behaviour():
    status, findings, used = job._scan(fixture("scanned-pii.pdf"))
    assert (status, findings, used) == ("DONE", [], False)


def test_scan_with_ocr_runs_it_only_on_pages_without_text(monkeypatch):
    seen = []
    real = job.ocr_pages

    def spy(data, numbers, cfg):
        seen.append(list(numbers))
        return real(data, numbers, cfg)

    monkeypatch.setattr(job, "ocr_pages", spy)
    status, findings, used = job._scan(fixture("scanned-pii.pdf"), DETECTABLE, fake())
    assert status == "DONE" and used is True and seen == [[1, 2]]
    assert sorted((f.type, f.page) for f in findings) == [("CCCD", 1), ("CCCD", 2)]
    status, findings, used = job._scan(fixture("pii-fictional.pdf"), DETECTABLE, fake())
    assert used is False and seen == [[1, 2]]                    # có lớp chữ: không gọi OCR
    assert sorted(f.type for f in findings) == ["BANK_ACCOUNT", "CCCD", "PHONE"]


@pytest.mark.parametrize("cfg", [fake("--fail"), fake(max_pages=1),
                                 OcrConfig(langs="vie", command="/khong/ton/tai/tesseract")])
def test_scan_fails_closed_when_ocr_fails(cfg):
    assert job._scan(fixture("scanned-pii.pdf"), DETECTABLE, cfg) == ("FAILED", [], True)


def test_scan_with_ocr_that_reads_nothing_is_done_with_no_findings():
    assert job._scan(fixture("scanned-pii.pdf"), DETECTABLE, fake("--empty")) == ("DONE", [], True)


def test_ocr_config_from_settings(make_settings, monkeypatch):
    assert job.ocr_config(make_settings()) is None
    monkeypatch.setenv("DXOS_OCR_LANGS", "vie+eng")
    monkeypatch.setenv("DXOS_OCR_MAX_PAGES", "7")
    cfg = job.ocr_config(make_settings())
    assert cfg == OcrConfig(langs="vie+eng", command="tesseract", dpi=300, max_pages=7, timeout_s=120.0)


# ---------------------------------------------------------------- Tesseract thật (chỉ khi máy có)
@pytest.mark.skipif(not _has_tesseract_vie(), reason="cần tesseract và dữ liệu tiếng Việt (tesseract-ocr-vie)"
                    )
def test_real_tesseract_finds_the_same_numbers_where_the_text_layer_has_them():
    status, ocr_findings, used = job._scan(fixture("scanned-pii.pdf"), DETECTABLE, OcrConfig(langs="vie+eng"))
    _, text_findings, _ = job._scan(fixture("pii-fictional.pdf"))
    assert status == "DONE" and used is True
    assert sorted((f.type, f.page) for f in ocr_findings) == sorted((f.type, f.page) for f in text_findings)
    by_key = {(f.type, f.page): f.boxes[0] for f in text_findings}
    for f in ocr_findings:
        want, got = by_key[(f.type, f.page)], f.boxes[0]
        pairs = ((got.left, want.left), (got.right, want.right), (got.bottom, want.bottom),
                 (got.top, want.top))
        for a, b in pairs:
            assert abs(a - b) < 4, (f.type, got, want)     # lệch dưới 4 point; bản che nở thêm 2 point
