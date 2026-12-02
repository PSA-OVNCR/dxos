# SPDX-FileCopyrightText: 2026 PSA_OVNCR
# SPDX-License-Identifier: Apache-2.0
"""Dòng đời (phả hệ) của một bản ghi, dựng từ sổ cái (``docs/pha-he.md``).

Không có bảng mới: mọi mục là một lá đã có trong ``ledger_entries``. Một lá thuộc dòng đời của bản ghi khi
``subject`` của nó là id bản ghi, id một lần tải tệp của bản ghi, hoặc mã niêm phong của bản ghi. Riêng lá
``pii.detected`` có ``subject`` là SHA-256 của tệp, và kết quả dò dùng chung giữa các bản ghi có tệp giống
hệt: chỉ lấy khi lá đứng **sau** lá ``object.clean`` của chính bản ghi này cho tệp đó. Lần dò của một tệp
giống
hệt đã tải lên ở hồ sơ khác trước đó không hiện ra (nếu hiện, người đọc biết tệp đó đã qua hệ thống,
30/11/2026).

Cố ý **không** trả:
- ``policy.denied`` (ai bị từ chối là việc của quản trị, xem ``GET /admin/v1/ledger/entries``);
- ``object.read`` (``subject`` là SHA-256, mà cùng một tệp có thể gắn với bản ghi khác: trả ra là lộ việc
  đọc ở bản ghi mà người gọi không có quyền);
- ``body_sha256`` và ``leaf_hash`` (như API quản trị).

Mỗi mục kèm ``signed`` (đã nằm trong một đầu cây đã ký) và ``anchored`` (đã nằm trong một đầu cây đã neo ra
repo công khai). ``actor_ref`` là HMAC của ``sub``: cùng một người thì cùng mã, không lộ danh tính.
``agent`` là nhãn của tác tử AI khi bước đó do tác tử làm (``agent_actors``, ``docs/tac-tu-ai.md``), không
thì ``None``.
"""

from dxos_core.records.service import Ctx, enforce_or_problem, fetch_record, load_target

MAX_ITEMS = 500

_RECORD_TYPES = (
    "record.created", "record.updated", "field.revealed", "workflow.started", "task.completed",
    "workflow.completed", "pii.reviewed", "pii.erased", "record.sealed", "record.revoked",
)
_UPLOAD_TYPES = ("upload.staged", "object.clean", "object.infected", "object.rejected")
_SEAL_TYPES = ("record.sealed", "record.revoked")

_SQL = """
SELECT t.idx, t.ts, t.type, t.actor_ref, t.about, a.label AS agent FROM (
    SELECT e.idx, e.ts, e.type, e.actor_ref, 'record' AS about
      FROM ledger_entries e
     WHERE e.subject = $1::text AND e.type = ANY($2::text[])
    UNION ALL
    SELECT e.idx, e.ts, e.type, e.actor_ref, 'file' AS about
      FROM ledger_entries e JOIN uploads u ON e.subject = u.id::text
     WHERE u.record_id = $1::uuid AND e.type = ANY($3::text[])
    UNION ALL
    SELECT e.idx, e.ts, e.type, e.actor_ref, 'file' AS about
      FROM ledger_entries e
     WHERE e.type = 'pii.detected'
       AND EXISTS (SELECT 1 FROM ledger_entries c JOIN uploads u ON c.subject = u.id::text
                    WHERE c.type = 'object.clean' AND c.idx < e.idx AND u.record_id = $1::uuid
                      AND u.status = 'CLEAN' AND u.sha256::text = e.subject)
    UNION ALL
    SELECT e.idx, e.ts, e.type, e.actor_ref, 'seal' AS about
      FROM ledger_entries e JOIN seals s ON e.subject = s.seal_id
     WHERE s.record_id = $1::uuid AND e.type = ANY($4::text[])
) t
LEFT JOIN agent_actors a ON a.actor_ref = t.actor_ref
ORDER BY t.idx
LIMIT $5
"""


async def lineage(ctx: Ctx, app_id: str, col: str, rid: str) -> dict:
    """``GET …/records/{rid}/lineage``: quyền như ``get`` (không có quyền: cùng 404 và ``policy.denied``)."""
    m, _ = await load_target(ctx, app_id, col)
    row = await fetch_record(ctx, m, col, rid)
    await enforce_or_problem(ctx, "read", m, col, row["owner_sub"], str(row["id"]))
    rows = await ctx.conn.fetch(_SQL, str(row["id"]), list(_RECORD_TYPES), list(_UPLOAD_TYPES),
                                list(_SEAL_TYPES), MAX_ITEMS + 1)
    signed_size = await ctx.conn.fetchval("SELECT COALESCE(MAX(tree_size), 0) FROM tree_heads")
    anchored_size = await ctx.conn.fetchval("SELECT COALESCE(MAX(tree_size), 0) FROM anchors")
    seen: set[int] = set()
    items = []
    for r in rows[:MAX_ITEMS]:
        if r["idx"] in seen:           # record.sealed khớp cả nhánh 'record' lẫn 'seal' nếu subject trùng
            continue
        seen.add(r["idx"])
        items.append({
            "idx": r["idx"], "ts": r["ts"], "type": r["type"], "about": r["about"],
            "actor_ref": r["actor_ref"], "agent": r["agent"],
            "signed": r["idx"] < signed_size,
            "anchored": r["idx"] < anchored_size,
        })
    return {
        "record_id": str(row["id"]),
        "items": items,
        "truncated": len(rows) > MAX_ITEMS,
        "signed_tree_size": signed_size,
        "anchored_tree_size": anchored_size,
    }
