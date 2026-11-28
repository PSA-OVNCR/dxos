# SPDX-FileCopyrightText: 2026 PSA_OVNCR
# SPDX-License-Identifier: Apache-2.0
"""Kiểm tĩnh trang chủ công khai ``/`` (``deploy/landing``): tệp, CSP, route Caddy và mount compose.

Trang tĩnh không build; CSP chặt nên không được có style hay script nội tuyến. Kiểm sống qua Caddy thật ở
``test_caddy_admin_allowlist_live.py`` (``test_landing_is_served_only_on_the_public_host``).
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PAGE = ROOT / "deploy/landing"
HTML = (PAGE / "index.html").read_text(encoding="utf-8")
CSS = (PAGE / "landing.css").read_text(encoding="utf-8")
JS = (PAGE / "landing.js").read_text(encoding="utf-8")
CADDYFILE = (ROOT / "deploy/caddy/Caddyfile").read_text(encoding="utf-8")
LANDING_CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
               "connect-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")


def _block(text: str, opener: str) -> str:
    """Nội dung trong cặp ngoặc nhọn của khối bắt đầu bằng ``opener`` (``opener`` kết thúc bằng ``{`` hoặc
    ngay trước nó; ``opener`` có thể tự chứa ``{$VAR}``)."""
    start = text.index(opener) + len(opener.rstrip("{ "))
    body = text[text.index("{", start) + 1:]
    depth = 1
    for i, ch in enumerate(body):
        depth += ch == "{"
        depth -= ch == "}"
        if depth == 0:
            return body[:i]
    raise AssertionError(f"khối {opener!r} không đóng")


def _site(host_var: str) -> str:
    return _block(CADDYFILE, "\n{$" + host_var + "} {")


def test_every_file_has_spdx_header():
    # Ghép chuỗi để `reuse lint` không đọc dòng này như thẻ SPDX của chính tệp test.
    for text in (HTML, CSS, JS):
        assert "SPDX-" + "FileCopyrightText: 2026 PSA_OVNCR" in text
        assert "SPDX-" + "License-Identifier: Apache-2.0" in text


def test_page_has_no_inline_style_or_script_for_the_strict_csp():
    assert "<style" not in HTML
    assert not re.search(r"\sstyle=", HTML)
    assert not re.search(r"\son[a-z]+=", HTML)                       # không trình xử lý sự kiện nội tuyến
    scripts = re.findall(r"<script\b[^>]*>(.*?)</script>", HTML, flags=re.S)
    assert scripts and all(body.strip() == "" for body in scripts)
    assert re.search(r'<script src="/landing\.js" defer>', HTML)
    assert '<link rel="stylesheet" href="/landing.css">' in HTML


def test_page_loads_nothing_from_other_origins():
    # Chỉ liên kết (thẻ <a>) được trỏ ra ngoài; tài nguyên tải về phải cùng origin hoặc data:.
    for attr in re.findall(r'<(?:link|script|img|source)\b[^>]*\b(?:href|src)="([^"]+)"', HTML):
        assert attr.startswith(("/", "data:")), attr
    assert "@import" not in CSS and "url(http" not in CSS
    assert re.findall(r'fetch\("([^"]+)"', JS) == ["/verify/v1/sth/latest"]
    assert "innerHTML" not in JS                                     # giá trị từ API chỉ gán bằng textContent


def test_page_links_to_every_app_and_marks_demo_data():
    for href in ("/apps/phong-ho-so/", "/apps/chung-nhan/", "/apps/verify/", "/apps/verify-lite/"):
        assert f'href="{href}"' in HTML, href
    assert "toàn bộ dữ liệu là hư cấu" in HTML
    assert '<html lang="vi">' in HTML


def test_search_box_opens_the_verify_portal_with_the_seal_id_in_the_fragment():
    # Cổng đối soát đọc mã từ "#": JS chuẩn hóa rồi mở /apps/verify/#<mã>; không JS thì form GET vẫn tới cổng.
    assert re.search(r'<form class="search" id="tim-ma" action="/apps/verify/" method="get"', HTML)
    assert 'id="ma-niem-phong"' in HTML and 'id="tim-ma-loi"' in HTML
    # Nhãn nhìn thấy được, không chỉ dựa vào placeholder.
    assert '<label class="search-label" for="ma-niem-phong">Mã niêm phong</label>' in HTML
    assert "var SEAL_ID = /^[A-Z2-7]{26}$/;" in JS
    assert 'window.location.assign("/apps/verify/#" + id)' in JS
    # Mã ví dụ trong placeholder phải là mã hợp lệ.
    example = re.search(r"ví dụ ([A-Z0-9]+)", HTML).group(1)
    assert re.fullmatch(r"[A-Z2-7]{26}", example), example


def test_css_respects_dark_mode_and_reduced_motion():
    assert "@media (prefers-color-scheme: dark)" in CSS
    assert "@media (prefers-reduced-motion: reduce)" in CSS
    assert ":focus-visible" in CSS


def test_caddy_serves_landing_only_on_the_public_host_with_its_own_csp():
    public, admin = _site("DXOS_DOMAIN"), _site("DXOS_ADMIN_HOST")
    assert "@landing path / /index.html /landing.css /landing.js" in public
    landing = _block(public, "handle @landing")
    assert "root * /srv/landing" in landing and "file_server" in landing
    assert f'Content-Security-Policy "{LANDING_CSP}"' in landing
    assert "X-Content-Type-Options nosniff" in landing and "Referrer-Policy no-referrer" in landing
    assert "/srv/landing" not in admin and "@landing" not in admin


def test_compose_mounts_the_landing_directory_read_only():
    compose = (ROOT / "deploy/compose.yaml").read_text(encoding="utf-8")
    assert "- ./landing:/srv/landing:ro" in compose
