# SPDX-FileCopyrightText: 2026 PSA_OVNCR
# SPDX-License-Identifier: Apache-2.0
"""PDF scan qua cả luồng khi bật OCR (``docs/ocr.md``): kiểm dịch nhận tệp, dò bằng OCR, dựng bản che,
khóa bản gốc; OCR lỗi thì ``FAILED`` (cần người rà, bản gốc vẫn khóa). Tesseract thay bằng
``fake_tesseract.py`` (in một dòng có số CCCD hư cấu ở mỗi trang); Tesseract thật kiểm ở
``core/tests/test_pii_ocr.py``."""

import hashlib
import sys
from pathlib import Path

import pypdfium2 as pdfium
import pytest
from dxos_core import worker
from dxos_core.db.pool import create_pool
from dxos_core.jobs.context import WorkerContext
from dxos_core.objects.storage import ObjectStore
from dxos_core.registry.store import save_manifest
from dxos_core.registry.validator import validate_manifest
from dxos_core.settings import read_secret
from helpers.api import running_api, tok
from helpers.files import fixture
from helpers.manifests import load

pytestmark = pytest.mark.integration

URL = "/api/v1/apps/test-app/collections/item/records"
MEMBER = tok("member1", "app:test-app:member")
REVIEWER = tok("rev1", "app:test-app:reviewer")
FAKE = Path(__file__).resolve().parents[1] / "helpers" / "fake_tesseract.py"


async def _install(conn) -> None:
    raw = load("test-app")
    raw["policies"]["pii"]["document_detect"] = ["CCCD", "PHONE", "BANK_ACCOUNT"]
    await save_manifest(conn, validate_manifest(raw), raw, "ACTIVE", "seed")


def _settings(base, *flags: str, langs: str = "vie+eng"):
    command = " ".join([sys.executable, str(FAKE), *flags])
    return base.model_copy(update={"ocr_langs": langs, "ocr_command": command})


async def _env(settings, core_dsn):
    pool = await create_pool(core_dsn)
    ctx = WorkerContext(pool=pool, store=ObjectStore(settings), settings=settings,
                        hmac_key=read_secret(settings.actor_hmac_key_file).encode())
    return pool, ctx


async def _upload_and_run(api, ctx, data: bytes) -> tuple[str, str]:
    r = await api.post(URL, json={"title": "Bản scan"}, headers=MEMBER)
    assert r.status_code == 201, r.text
    rid = r.json()["id"]
    r = await api.post(f"{URL}/{rid}/attachments", files={"file": ("scan.pdf", data, "application/pdf")},
                       headers=MEMBER)
    assert r.status_code == 202, r.text
    for _ in range(10):
        if not await worker.run_once(ctx):
            break
    return rid, hashlib.sha256(data).hexdigest()


async def _items(api, rid: str) -> list[dict]:
    r = await api.get(f"{URL}/{rid}/attachments", headers=REVIEWER)
    assert r.status_code == 200, r.text
    return r.json()["items"]


@pytest.mark.parametrize("ocr_on", [True, False])
async def test_scanned_pdf_is_rejected_without_ocr_and_detected_with_it(
        s3_settings, core_conn, core_dsn, test_jwks, ocr_on):
    await _install(core_conn)
    settings = _settings(s3_settings) if ocr_on else s3_settings
    pool, ctx = await _env(settings, core_dsn)
    try:
        async with running_api(settings) as api:
            rid, sha = await _upload_and_run(api, ctx, fixture("scanned-pii.pdf"))
            (item,) = await _items(api, rid)
            if not ocr_on:
                assert (item["status"], item["reason"]) == ("REJECTED", "NO_TEXT_LAYER")
                return
            assert item["status"] == "CLEAN"
            assert item["pii"] == {"status": "DONE", "findings": 2, "counts": {"CCCD": 2},
                                   "redacted": True, "ocr": True}
            row = await core_conn.fetchrow(
                "SELECT status, findings, detector FROM pii_scans WHERE sha256=$1", sha)
            assert tuple(row) == ("DONE", 2, "dxos-pii/1+ocr")
            # bản gốc khóa với người không có reveal_pii; bản che tải được và vẫn là ảnh
            orig = await api.get(f"/api/v1/objects/{sha}?variant=original", headers=MEMBER)
            assert orig.status_code == 404
            red = await api.get(f"/api/v1/objects/{sha}?variant=redacted", headers=MEMBER)
            assert red.status_code == 200 and red.content.startswith(b"%PDF-")
            doc = pdfium.PdfDocument(red.content)
            try:
                assert len(doc) == 2
            finally:
                doc.close()
            assert await core_conn.fetchval(
                "SELECT count(*) FROM ledger_entries WHERE type='pii.detected' AND subject=$1", sha) == 1
    finally:
        await pool.close()


async def test_ocr_failure_is_failed_scan_and_original_stays_locked(
        s3_settings, core_conn, core_dsn, test_jwks):
    await _install(core_conn)
    settings = _settings(s3_settings, "--fail")
    pool, ctx = await _env(settings, core_dsn)
    try:
        async with running_api(settings) as api:
            rid, sha = await _upload_and_run(api, ctx, fixture("scanned-pii.pdf"))
            (item,) = await _items(api, rid)
            assert item["status"] == "CLEAN"
            assert item["pii"] == {"status": "FAILED", "findings": 0, "counts": {}, "redacted": False,
                                   "ocr": True}
            orig = await api.get(f"/api/v1/objects/{sha}?variant=original", headers=MEMBER)
            assert orig.status_code == 404
            assert await core_conn.fetchval(
                "SELECT count(*) FROM ledger_entries WHERE type='pii.detected' AND subject=$1", sha) == 0
    finally:
        await pool.close()


async def test_text_pdf_with_ocr_on_does_not_mark_ocr(s3_settings, core_conn, core_dsn, test_jwks):
    await _install(core_conn)
    settings = _settings(s3_settings, "--fail")            # OCR hỏng nhưng không được gọi: tệp có lớp chữ
    pool, ctx = await _env(settings, core_dsn)
    try:
        async with running_api(settings) as api:
            rid, sha = await _upload_and_run(api, ctx, fixture("pii-fictional.pdf"))
            (item,) = await _items(api, rid)
            assert item["pii"]["status"] == "DONE" and "ocr" not in item["pii"]
            detector = await core_conn.fetchval("SELECT detector FROM pii_scans WHERE sha256=$1", sha)
            assert detector == "dxos-pii/1"
    finally:
        await pool.close()
