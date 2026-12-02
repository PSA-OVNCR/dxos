# SPDX-FileCopyrightText: 2026 PSA_OVNCR
# SPDX-License-Identifier: Apache-2.0
"""Chính sách sàn F10 (``docs/tac-tu-ai.md``): nội dung do tác tử AI ghi phải được **một người** nhận lại
trước khi vào quy trình.

- Mỗi lần tác tử tạo, sửa bản ghi hay tải tệp lên, bản ghi có một "bản nháp của tác tử" chưa xác nhận
  (bảng ``agent_drafts``, migration 011): tên các trường tác tử đã ghi, ``actor_ref`` của tác tử, bản mô hình
  tác tử tự khai (header ``X-DXOS-Agent-Model``).
- Lần đầu một người (không phải tác tử) lưu bản ghi sau đó, bản nháp được xác nhận: ghi ``actor_ref`` của
  người đó và trường nào người giữ nguyên, trường nào người sửa (chỉ tên trường, không giá trị: bất biến I5).
- ``workflow:start`` từ chối bản ghi còn bản nháp chưa xác nhận (``workflow/service.py``): 409
  ``agent-draft-unconfirmed``, lá ``policy.denied`` lý do ``agent_unconfirmed``. Bản ghi tác tử chưa từng chạm
  thì không bị ảnh hưởng. Áp cho mọi app, không phụ thuộc manifest.
"""

import re
import uuid
from collections.abc import Iterable, Mapping
from typing import Any

import asyncpg

MODEL_HEADER = "x-dxos-agent-model"
_MODEL = re.compile(r"[A-Za-z0-9._:/@+-]{1,160}")
UNCONFIRMED = "agent_unconfirmed"


def model_from_header(value: str | None) -> str | None:
    """Bản mô hình tác tử tự khai, ví dụ ``gemma4:e4b@sha256:dc35…``; sai dạng hoặc vắng → ``None``."""
    if value is None:
        return None
    v = value.strip()
    return v if _MODEL.fullmatch(v) else None


async def note_agent_write(conn: asyncpg.Connection, *, record_id: uuid.UUID, agent_ref: str,
                           fields: Iterable[str], model: str | None) -> None:
    """Tác tử vừa ghi vào bản ghi: cộng thêm ``fields`` và mở lại bản nháp (bỏ xác nhận cũ nếu có). Gọi trong
    cùng transaction với lần ghi."""
    await conn.execute(
        "INSERT INTO core.agent_drafts(record_id, agent_ref, fields, model) VALUES ($1, $2, $3::text[], $4)"
        " ON CONFLICT (record_id) DO UPDATE SET agent_ref = EXCLUDED.agent_ref,"
        "   fields = ARRAY(SELECT DISTINCT f FROM unnest(core.agent_drafts.fields || EXCLUDED.fields) AS f"
        "                  ORDER BY f),"
        "   model = COALESCE(EXCLUDED.model, core.agent_drafts.model), drafted_at = now(),"
        "   confirmed_at = NULL, confirmed_ref = NULL, kept = NULL, changed = NULL",
        record_id, agent_ref, sorted(set(fields)), model)


async def note_human_save(conn: asyncpg.Connection, *, record_id: uuid.UUID, person_ref: str,
                          old: Mapping[str, Any], new: Mapping[str, Any]) -> None:
    """Một người vừa lưu bản ghi: nếu còn bản nháp chưa xác nhận thì xác nhận, ghi trường giữ nguyên/sửa so
    với lúc tác tử để lại. Gọi trong cùng transaction với lần lưu (sau ``UPDATE records``: hàng đã khóa)."""
    d = await conn.fetchrow("SELECT fields FROM core.agent_drafts WHERE record_id=$1 AND confirmed_at IS NULL"
                            " FOR UPDATE", record_id)
    if d is None:
        return
    kept = [f for f in d["fields"] if old.get(f) == new.get(f)]
    changed = [f for f in d["fields"] if old.get(f) != new.get(f)]
    await conn.execute(
        "UPDATE core.agent_drafts SET confirmed_at = now(), confirmed_ref = $2, kept = $3::text[],"
        " changed = $4::text[] WHERE record_id = $1", record_id, person_ref, kept, changed)


async def unconfirmed(conn: asyncpg.Connection, record_id: uuid.UUID) -> bool:
    """Bản ghi còn nội dung của tác tử chưa có người lưu lại."""
    return bool(await conn.fetchval(
        "SELECT confirmed_at IS NULL FROM core.agent_drafts WHERE record_id=$1", record_id))
