# SPDX-FileCopyrightText: 2026 PSA_OVNCR
# SPDX-License-Identifier: Apache-2.0
"""Route tệp: tải lên vào staging, xem trạng thái kiểm dịch, tải tệp sạch (Plan 01 Task 14).

- Không có route nào đọc staging hay quarantine (AT-04).
- Chỉ trả tệp ``CLEAN`` khi người gọi được ``read`` một bản ghi tham chiếu tới nó (F1).
"""

import asyncio
import logging
import re
import uuid

import asyncpg
from botocore.exceptions import BotoCoreError, ClientError
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, Response
from starlette.datastructures import UploadFile

from dxos_core.errors import ProblemError
from dxos_core.identity.deps import require_principal
from dxos_core.identity.jwt import Principal
from dxos_core.ledger.log import append
from dxos_core.objects.ingest import list_uploads, register_upload, upload_status
from dxos_core.objects.storage import IntegrityError
from dxos_core.pii.job import detectable, ocr_config
from dxos_core.pii.masked_text import masked_text
from dxos_core.policy import pdp
from dxos_core.policy.pdp import decide
from dxos_core.records import agent_drafts, service
from dxos_core.records.router import ctx_dep
from dxos_core.registry.store import get_active

log = logging.getLogger("dxos_core.objects.router")
router = APIRouter(tags=["objects"])
_SHA = re.compile(r"^[0-9a-f]{64}$")
_FORM_OVERHEAD = 64 * 1024
VARIANTS = ("original", "redacted")


def _too_large(limit: int) -> ProblemError:
    return ProblemError(413, "payload-too-large", "Payload Too Large", f"attachment limit is {limit} bytes")


def _not_open() -> ProblemError:
    return ProblemError(409, "record-not-open", "Record is not open for attachments",
                        "record is in a running workflow or sealed")


def _drop_staging_quietly(store, upload_id: uuid.UUID) -> None:
    """Xóa bản staging của upload bị từ chối; lỗi ở đây chỉ để lại rác trong bucket staging."""
    try:
        store.delete_staging(upload_id)
    except Exception:  # noqa: BLE001
        log.warning("không xóa được staging %s của upload bị từ chối", upload_id)


def _put_staging(store, upload_id: uuid.UUID, data: bytes) -> None:
    try:
        store.put_staging(upload_id, data)
    except ClientError as exc:                   # bucket chưa có (worker chưa khởi động lần nào)
        if exc.response.get("Error", {}).get("Code") != "NoSuchBucket":
            raise
        store.ensure_buckets()
        store.put_staging(upload_id, data)


