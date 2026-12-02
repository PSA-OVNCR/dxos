# SPDX-FileCopyrightText: 2026 PSA_OVNCR
# SPDX-License-Identifier: Apache-2.0
"""Chính sách sàn F10 (``records/agent_drafts.py``, ``docs/tac-tu-ai.md``) trên Flowable thật: bản ghi tác tử
AI vừa ghi chưa trình được cho tới khi một người lưu lại; trang giám sát ``/admin/v1/agents``; chứng nhận quy
trình của
một văn bản do tác tử soạn.

``test-flow`` 0.2.0 ở đây cho ``role:author`` sửa bản ghi (mặc định chỉ chủ bản ghi sửa được, mà chủ là
tác tử)."""

import hashlib

import pytest
from dxos_core.ledger.log import actor_ref
from dxos_core.ledger.sth import make_sth
from dxos_core.settings import read_secret
from dxos_witness.process import verify_process
from helpers.files import FILES
from helpers.flow import APP, URL, headers_for
from helpers.tokens import bearer, make_token

pytestmark = pytest.mark.integration

MODEL = "gemma4:e4b@sha256:" + "d" * 64
AGENT_ROLES = ["dxos-agent", f"app:{APP}:author"]


def agent(sub: str = "svc-ai-1", model: str | None = MODEL) -> dict[str, str]:
    h = bearer(make_token(sub, AGENT_ROLES, azp="dxos-agent-thu"))
    return {**h, "X-DXOS-Agent-Model": model} if model else h


def _authors_may_update(r: dict) -> None:
    r["collections"]["doc"]["access"]["update"] = ["owner", "role:author"]


@pytest.fixture
async def drafted(flow) -> str:
    """Bản ghi tác tử vừa tạo (``title``) và tải tệp lên, tệp đã CLEAN; chưa người nào lưu."""
    await flow.install_version("0.2.0", mutate=_authors_may_update)
    return await flow.ready_record(author=agent(), data={"title": "Đề xuất của trợ lý"})


async def _start(flow, rid: str, who: str = "a1"):
    return await flow.api.post(
        f"{URL}/{rid}/workflow:start",
        headers={**headers_for(who), "If-Match": f'"{await flow.version(rid)}"'},
    )


async def _save(flow, rid: str, data: dict, who: str | dict = "a1"):
    h = headers_for(who) if isinstance(who, str) else who
    r = await flow.api.patch(
        f"{URL}/{rid}", json=data, headers={**h, "If-Match": f'"{await flow.version(rid)}"'}
    )
    assert r.status_code == 200, r.text
    return r


async def _draft(flow, rid: str) -> dict:
    return dict(await flow.db.fetchrow("SELECT * FROM agent_drafts WHERE record_id=$1::uuid", rid))


async def test_person_must_save_an_ai_draft_before_submitting_it(flow, drafted):
    r = await _start(flow, drafted)
    assert r.status_code == 409 and r.json()["type"].endswith("/agent-draft-unconfirmed"), r.text
    assert r.json()["reason"] == "agent_unconfirmed"
    assert await flow.last_denied_reason() == "agent_unconfirmed"
    assert await flow.db.fetchval("SELECT wf_state FROM records WHERE id=$1::uuid", drafted) in (
        None,
        "",
        "none",
    )
    await _save(flow, drafted, {"title": "Trích yếu văn thư đã sửa"})
    assert (r := await _start(flow, drafted)).status_code == 200, r.text
    d = await _draft(flow, drafted)
    key = read_secret(flow.settings.actor_hmac_key_file).encode()
    assert d["confirmed_ref"] == actor_ref("a1", key) and d["agent_ref"] == actor_ref("svc-ai-1", key)
    assert (d["fields"], d["kept"], d["changed"], d["model"]) == (["title"], [], ["title"], MODEL)


async def test_saving_without_changes_still_confirms_and_counts_as_kept(flow, drafted):
    await _save(flow, drafted, {})
    assert (await _start(flow, drafted)).status_code == 200
    d = await _draft(flow, drafted)
    assert (d["kept"], d["changed"]) == (["title"], [])


