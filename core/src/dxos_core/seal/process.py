# SPDX-FileCopyrightText: 2026 PSA_OVNCR
# SPDX-License-Identifier: Apache-2.0
"""Chứng nhận quy trình của một niêm phong: các bước của bản ghi trong sổ cái, kèm inclusion proof, để người
nhận **tự kiểm** tệp đã qua quét mã độc, có người duyệt khác người tạo, dữ liệu cá nhân đã được người rà và
phần việc của trợ lý AI đã được người nhận lại (``docs/pha-he.md``, mục "Chứng nhận quy trình").

Mục ``process`` (``dxos-process/1``) nằm trong gói ``dxos-seal-bundle/1``; bên kiểm gói cũ bỏ qua khóa lạ ở
mức gốc, nên gói vẫn tương thích. Gói chỉ được cấp như hiện nay (``require_file`` thì phải gửi đúng mã băm
một tệp đã niêm phong), nên ai không có tệp thì không thấy gì thêm.

Mỗi bước là đúng 7 trường của lá (``entry``), ``body`` khi dựng lại được từ CSDL **và** khớp ``body_sha256``,
và ``proof`` (inclusion trong cùng STH của gói). Chỉ lấy:

- lá có ``subject`` là id bản ghi: tạo, sửa, trình, xong bước duyệt, kết thúc quy trình, rà dữ liệu cá nhân;
- ``object.clean`` của các lần tải tệp của bản ghi, có ``body`` (``upload_id``, ``sha256``, ``size``,
  ``record_id``) để nối tệp người nhận đang cầm với lá;
- ``pii.detected`` của tệp **chỉ khi** lần dò nằm sau lá ``object.clean`` của chính bản ghi này cho tệp đó
  (kết quả dò dùng chung theo SHA-256: lần dò của một tệp giống hệt ở hồ sơ khác không được lộ ra).

Mọi bước đứng trước lá ``record.sealed``. Không lấy ``object.read``, ``field.revealed``, ``policy.denied``,
``upload.staged``. ``body`` của lá tạo/sửa bản ghi có ``data_digest`` (có salt) nên không bao giờ được trả.
``agents`` là nhãn của tác tử AI (bảng ``agent_actors``): máy chủ khai, bên kiểm ghi rõ là nhãn của máy chủ.
"""

from typing import Any

import asyncpg
from dxos_proof.canonical import canonical_bytes, sha256_hex
from dxos_proof.merkle import inclusion_proof

from dxos_core.ledger.log import LedgerEntry

PROCESS_FORMAT = "dxos-process/1"
MAX_STEPS = 500

RECORD_TYPES = ("record.created", "record.updated", "workflow.started", "task.completed",
                "workflow.completed", "pii.reviewed")

_SQL = """
SELECT e.idx, e.ts, e.type, e.app_id, e.subject, e.actor_ref, e.body_sha256, e.leaf_hash
  FROM ledger_entries e
 WHERE e.idx < $2 AND (
       (e.subject = $1::text AND e.type = ANY($3::text[]))
    OR (e.type = 'object.clean'
        AND e.subject IN (SELECT u.id::text FROM uploads u WHERE u.record_id = $1::uuid))
    OR (e.type = 'pii.detected'
        AND e.subject IN (SELECT u.sha256::text FROM uploads u
                           WHERE u.record_id = $1::uuid AND u.status = 'CLEAN' AND u.sha256 IS NOT NULL)))
 ORDER BY e.idx
 LIMIT $4
"""


def _entry(r: asyncpg.Record) -> LedgerEntry:
    return LedgerEntry(idx=r["idx"], ts=r["ts"], type=r["type"], app_id=r["app_id"], subject=r["subject"],
                       actor_ref=r["actor_ref"], body_sha256=r["body_sha256"],
                       leaf_hash=bytes(r["leaf_hash"]))