@router.post("/api/v1/apps/{app}/collections/{col}/records/{rid}/attachments", status_code=202)
async def upload_attachment(app: str, col: str, rid: str, request: Request,
                            p: Principal = Depends(require_principal)) -> JSONResponse:  # noqa: B008
    """Kiểm quyền (giữ kết nối DB thật ngắn) → nhận thân request → ghi staging → ghi upload (kết nối mới).

    Không giữ kết nối DB trong lúc client gửi tệp: 10 upload chậm không được làm cạn pool.
    """
    pool, hmac_key, settings = request.app.state.pool, request.app.state.hmac_key, request.app.state.settings
    async with pool.acquire() as conn:
        ctx = service.Ctx(conn=conn, principal=p, hmac_key=hmac_key, timezone=settings.timezone)
        m, spec = await service.load_target(ctx, app, col)
        row = await service.fetch_record(ctx, m, col, rid)
        await service.enforce_or_problem(ctx, "update", m, col, row["owner_sub"], str(row["id"]))
        if row["seal_state"] != "NONE":
            raise ProblemError(409, "record-sealed", "Record is sealed")
        if row["wf_state"] == "running":
            raise _not_open()
    limit = (spec.attachments.max_mb if spec.attachments else settings.max_upload_mb_default) * 2**20
    declared = request.headers.get("content-length")
    if declared is None or not declared.isdigit():
        raise ProblemError(411, "length-required", "Length Required",
                           "Content-Length is required for uploads")
    if int(declared) > limit + _FORM_OVERHEAD:
        raise _too_large(limit)
    form = await request.form(max_files=1, max_fields=4)
    try:
        file = form.get("file")
        if not isinstance(file, UploadFile):
            raise ProblemError(400, "bad-request", "Bad Request", "multipart field 'file' is required")
        data = await file.read(limit + 1)
        filename, content_type = file.filename or "", file.content_type
    finally:
        await form.close()
    if len(data) > limit:
        raise _too_large(limit)
    upload_id = uuid.uuid4()
    try:
        await asyncio.to_thread(_put_staging, request.app.state.store, upload_id, data)
    except (ClientError, BotoCoreError) as exc:
        raise ProblemError(503, "storage-unavailable", "Object storage unavailable") from exc
    try:
        async with pool.acquire() as conn:
            await register_upload(conn, upload_id=upload_id, record_id=row["id"], app_id=m.app.id,
                                  filename=filename, size=len(data), declared_type=content_type,
                                  actor_sub=p.sub, hmac_key=hmac_key, is_agent=p.is_agent,
                                  agent_model=agent_drafts.model_from_header(
                                      request.headers.get(agent_drafts.MODEL_HEADER)) if p.is_agent else None)
    except asyncpg.RaiseError as exc:
        # Quy trình bắt đầu (hoặc niêm phong) trong lúc tệp đang tải lên: trigger upload_record_open chặn ở
        # mức DB, để không tệp nào lọt vào sau khi đã duyệt (P2-D4).
        if "record_not_open" not in str(exc):
            raise
        await asyncio.to_thread(_drop_staging_quietly, request.app.state.store, upload_id)
        raise _not_open() from exc
    return JSONResponse({"upload_id": str(upload_id), "status": "STAGING"}, status_code=202)


@router.get("/api/v1/apps/{app}/collections/{col}/records/{rid}/attachments")
async def list_attachments(app: str, col: str, rid: str, ctx: service.Ctx = Depends(ctx_dep)) -> dict:  # noqa: B008
    """Tệp đính kèm của bản ghi, cũ trước. Quyền như ``GET`` bản ghi (chủ hoặc vai trò ``read``): không có
    quyền thì cùng một 404 và ``policy.denied``. Chỉ liệt kê trạng thái: không ghi ``field.revealed``.
    Mỗi tệp CLEAN của collection có dò PII tài liệu mang thêm ``pii`` (xem ``list_uploads``)."""
    m, _ = await service.load_target(ctx, app, col)
    row = await service.fetch_record(ctx, m, col, rid)
    await service.enforce_or_problem(ctx, "read", m, col, row["owner_sub"], str(row["id"]))
    expect_pii = bool(detectable(m.policies.pii.document_detect))
    return {"items": await list_uploads(ctx.conn, row["id"], expect_pii=expect_pii)}


@router.get("/api/v1/uploads/{upload_id}")
async def get_upload(upload_id: str, ctx: service.Ctx = Depends(ctx_dep)) -> dict:  # noqa: B008
    try:
        uid = uuid.UUID(upload_id)
    except ValueError as exc:
        raise ProblemError(404, "not-found", "Not Found") from exc
    row = await ctx.conn.fetchrow(
        "SELECT u.status, u.sha256, u.reason, r.app_id, r.collection, r.owner_sub"
        " FROM uploads u JOIN records r ON r.id = u.record_id WHERE u.id=$1", uid)
    m = await get_active(ctx.conn, row["app_id"]) if row else None
    if row is None or m is None:
        raise ProblemError(404, "not-found", "Not Found")
    await service.enforce_or_problem(ctx, "read", m, row["collection"], row["owner_sub"], upload_id)
    return upload_status(row)


