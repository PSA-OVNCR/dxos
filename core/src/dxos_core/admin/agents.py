# SPDX-FileCopyrightText: 2026 PSA_OVNCR
# SPDX-License-Identifier: Apache-2.0
"""Giám sát tác tử AI: ``GET /admin/v1/agents`` (``docs/tac-tu-ai.md``, mục "Giám sát").

Đề DX-OS gọi tên "Cổng quản trị **và giám sát** các tác tử trí tuệ nhân tạo". Phần quản trị là chính sách
sàn F9 và F10 trong lõi; phần giám sát là trang này: mỗi tác tử đã gọi API (bảng ``agent_actors``) tạo hay
sửa bao nhiêu bản ghi, bao nhiêu bản đã có người nhận lại, mỗi trường do tác tử ghi được người giữ nguyên hay
phải sửa bao nhiêu lần, các bản mô hình tác tử tự khai, và số lần lõi từ chối tác tử (lá ``policy.denied``
của chính nó).

Chỉ tên trường và số đếm, không giá trị, không ``sub``: ``actor_ref`` là HMAC như trong sổ cái.
"""

from fastapi import APIRouter, Depends, Request

from dxos_core.identity.deps import require_admin
from dxos_core.identity.jwt import Principal

router = APIRouter(tags=["admin"])

_AGENTS = """
SELECT a.actor_ref, a.label, a.first_seen,
       count(d.record_id)                                              AS drafts,
       count(d.record_id) FILTER (WHERE d.confirmed_at IS NOT NULL)     AS confirmed,
       (SELECT count(*) FROM core.ledger_entries e
         WHERE e.actor_ref = a.actor_ref AND e.type = 'policy.denied') AS denied,
       (SELECT max(e.ts) FROM core.ledger_entries e WHERE e.actor_ref = a.actor_ref) AS last_seen
  FROM core.agent_actors a LEFT JOIN core.agent_drafts d ON d.agent_ref = a.actor_ref
 GROUP BY a.actor_ref, a.label, a.first_seen
 ORDER BY a.first_seen, a.actor_ref
"""

_FIELDS = """
SELECT agent_ref, field, sum(kept)::int AS kept, sum(changed)::int AS changed FROM (
    SELECT d.agent_ref, f AS field, 1 AS kept, 0 AS changed FROM core.agent_drafts d, unnest(d.kept) AS f
    UNION ALL
    SELECT d.agent_ref, f AS field, 0 AS kept, 1 AS changed FROM core.agent_drafts d, unnest(d.changed) AS f
) t GROUP BY agent_ref, field ORDER BY agent_ref, field
"""

_MODELS = """
SELECT agent_ref, model, count(*)::int AS drafts, max(drafted_at) AS last_used FROM core.agent_drafts
 WHERE model IS NOT NULL GROUP BY agent_ref, model ORDER BY agent_ref, max(drafted_at) DESC
"""


@router.get("/agents")
async def agents(request: Request, _: Principal = Depends(require_admin)) -> dict:  # noqa: B008
    async with request.app.state.pool.acquire() as conn:
        rows = await conn.fetch(_AGENTS)
        fields = await conn.fetch(_FIELDS)
        models = await conn.fetch(_MODELS)
    items = []
    for r in rows:
        ref = r["actor_ref"]
        items.append({
            "actor_ref": ref, "label": r["label"], "first_seen": r["first_seen"].isoformat(),
            "last_seen": r["last_seen"], "drafts": r["drafts"], "confirmed": r["confirmed"],
            "pending": r["drafts"] - r["confirmed"], "denied": r["denied"],
            "fields": [{"field": f["field"], "kept": f["kept"], "changed": f["changed"]}
                       for f in fields if f["agent_ref"] == ref],
            "models": [{"model": m["model"], "drafts": m["drafts"], "last_used": m["last_used"].isoformat()}
                       for m in models if m["agent_ref"] == ref],
        })
    return {"items": items}