def _fields(e: LedgerEntry) -> dict[str, Any]:
    return {"idx": e.idx, "ts": e.ts, "type": e.type, "app_id": e.app_id, "subject": e.subject,
            "actor_ref": e.actor_ref, "body_sha256": e.body_sha256}


def _matches(body: dict[str, Any], e: LedgerEntry) -> bool:
    return sha256_hex(canonical_bytes(body)) == e.body_sha256


async def _clean_bodies(conn: asyncpg.Connection, record_id: str) -> dict[str, dict[str, Any]]:
    """``upload_id → body`` của lá ``object.clean`` (ingest.py ghi đúng bốn khóa này)."""
    rows = await conn.fetch("SELECT id, sha256, size, record_id FROM uploads WHERE record_id = $1::uuid"
                            " AND status = 'CLEAN' AND sha256 IS NOT NULL", record_id)
    return {str(r["id"]): {"upload_id": str(r["id"]), "sha256": r["sha256"], "size": r["size"],
                           "record_id": str(r["record_id"])} for r in rows}


async def _pii_body(conn: asyncpg.Connection, sha: str) -> dict[str, Any] | None:
    """Body của lá ``pii.detected`` (pii/job.py): số phát hiện theo loại, và ``detector`` của lần dò."""
    scan = await conn.fetchrow("SELECT detector FROM pii_scans WHERE sha256 = $1", sha)
    if scan is None:
        return None
    rows = await conn.fetch("SELECT type, count(*) AS n FROM pii_findings WHERE sha256 = $1 GROUP BY type",
                            sha)
    return {"sha256": sha, "counts": {r["type"]: r["n"] for r in rows}, "detector": scan["detector"]}


async def load_process(conn: asyncpg.Connection, *, record_id: str, seal_leaf: int, tree_size: int,
                       leaves: list[bytes]) -> dict[str, Any] | None:
    """Mục ``process`` cho niêm phong có lá ``seal_leaf``, chứng minh trong cây ``tree_size`` (``leaves`` là
    bytes đúng các lá ``0..tree_size-1``). Quá ``MAX_STEPS`` bước hay thiếu ``record.created`` → ``None``."""
    if len(leaves) != tree_size:
        raise ValueError(f"cần đúng {tree_size} lá, có {len(leaves)}")
    rows = await conn.fetch(_SQL, record_id, seal_leaf, list(RECORD_TYPES), MAX_STEPS + 1)
    if len(rows) > MAX_STEPS:
        return None
    entries = [_entry(r) for r in rows]
    if not any(e.type == "record.created" for e in entries):
        return None
    clean = await _clean_bodies(conn, record_id)
    steps: list[dict[str, Any]] = []
    own_clean: dict[str, int] = {}                 # sha → idx của lá object.clean đầu tiên của bản ghi này
    for e in entries:
        body: dict[str, Any] | None = None
        if e.type == "object.clean":
            body = clean.get(e.subject)
            if body is None or not _matches(body, e):
                continue                           # không nối được tệp với lá: không đưa ra
            own_clean.setdefault(body["sha256"], e.idx)
        elif e.type == "pii.detected":
            first = own_clean.get(e.subject)
            if first is None or e.idx < first:     # lần dò của tệp trùng ở hồ sơ khác
                continue
            body = await _pii_body(conn, e.subject)
            if body is None or not _matches(body, e):
                continue
        steps.append({"entry": _fields(e), "body": body,
                      "proof": [p.hex() for p in inclusion_proof(e.idx, leaves)]})
    refs = sorted({s["entry"]["actor_ref"] for s in steps if s["entry"]["actor_ref"]})
    agents = {r["actor_ref"]: r["label"] for r in await conn.fetch(
        "SELECT actor_ref, label FROM agent_actors WHERE actor_ref = ANY($1::text[])", refs)}
    return {"format": PROCESS_FORMAT, "tree_size": tree_size, "steps": steps, "agents": agents}
