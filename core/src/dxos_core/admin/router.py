# SPDX-FileCopyrightText: 2026 PSA_OVNCR
# SPDX-License-Identifier: Apache-2.0
"""API quản trị ``/admin/v1`` (spec 12.3): neo thủ công, trạng thái ledger (Plan 01 Task 16), đối soát quy
trình (Plan 02 Task 6); gắn router con vòng đời app (``admin/apps.py``) và vận hành (``admin/ops.py``:
``health``, ``quarantine``) của Plan 02 Task 12, và giám sát tác tử AI (``admin/agents.py``).

Trạng thái niêm phong (``seal_pending``, ``seal_key``, ``org``) nằm ở ``GET /admin/v1/health``.
Admin không có API nào sửa hay xóa ledger (F7).
"""

import dataclasses

from fastapi import APIRouter, Depends, Query, Request

from dxos_core.admin import agents, apps, ops
from dxos_core.errors import ProblemError
from dxos_core.identity.deps import require_admin
from dxos_core.identity.jwt import Principal
from dxos_core.jobs.queue import enqueue
from dxos_core.kms.base import KmsUnavailable
from dxos_core.ledger.anchor_job import ANCHOR_JOB
from dxos_core.ledger.events import EVENT_TYPES
from dxos_core.ledger.log import verify_log
from dxos_core.ledger.sth import latest_sth, make_sth
from dxos_core.workflow.flowable import WorkflowUnavailable
from dxos_core.workflow.reconcile import deps_from_state, reconcile_all, workflow_unavailable

router = APIRouter(prefix="/admin/v1", tags=["admin"])
router.include_router(apps.router)
router.include_router(ops.router)
router.include_router(agents.router)


@router.post("/anchor:run")
async def anchor_run(request: Request, _: Principal = Depends(require_admin)) -> dict:  # noqa: B008
    """Lập STH ngay (ký qua OpenBao) và xếp việc đẩy STH đó lên repo neo (worker có mạng ra ngoài)."""
    async with request.app.state.pool.acquire() as conn:
        try:
            th = await make_sth(conn, request.app.state.signer)
        except KmsUnavailable as exc:
            raise ProblemError(503, "kms-unavailable", "Key service unavailable",
                               "OpenBao sealed or unreachable") from exc
        job_id = await enqueue(conn, ANCHOR_JOB, {"tree_size": th.tree_size})
    return {**dataclasses.asdict(th), "anchor_job_id": job_id}


@router.get("/ledger/status")
async def ledger_status(request: Request, _: Principal = Depends(require_admin)) -> dict:  # noqa: B008
    async with request.app.state.pool.acquire() as conn:
        size = await conn.fetchval("SELECT count(*) FROM ledger_entries")
        th = await latest_sth(conn)
        anchor = await conn.fetchrow(
            "SELECT tree_size, repo, commit_sha, anchored_at FROM anchors ORDER BY tree_size DESC LIMIT 1")
        pending = await conn.fetchval(
            "SELECT count(*) FROM jobs WHERE kind=$1 AND state IN ('QUEUED', 'RUNNING')", ANCHOR_JOB)
        v = await verify_log(conn)
    return {
        "tree_size": size,
        "latest_sth": dataclasses.asdict(th) if th else None,
        "last_anchor": None if anchor is None else {
            "tree_size": anchor["tree_size"], "repo": anchor["repo"], "commit_sha": anchor["commit_sha"],
            "anchored_at": anchor["anchored_at"].isoformat()},
        "pending_anchor_jobs": pending,
        "verify": {"ok": v.ok, "first_bad_idx": v.first_bad_idx},
    }


@router.get("/ledger/entries")
async def ledger_entries(request: Request, type: str | None = None,  # noqa: A002 (tên query là `type`)
                         limit: int = Query(20, ge=1, le=100),  # noqa: B008
                         _: Principal = Depends(require_admin)) -> dict:  # noqa: B008
    """Các lá ledger gần nhất, mới trước, lọc theo loại sự kiện. Chỉ những trường công khai của lá (không có
    ``body_sha256``, ``leaf_hash``); ``actor_ref`` là HMAC của ``sub``."""
    if type is not None and type not in EVENT_TYPES:
        raise ProblemError(422, "invalid-request", "Request validation failed",
                           f"type must be one of {sorted(EVENT_TYPES)}")
    async with request.app.state.pool.acquire() as conn:
        rows = await conn.fetch(
            "SELECT idx, ts, type, app_id, subject, actor_ref FROM ledger_entries"
            " WHERE ($1::text IS NULL OR type = $1) ORDER BY idx DESC LIMIT $2", type, limit)
    return {"items": [dict(r) for r in rows]}


@router.post("/workflow:reconcile")
async def workflow_reconcile(request: Request, _: Principal = Depends(require_admin)) -> dict:  # noqa: B008
    """Đối soát mọi ý định hoàn thành task chưa có kết quả với lịch sử Flowable (P2-D20, spec 15 T6)."""
    deps = deps_from_state(request.app.state)
    try:
        counts = await reconcile_all(deps)
    except WorkflowUnavailable as exc:
        raise workflow_unavailable() from exc
    if counts["unavailable"]:
        # Đã xử lý các bản ghi khác; báo 503 để admin/CLI biết còn bản ghi chưa đối soát được.
        raise ProblemError(503, "workflow-unavailable", "Workflow engine unavailable",
                           "some records could not be reconciled", counts=counts)
    return counts
