-- SPDX-FileCopyrightText: 2026 PSA_OVNCR
-- SPDX-License-Identifier: Apache-2.0
--
-- 011_agent_drafts.sql: chính sách sàn F10 (docs/tac-tu-ai.md). Bản ghi mà tác tử AI vừa tạo hoặc sửa thì chưa
-- trình được cho tới khi một người lưu lại; bảng này ghi lần ghi cuối của tác tử và lần người nhận lại.
-- Chỉ tên trường, không giá trị, không sub: kept/changed là các trường do tác tử ghi mà người giữ nguyên hay sửa,
-- để trang giám sát tác tử (/admin/v1/agents) đếm tỷ lệ văn thư phải sửa. model là bản mô hình tác tử tự khai
-- (header X-DXOS-Agent-Model), chỉ để giám sát, không phải bằng chứng.

CREATE TABLE core.agent_drafts (
    record_id     uuid        PRIMARY KEY REFERENCES core.records (id),
    agent_ref     text        NOT NULL CHECK (agent_ref ~ '^[0-9a-f]{64}$'),
    fields        text[]      NOT NULL DEFAULT '{}',
    model         text        CHECK (model ~ '^[A-Za-z0-9._:/@+-]{1,160}$'),
    drafted_at    timestamptz NOT NULL DEFAULT now(),
    confirmed_at  timestamptz,
    confirmed_ref text        CHECK (confirmed_ref ~ '^[0-9a-f]{64}$'),
    kept          text[],
    changed       text[],
    CHECK ((confirmed_at IS NULL) = (confirmed_ref IS NULL))
);
CREATE INDEX agent_drafts_agent ON core.agent_drafts (agent_ref);

GRANT SELECT, INSERT, UPDATE ON core.agent_drafts TO dxos_core;