def _original_locked(m, scan: asyncpg.Record | None) -> bool:
    """Bản gốc có bị khóa sau ``reveal_pii`` không (P4-D4, R17). Chỉ khi manifest đòi dò PII tài liệu bằng
    loại có bộ dò. Khi đó chỉ tệp **đã dò xong và không có phát hiện** mới mở cho mọi người có ``read``:
    còn phát hiện, ``TOO_LARGE``, ``FAILED`` hay chưa dò đều khóa (fail-closed)."""
    if not detectable(m.policies.pii.document_detect):
        return False
    return not (scan is not None and scan["status"] == "DONE" and scan["findings"] == 0)


@router.get("/api/v1/objects/{sha256}")
async def get_object(sha256: str, request: Request, variant: str = "original",
                     ctx: service.Ctx = Depends(ctx_dep)) -> Response:  # noqa: B008
    """Tải tệp CLEAN theo sha256 **của tệp gốc**.

    ``variant=original``: cần ``read`` một bản ghi tham chiếu; nếu collection dò PII tài liệu thì còn cần
    ``reveal_pii`` trừ khi tệp đã dò xong và không có phát hiện (``_original_locked``), không thì 404 và
    ``policy.denied`` lý do ``pii_original``. ``variant=redacted``: chỉ cần ``read``; có khi tệp đã có bản che
    (dò xong có phát hiện), không thì 404. ``variant`` khác: 404."""
    if not _SHA.fullmatch(sha256) or variant not in VARIANTS:
        raise ProblemError(404, "not-found", "Not Found")
    obj = await ctx.conn.fetchrow("SELECT status, mime_sniffed FROM objects WHERE sha256=$1", sha256)
    if obj is None or obj["status"] != "CLEAN":
        raise ProblemError(404, "not-found", "Not Found")
    refs = await ctx.conn.fetch(
        "SELECT r.id, r.app_id, r.collection, r.owner_sub"
        " FROM object_refs o JOIN records r ON r.id = o.record_id"
        " WHERE o.sha256=$1 AND o.role='original' ORDER BY r.created_at", sha256)
    scan = await ctx.conn.fetchrow(
        "SELECT s.status, s.findings, r.redacted_sha256 FROM pii_scans s"
        " LEFT JOIN pii_redactions r ON r.sha256 = s.sha256 WHERE s.sha256=$1", sha256)
    manifests: dict = {}
    chosen = None
    locked = None                    # bản ghi đọc được nhưng bản gốc bị khóa vì thiếu reveal_pii
    for ref in refs:
        if ref["app_id"] not in manifests:
            manifests[ref["app_id"]] = await get_active(ctx.conn, ref["app_id"])
        m = manifests[ref["app_id"]]
        if not (m and decide(ctx.principal, "read", m, ref["collection"], ref["owner_sub"]).allow):
            continue
        if (variant == "original" and _original_locked(m, scan)
                and not decide(ctx.principal, "reveal_pii", m, ref["collection"], None).allow):
            locked = locked or (ref, m)
            continue
        chosen = (ref, m)
        break
    if chosen is None:
        if locked is not None:      # đọc được bản ghi nhưng không được xem bản gốc: ghi policy.denied rồi 404
            await pdp.deny(ctx.conn, ctx.principal, locked[1], action="reveal_pii", reason="pii_original",
                           subject=sha256, hmac_key=ctx.hmac_key)
            raise ProblemError(404, "not-found", "Not Found")
        first = next(((r, manifests[r["app_id"]]) for r in refs if manifests.get(r["app_id"])), None)
        if first is not None:   # ghi policy.denied rồi trả 404
            ref0, m0 = first
            await service.enforce_or_problem(ctx, "read", m0, ref0["collection"], ref0["owner_sub"], sha256)
        raise ProblemError(404, "not-found", "Not Found")
    ref, m = chosen
    key = sha256
    if variant == "redacted":
        if scan is None or scan["redacted_sha256"] is None:
            raise ProblemError(404, "not-found", "Not Found")
        key = scan["redacted_sha256"]
    try:
        data = await asyncio.to_thread(request.app.state.store.read_object, key)
    except IntegrityError as exc:
        raise ProblemError(500, "integrity-error", "Stored object failed its integrity check") from exc
    except (ClientError, BotoCoreError) as exc:
        raise ProblemError(503, "storage-unavailable", "Object storage unavailable") from exc
    body = {"sha256": sha256, "record_id": str(ref["id"])}
    if variant == "redacted":
        body["variant"] = variant
    await append(ctx.conn, type="object.read", subject=sha256, body=body,
                 hmac_key=ctx.hmac_key, app_id=m.app.id, actor_sub=ctx.principal.sub)
    name = sha256 if variant == "original" else f"{sha256}.redacted"
    return Response(content=data, media_type=obj["mime_sniffed"], headers={
        "X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store",
        "Content-Disposition": f'attachment; filename="{name}.pdf"'})


