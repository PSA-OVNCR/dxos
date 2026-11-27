-- SPDX-FileCopyrightText: 2026 PSA_OVNCR
-- SPDX-License-Identifier: Apache-2.0
--
-- 010_agent_actors.sql: tác tử AI đã từng gọi API (docs/tac-tu-ai.md). Sổ cái chỉ lưu actor_ref (HMAC của sub),
-- nên bảng này cho biết actor_ref nào là tác tử để dòng đời bản ghi ghi "Tác tử AI <nhãn>" thay vì một mã người.
-- Lõi tự ghi khi một principal có vai trò dxos-agent gọi API lần đầu. Không có sub, không có dữ liệu cá nhân.
-- Chỉ-thêm (dxos_core chỉ SELECT, INSERT): một actor_ref đã là tác tử thì không bị "đổi" thành người.

CREATE TABLE core.agent_actors (
    actor_ref  text        PRIMARY KEY CHECK (actor_ref ~ '^[0-9a-f]{64}$'),
    label      text        NOT NULL CHECK (label ~ '^[A-Za-z0-9._-]{1,64}$'),
    first_seen timestamptz NOT NULL DEFAULT now()
);

GRANT SELECT, INSERT ON core.agent_actors TO dxos_core;
