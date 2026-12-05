# SPDX-FileCopyrightText: 2026 PSA_OVNCR
# SPDX-License-Identifier: Apache-2.0
"""Hướng dẫn có ảnh (``docs/huong-dan/``): trang HTML tĩnh, ảnh chụp đánh chữ cái A, B, C...

Kiểm tra: ảnh được dùng đều có mặt và ngược lại, ô chữ cái trên ảnh khớp luật CSS, khung ảnh đúng tỉ lệ
ảnh thật (ô đặt theo %), nhãn nút và câu báo lỗi có thật trong giao diện, không còn các câu đã cũ ở bản
1.0.0, không ghi mật khẩu, và có lối vào từ tài liệu."""

import html as htmllib
import re
import struct
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
DIR = ROOT / "docs/huong-dan"
UI_ROOTS = ("apps", "sdk/js/src", "verify-portal", "deploy/landing", "admin-ui/src", "deploy/keycloak")
UI_EXT = {".vue", ".ts", ".js", ".html", ".json", ".yaml"}
NOT_OURS = {"Lưu thành PDF"}  # nhãn của Word / hộp in trình duyệt, không phải của DX-OS
# Các câu đúng ở ảnh chụp ngày 04/12/2026 nhưng đã sai ở 1.0.0.
OUTDATED = (
    "Sign In",                                     # trang đăng nhập nay là tiếng Việt
    "đang hiện tiếng Anh",
    "Văn thư hoặc giám đốc chưa xác nhận",         # câu báo chưa rà dữ liệu cá nhân đã đổi
    "bấm không có phản ứng",                       # nút tải tệp của App C đã chạy
    "không hiện lại các ô",                        # hồ sơ App C bị trả lại nay sửa được
    "chưa bấm thử trên bản demo",
    "lúc không có việc chờ",
)


def _page() -> str:
    return (DIR / "index.html").read_text(encoding="utf-8")


def _text(fragment: str) -> str:
    return htmllib.unescape(re.sub(r"<[^>]+>", "", fragment)).strip()


def _ui_source() -> str:
    parts = []
    for root in UI_ROOTS:
        for p in (ROOT / root).rglob("*"):
            if (p.suffix in UI_EXT and p.is_file() and "node_modules" not in p.parts and "dist" not in p.parts
                    and "test" not in p.parts and "tests" not in p.parts):
                parts.append(p.read_text(encoding="utf-8", errors="replace"))
    return "\n".join(parts)


def _webp_size(path: Path) -> tuple[int, int]:
    b = path.read_bytes()[:30]
    assert b[:4] == b"RIFF" and b[8:12] == b"WEBP", path.name
    kind = b[12:16]
    if kind == b"VP8X":
        return 1 + int.from_bytes(b[24:27], "little"), 1 + int.from_bytes(b[27:30], "little")
    if kind == b"VP8L":
        bits = int.from_bytes(b[21:25], "little")
        return 1 + (bits & 0x3FFF), 1 + ((bits >> 14) & 0x3FFF)
    assert kind == b"VP8 ", path.name
    w, h = struct.unpack("<HH", b[26:30])
    return w & 0x3FFF, h & 0x3FFF


def _figures() -> list[tuple[str, int, int, int]]:
    """(tên ảnh, rộng, cao trong thẻ img, số ô chữ cái) của từng hình."""
    rx = re.compile(r'<a class="anh a-([a-z0-9-]+)" href="anh/\1\.webp"[^>]*>'
                    r'<img src="anh/\1\.webp" width="(\d+)" height="(\d+)"[^>]*>'
                    r'((?:<i><b>[A-Z]</b></i>)*)</a>')
    return [(m[1], int(m[2]), int(m[3]), m[4].count("<i>")) for m in rx.finditer(_page())]


@pytest.mark.parametrize("name", ["index.html", "huong-dan.css", "huong-dan.js"])
def test_files_carry_an_spdx_header(name):
    head = (DIR / name).read_text(encoding="utf-8")[:400]
    # tách chuỗi để reuse lint không đọc nhầm dòng này là khai báo giấy phép
    assert "SPDX-" + "License-Identifier: Apache-2.0" in head, name


def test_every_image_used_exists_and_every_image_is_used():
    page = _page()
    used = set(re.findall(r'(?:src|href)="anh/([^"]+)"', page))
    present = {p.name for p in (DIR / "anh").iterdir()}
    assert used, "trang không có ảnh nào"
    assert used - present == set(), "ảnh được dùng nhưng không có tệp"
    assert present - used == set(), "tệp ảnh thừa, không trang nào dùng"


def test_every_figure_has_one_css_box_per_letter():
    css = (DIR / "huong-dan.css").read_text(encoding="utf-8")
    figs = _figures()
    assert len(figs) == _page().count('class="anh a-'), "có hình không đọc được"
    for name, _w, _h, marks in figs:
        rules = re.findall(rf"^\.a-{re.escape(name)} i:nth-of-type\((\d+)\)", css, re.M)
        assert sorted(map(int, rules)) == list(range(1, marks + 1)), name


def test_figure_size_matches_the_real_image_ratio():
    # Ô chữ cái đặt theo % của khung: khung lệch tỉ lệ ảnh thì ô lệch khỏi nút.
    for name, w, h, _ in _figures():
        iw, ih = _webp_size(DIR / "anh" / f"{name}.webp")
        assert abs(w / h - iw / ih) / (iw / ih) < 0.015, (name, (w, h), (iw, ih))


def test_button_labels_exist_in_the_ui():
    src = _ui_source()
    labels = {_text(m) for m in re.findall(r'<b class="ui">(.*?)</b>', _page())}
    missing = sorted(lab for lab in labels - NOT_OURS if lab not in src)
    assert missing == []


def test_error_messages_in_the_table_exist_in_the_ui():
    src = _ui_source()
    table = _page().split('id="tc-loi"', 1)[1].split("</table>", 1)[0]
    rows = [_text(c) for c in re.findall(r'<tr><td data-c="[^"]*">(.*?)</td>', table)]
    assert len(rows) > 10
    for msg in rows:
        if msg.startswith("Thông báo có câu"):
            continue
        core = msg.strip("… .")
        # "… tạm thời không sẵn sàng, hãy thử lại…" là một họ câu, trong mã ghép từ hai mảnh: kiểm từng mảnh
        parts = core.split(", ") if msg.startswith("…") else [core]
        for part in parts:
            assert part in src, msg


def test_no_sentence_left_from_the_old_ui():
    page = _page()
    for phrase in OUTDATED:
        assert phrase not in page, phrase


def test_never_writes_a_password():
    for line in _page().splitlines():
        assert not re.search(r"mật khẩu\s*[:=]\s*\S|password\s*[:=]\s*\S", line, re.I), line


def test_sample_csv_has_the_columns_the_import_expects():
    first = (DIR / "mau-chung-nhan.csv").read_text(encoding="utf-8-sig").splitlines()[0]
    assert first == "Họ và tên,Sự kiện,Ngày cấp,Email"


@pytest.mark.parametrize("rel,link", [("docs/huong-dan-su-dung.md", "huong-dan/index.html"),
                                      ("docs/index.md", "huong-dan/index.html")])
def test_docs_link_to_the_illustrated_guide(rel, link):
    assert f"]({link})" in (ROOT / rel).read_text(encoding="utf-8"), rel
