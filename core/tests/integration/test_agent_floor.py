# SPDX-FileCopyrightText: 2026 PSA_OVNCR
# SPDX-License-Identifier: Apache-2.0
"""Chính sách sàn F9 trên Flowable thật (``docs/tac-tu-ai.md``): một tác tử AI có **đủ** vai trò của app vẫn
không trình duyệt, không duyệt, không rà dữ liệu cá nhân, không thu hồi, không xóa dữ liệu cá nhân; mỗi lần
thử là một lá ``policy.denied`` lý do ``agent_floor``. Tác tử vẫn tạo được bản ghi, tải tệp, đọc chữ đã che,
và dòng đời bản ghi ghi rõ bước nào do tác tử làm."""

import pytest
from dxos_core.ledger.log import actor_ref
from dxos_core.settings import read_secret
from helpers.flow import APP, URL, headers_for
from helpers.tokens import bearer, make_token

pytestmark = pytest.mark.integration

AGENT_ROLES = ["dxos-agent", f"app:{APP}:author", f"app:{APP}:reviewer", f"app:{APP}:approver"]


def agent(sub: str = "svc-ai-1") -> dict[str, str]:
    return bearer(make_token(sub, AGENT_ROLES, azp="dxos-agent-thu"))


async def _etag(flow, rid: str, who) -> str:
    return (await flow.api.get(f"{URL}/{rid}", headers=who)).headers["etag"]


def _forbidden(r) -> bool:
    return r.status_code == 403 and r.json()["type"].endswith("/agent-forbidden") \
        and r.json().get("reason") == "agent_floor"


async def test_agent_drafts_but_cannot_submit_and_lineage_names_it(flow):
    rid = await flow.ready_record(author=agent())                  # tạo + tải tệp + kiểm dịch: được phép
    r = await flow.api.post(f"{URL}/{rid}/workflow:start",
                            headers={**agent(), "If-Match": await _etag(flow, rid, agent())})
    assert _forbidden(r), r.text
    assert await flow.last_denied_reason() == "agent_floor"
    assert (await flow.get(rid, as_=agent()))["wf_state"] in (None, "", "none")
    # dòng đời: bước tạo bản ghi mang nhãn tác tử
    items = (await flow.api.get(f"{URL}/{rid}/lineage", headers=agent())).json()["items"]
    created = next(i for i in items if i["type"] == "record.created")
    assert created["agent"] == "dxos-agent-thu"
    key = read_secret(flow.settings.actor_hmac_key_file).encode()
    assert await flow.db.fetchval("SELECT label FROM agent_actors WHERE actor_ref=$1",
                                  actor_ref("svc-ai-1", key)) == "dxos-agent-thu"


async def test_agent_with_every_role_cannot_complete_review_or_reveal(flow):
    rid = await flow.ready_record()                                # người (a1) tạo
    assert (await flow.start(rid)).status_code == 200
    task_id = await flow.task_id("review", rid)
    r = await flow.complete_raw(task_id, "approve", agent())
    assert _forbidden(r), r.text
    assert await flow.task_exists("review", rid)                   # Flowable không bị chạm
    r = await flow.api.post(f"{URL}/{rid}:pii-review",
                            headers={**agent(), "If-Match": await _etag(flow, rid, agent())})
    assert _forbidden(r), r.text
    # có vai trò approver (reveal_roles) mà vẫn chỉ thấy bản che của trường PII
    rid2 = await flow.new_record("a1", {"title": "t", "cccd": "079203012345"})
    data = (await flow.api.get(f"{URL}/{rid2}", headers=agent())).json()["data"]
    assert data["cccd"] != "079203012345"


async def test_agent_cannot_revoke_or_erase_a_sealed_record(flow, local_signer):
    rid = await flow.approved_record()
    attempts = ((":revoke", {"reason_code": "issued_in_error"}), (":erase-pii", {"reason_code": "request"}))
    for path, body in attempts:
        r = await flow.api.post(f"{URL}/{rid}{path}", json=body,
                                headers={**agent(), "If-Match": await _etag(flow, rid, agent())})
        assert _forbidden(r), (path, r.text)
    assert (await flow.get(rid, as_="p1"))["seal_state"] == "SEALED"


async def test_agent_reads_masked_text_of_an_attachment(flow):
    rid = await flow.ready_record(author=agent(), data={"title": "t"})
    items = (await flow.api.get(f"{URL}/{rid}/attachments", headers=agent())).json()["items"]
    sha = items[0]["sha256"]
    r = await flow.api.get(f"/api/v1/objects/{sha}/text", headers=agent())
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["record_id"] == rid and body["pages"] and body["truncated"] is False
    assert r.headers["cache-control"] == "private, no-store"
    n = await flow.db.fetchval(
        "SELECT count(*) FROM ledger_entries WHERE type='object.read' AND subject=$1", sha)
    assert n == 1
    # người ngoài không đọc được bản ghi thì cũng không đọc được chữ
    assert (await flow.api.get(f"/api/v1/objects/{sha}/text", headers=headers_for("a2"))).status_code == 404
