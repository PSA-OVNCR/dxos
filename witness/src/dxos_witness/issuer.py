# SPDX-FileCopyrightText: 2026 PSA_OVNCR
# SPDX-License-Identifier: Apache-2.0
"""Tệp công bố khóa ``dxos-issuer/1`` (``docs/cong-bo-khoa.md``): tổ chức đặt ở tên miền chính thức của mình
(``https://<tên miền>/.well-known/dxos-issuer.json``) danh sách khóa niêm phong mà nó dùng, như DKIM.

Tên tổ chức trong tuyên bố khóa là do máy chủ tự khai: ai dựng một DX-OS khác cũng khai được "Công ty TNHH Sao
Mai". Tệp này nối khóa với tên miền mà người nhận đã biết là của tổ chức. Người kiểm **tự chọn** tên miền
(``--issuer-domain``), không lấy tên miền do máy chủ niêm phong báo.

Kiểm (``check_issuer``), bước đầu tiên sai → ``ok=False``:

1. ``format == "dxos-issuer/1"`` → ``ISSUER_FORMAT``.
2. ``domain`` trong tệp bằng tên miền người kiểm chọn → ``ISSUER_DOMAIN``.
3. ``seal_keys`` có mục ``{"version": <n>, "public_key": <b64>}`` trùng phiên bản và khóa ``seal-key`` của
   gói (đã kiểm bằng ``verify_bundle``) → ``ISSUER_KEY_NOT_LISTED``.

``servers`` (origin các máy chủ DX-OS của tổ chức) chỉ để ghi chú. Bản JS ở ``sdk/js/src/proof/issuer.ts``.
"""

import json
import re
from dataclasses import dataclass
from typing import Any

import httpx

ISSUER_FORMAT = "dxos-issuer/1"
WELL_KNOWN = "/.well-known/dxos-issuer.json"
MAX_BYTES = 64 * 1024
_LABEL = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
_DOMAIN = re.compile(rf"{_LABEL}(?:\.{_LABEL})+")


class IssuerError(Exception):
    """Không đọc được tệp công bố khóa (mạng, HTTP, quá lớn, không phải JSON)."""


@dataclass(frozen=True)
class IssuerResult:
    ok: bool
    code: str | None
    detail: str
    name: str | None = None


def normalize_domain(domain: str) -> str:
    d = domain.strip().lower().rstrip(".")
    if len(d) > 253 or not _DOMAIN.fullmatch(d):
        raise ValueError(f"không phải tên miền (không có https://, không có đường dẫn): {domain!r}")
    return d


def issuer_url(domain: str) -> str:
    return f"https://{normalize_domain(domain)}{WELL_KNOWN}"


def check_issuer(doc: Any, *, domain: str, seal_key_version: Any, seal_public_key: Any) -> IssuerResult:
    d = normalize_domain(domain)
    if not isinstance(doc, dict) or doc.get("format") != ISSUER_FORMAT:
        return IssuerResult(False, "ISSUER_FORMAT", f"ISSUER_FORMAT: tệp không phải {ISSUER_FORMAT}")
    if not isinstance(doc.get("domain"), str) or doc["domain"].strip().lower().rstrip(".") != d:
        return IssuerResult(
            False, "ISSUER_DOMAIN", f"ISSUER_DOMAIN: tệp ghi tên miền {doc.get('domain')!r}, không phải {d}"
        )
    name = doc.get("name") if isinstance(doc.get("name"), str) else None
    keys = doc.get("seal_keys")
    listed = isinstance(keys, list) and any(
        isinstance(k, dict)
        and type(k.get("version")) is int
        and k.get("version") == seal_key_version
        and isinstance(k.get("public_key"), str)
        and k.get("public_key") == seal_public_key
        for k in keys
    )
    if not listed:
        return IssuerResult(
            False,
            "ISSUER_KEY_NOT_LISTED",
            f"ISSUER_KEY_NOT_LISTED: {d} không công bố seal-key v{seal_key_version} của gói",
            name,
        )
    return IssuerResult(True, None, f"OK: {d} công bố seal-key v{seal_key_version}", name)


def _no_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict:
    out: dict = {}
    for k, v in pairs:
        if k in out:
            raise ValueError(f"khóa JSON trùng: {k!r}")
        out[k] = v
    return out


def parse_issuer(raw: bytes) -> Any:
    if len(raw) > MAX_BYTES:
        raise IssuerError(f"tệp công bố khóa lớn hơn {MAX_BYTES} byte")
    try:
        return json.loads(raw.decode("utf-8"), object_pairs_hook=_no_duplicate_keys)
    except (UnicodeDecodeError, ValueError, RecursionError) as exc:
        raise IssuerError(f"tệp công bố khóa không phải JSON: {exc}") from exc


def fetch_issuer(domain: str, *, client: httpx.Client | None = None, timeout_s: float = 10.0) -> Any:
    """Tải ``https://<tên miền>/.well-known/dxos-issuer.json``, không theo chuyển hướng."""
    url = issuer_url(domain)
    own = client is None
    c = client or httpx.Client(timeout=timeout_s, follow_redirects=False)
    try:
        with c.stream("GET", url) as r:
            if r.status_code != 200:
                raise IssuerError(f"{url}: HTTP {r.status_code}")
            raw = b""
            for chunk in r.iter_bytes():
                raw += chunk
                if len(raw) > MAX_BYTES:
                    raise IssuerError(f"tệp công bố khóa lớn hơn {MAX_BYTES} byte")
    except httpx.HTTPError as exc:
        raise IssuerError(f"{url}: {type(exc).__name__}") from exc
    finally:
        if own:
            c.close()
    return parse_issuer(raw)


def build_issuer_file(
    keys: dict, *, domain: str, name: str, servers: list[str], anchor_repo: str | None = None
) -> dict:
    """Nội dung tệp công bố khóa từ phản hồi ``GET /verify/v1/keys`` của máy chủ DX-OS của tổ chức."""
    seal = keys.get("seal-key") if isinstance(keys, dict) else None
    if not isinstance(seal, dict) or not seal:
        raise ValueError("phản hồi /verify/v1/keys không có seal-key")
    return {
        "format": ISSUER_FORMAT,
        "name": name,
        "domain": normalize_domain(domain),
        "servers": [s.rstrip("/") for s in servers],
        "anchor_repo": anchor_repo,
        "seal_keys": [
            {"version": int(v), "public_key": pk} for v, pk in sorted(seal.items(), key=lambda x: int(x[0]))
        ],
    }