async def test_a_later_ai_change_or_upload_reopens_the_draft(flow, drafted):
    await _save(flow, drafted, {})
    await _save(flow, drafted, {"cccd": "079203012345"}, who=agent())  # tác tử sửa lại sau người
    assert (await _start(flow, drafted)).status_code == 409
    assert (await _draft(flow, drafted))["fields"] == ["cccd", "title"]
    await _save(flow, drafted, {})
    r = await flow.upload(drafted, b"%PDF-1.4 them" + bytes(200), as_=agent())  # tác tử tải thêm tệp
    assert r.status_code == 202, r.text
    assert (await _draft(flow, drafted))["confirmed_at"] is None
    await flow.scan_all()
    await _save(flow, drafted, {})
    assert (await _start(flow, drafted)).status_code == 200


async def test_records_no_agent_touched_are_unaffected(flow):
    rid = await flow.ready_record()
    assert (await _start(flow, rid)).status_code == 200
    assert await flow.db.fetchval("SELECT count(*) FROM agent_drafts") == 0


async def test_malformed_model_header_is_ignored(flow):
    await flow.install_version("0.2.0", mutate=_authors_may_update)
    rid = await flow.new_record(agent(model="gemma 4; DROP TABLE"), {"title": "x"})
    assert (await _draft(flow, rid))["model"] is None


async def test_admin_supervision_page_counts_drafts_corrections_models_and_refusals(flow, drafted):
    other = await flow.ready_record(
        author=agent(model="gemma4:e4b@sha256:" + "e" * 64), data={"title": "Nháp 2"}
    )
    await _save(flow, drafted, {"title": "Đã sửa"})
    await _save(flow, other, {})
    r = await flow.api.post(
        f"{URL}/{other}/workflow:start", headers={**agent(), "If-Match": f'"{await flow.version(other)}"'}
    )
    assert r.status_code == 403  # F9: tác tử không trình
    body = (await flow.api.get("/admin/v1/agents", headers=flow.admin())).json()
    (a,) = body["items"]
    assert (a["label"], a["drafts"], a["confirmed"], a["pending"]) == ("dxos-agent-thu", 2, 2, 0)
    assert a["denied"] == 1
    assert a["fields"] == [{"field": "title", "kept": 1, "changed": 1}]
    assert {m["model"] for m in a["models"]} == {MODEL, "gemma4:e4b@sha256:" + "e" * 64}
    assert "Đã sửa" not in str(body) and "svc-ai-1" not in str(body)
    assert (await flow.api.get("/admin/v1/agents", headers=headers_for("a1"))).status_code == 403


async def test_sealed_ai_draft_carries_a_passing_ai_claim(flow, drafted, verify, local_signer):
    await _save(flow, drafted, {"title": "Văn thư đã đọc lại"})
    assert (await _start(flow, drafted)).status_code == 200
    assert (await flow.complete_task("review", drafted, "approve", as_="r1")).status_code == 200
    assert (await flow.pii_review(drafted, as_="p1")).status_code == 200
    assert (await flow.complete_task("approve", drafted, "approve", as_="p1")).status_code == 200
    assert await flow.seal_state_db(drafted) == "SEALED"
    async with flow.db.acquire() as c:
        await make_sth(c, local_signer)
    sid = await flow.seal_id_of(drafted)
    sha = hashlib.sha256((FILES / "clean-text.pdf").read_bytes()).hexdigest()
    b = (await verify.post(f"/verify/v1/seals/{sid}:bundle", json={"sha256": sha})).json()
    res = verify_process(b)
    assert res is not None and res.ok, res
    by = {c.key: c for c in res.claims}
    assert (by["ai"].status, by["ai"].agents) == ("pass", ("dxos-agent-thu",))
    assert (by["four_eyes"].status, by["four_eyes"].approvers) == ("pass", 2)