@router.get("/api/v1/objects/{sha256}/text")
async def get_object_text(sha256: str, request: Request,
                          ctx: service.Ctx = Depends(ctx_dep)) -> JSONResponse:  # noqa: B008
    """Chữ của tệp CLEAN, **đã che dữ liệu cá nhân** (``pii.masked_text``, ``docs/tac-tu-ai.md``): đường để
    tác tử AI đọc văn bản mà không bao giờ thấy bản rõ. Cần ``read`` một bản ghi tham chiếu tệp, như
    ``variant=redacted``; không cần ``reveal_pii`` vì chữ luôn bị che. Tối đa 20 trang đầu; trang scan được
    OCR nếu lõi bật OCR. Mỗi lần đọc ghi lá ``object.read`` kèm ``variant: text``."""
    if not _SHA.fullmatch(sha256):
        raise ProblemError(404, "not-found", "Not Found")
    obj = await ctx.conn.fetchrow("SELECT status FROM objects WHERE sha256=$1", sha256)
    if obj is None or obj["status"] != "CLEAN":
        raise ProblemError(404, "not-found", "Not Found")
    refs = await ctx.conn.fetch(
        "SELECT r.id, r.app_id, r.collection, r.owner_sub"
        " FROM object_refs o JOIN records r ON r.id = o.record_id"
        " WHERE o.sha256=$1 AND o.role='original' ORDER BY r.created_at", sha256)
    manifests: dict = {}
    chosen = None
    for ref in refs:
        if ref["app_id"] not in manifests:
            manifests[ref["app_id"]] = await get_active(ctx.conn, ref["app_id"])
        m = manifests[ref["app_id"]]
        if m and decide(ctx.principal, "read", m, ref["collection"], ref["owner_sub"]).allow:
            chosen = (ref, m)
            break
    if chosen is None:
        first = next(((r, manifests[r["app_id"]]) for r in refs if manifests.get(r["app_id"])), None)
        if first is not None:   # ghi policy.denied rồi trả 404
            ref0, m0 = first
            await service.enforce_or_problem(ctx, "read", m0, ref0["collection"], ref0["owner_sub"], sha256)
        raise ProblemError(404, "not-found", "Not Found")
    ref, m = chosen
    try:
        data = await asyncio.to_thread(request.app.state.store.read_object, sha256)
    except IntegrityError as exc:
        raise ProblemError(500, "integrity-error", "Stored object failed its integrity check") from exc
    except (ClientError, BotoCoreError) as exc:
        raise ProblemError(503, "storage-unavailable", "Object storage unavailable") from exc
    result = await asyncio.to_thread(masked_text, data, ocr_config(request.app.state.settings))
    await append(ctx.conn, type="object.read", subject=sha256,
                 body={"sha256": sha256, "record_id": str(ref["id"]), "variant": "text"},
                 hmac_key=ctx.hmac_key, app_id=m.app.id, actor_sub=ctx.principal.sub)
    body = {"sha256": sha256, "record_id": str(ref["id"]),
            "pages": [{"page": p.page, "text": p.text, "ocr": p.ocr} for p in result.pages],
            "masked_chars": result.masked_chars, "truncated": result.truncated,
            "ocr_failed": result.ocr_failed}
    return JSONResponse(body, headers={"Cache-Control": "private, no-store"})

