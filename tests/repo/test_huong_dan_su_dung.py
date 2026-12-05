# SPDX-FileCopyrightText: 2026 PSA_OVNCR
# SPDX-License-Identifier: Apache-2.0
"""Hướng dẫn sử dụng cho người dùng cuối (``docs/huong-dan-su-dung.md``): có trang, README và trang mục lục
trỏ tới, nói đủ ba ứng dụng và cổng đối soát, đúng câu pháp lý thống nhất, không ghi mật khẩu."""

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
GUIDE = "docs/huong-dan-su-dung.md"
SPEC = "docs/superpowers/specs/2026-10-20-dxos-trust-core-design.md"
DEMO = "https://dxos.v1.ovncr.vn/"
FORBIDDEN = ("sẵn sàng để được chứng nhận", "có giá trị pháp lý", "tuân thủ Nghị định 30")


def _doc(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def _unified_sentence() -> str:
    spec = _doc(SPEC)
    after = spec.split("### 25.1.", 1)[1].split("**Câu thống nhất**", 1)[1]
    return [ln for ln in after.splitlines() if ln.startswith("> ")][0][2:].strip()


def test_guide_exists_with_spdx_header():
    text = _doc(GUIDE)
    # tách chuỗi để reuse lint không đọc nhầm dòng này là khai báo giấy phép
    assert "SPDX-" + "License-Identifier: Apache-2.0" in text.splitlines()[2]
    assert "# Hướng dẫn sử dụng" in text


@pytest.mark.parametrize("rel,link", [("README.md", GUIDE), ("README_EN.md", GUIDE),
                                      ("docs/index.md", "huong-dan-su-dung.md")])
def test_readmes_and_docs_index_link_to_the_guide(rel, link):
    assert f"]({link})" in _doc(rel), rel


def test_guide_covers_every_app_and_the_verify_portal():
    text = _doc(GUIDE)
    assert DEMO in text
    for app in sorted(p.name for p in (ROOT / "apps").iterdir() if (p / "manifest.yaml").is_file()):
        assert f"/apps/{app}/" in text, app
    assert "Cổng đối soát" in text


def test_guide_names_the_buttons_of_the_current_ui():
    # Nhãn phải có thật trong giao diện; "Sign In" là nút cũ của trang đăng nhập tiếng Anh
    # (nay đã là tiếng Việt).
    text = _doc(GUIDE)
    for label in ("Trình lãnh đạo", "Đồng ý vào sổ", "Duyệt theo lô", "Xác nhận đã rà dữ liệu cá nhân",
                  "Thu hồi niêm phong", "Đối chiếu tệp"):
        assert label in text, label
    assert "Sign In" not in text


def test_guide_has_the_unified_legal_sentence_and_no_forbidden_phrase():
    text = _doc(GUIDE)
    assert _unified_sentence() in text
    low = text.lower()
    for phrase in FORBIDDEN:
        assert phrase.lower() not in low, phrase


def test_guide_never_writes_a_password():
    # Repo công khai: chỉ ghi tên tài khoản demo, mật khẩu đội gửi riêng.
    for line in _doc(GUIDE).splitlines():
        assert not re.search(r"mật khẩu\s*[:=]\s*\S|password\s*[:=]\s*\S", line, re.I), line
