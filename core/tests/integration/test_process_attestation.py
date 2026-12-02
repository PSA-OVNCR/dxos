# SPDX-FileCopyrightText: 2026 PSA_OVNCR
# SPDX-License-Identifier: Apache-2.0
"""Chứng nhận quy trình trong gói bằng chứng (``core/src/dxos_core/seal/process.py``, ``docs/pha-he.md``) trên
PostgreSQL và Flowable thật, kiểm bằng ``dxos_witness.process`` như người nhận sẽ làm.

``test-flow``: ``a1`` tạo và trình, ``r1`` duyệt bước review, ``p1`` rà dữ liệu cá nhân rồi duyệt bước
cuối."""

import hashlib
import json

import pytest
from dxos_core.ledger.sth import make_sth
from dxos_witness.bundle import verify_bundle
from dxos_witness.process import verify_process
from helpers.files import FILES
from helpers.flow import URL, headers_for

pytestmark = pytest.mark.integration


async def _bundle(flow, verify, signer, sid: str, original: bytes) -> dict:
    async with flow.db.acquire() as c:
        await make_sth(c, signer)  # STH phủ lá niêm phong: gói có sth và proof
    r = await verify.post(
        f"/verify/v1/seals/{sid}:bundle", json={"sha256": hashlib.sha256(original).hexdigest()}
    )
    assert r.status_code == 200, r.text
    return r.json()


def _claims(b: dict) -> dict[str, str]:
    res = verify_process(b)
    assert res is not None and res.ok, res
    return {c.key: c.status for c in res.claims}


async def test_bundle_carries_a_process_attestation_the_witness_accepts(flow, verify, local_signer):
    sid, original = await flow.sealed_with_file()
    b = await _bundle(flow, verify, local_signer, sid, original)
    assert verify_bundle(b, anchor_dir=None).status == "VALID"
    proc = b["process"]
    assert proc["format"] == "dxos-process/1" and proc["tree_size"] == b["sth"]["tree_size"]
    types = [s["entry"]["type"] for s in proc["steps"]]
    assert types[0] == "record.created" and "object.clean" in types and "pii.reviewed" in types
    assert types.count("task.completed") == 2 and "record.sealed" not in types
    assert all(s["entry"]["idx"] < b["inclusion"]["leaf_index"] for s in proc["steps"])
    res = verify_process(b)
    assert res is not None and res.ok, res.detail
    by = {c.key: c for c in res.claims}
    assert (by["quarantine"].status, by["quarantine"].files, by["quarantine"].proven) == ("pass", 1, 1)
    assert (by["four_eyes"].status, by["four_eyes"].approvers) == ("pass", 2)
    assert by["pii"].status == "pass" and by["ai"].status == "none"


async def test_process_never_carries_record_data_or_lineage_extras(flow, verify, local_signer):
    rid = await flow.sealed_record(data={"title": "QĐ thử", "cccd": "001099012345"})
    sid, salt = await flow.seal_id_of(rid), await flow.salt_of(rid)
    original = (FILES / "clean-text.pdf").read_bytes()
    b = await _bundle(flow, verify, local_signer, sid, original)
    text = json.dumps(b["process"], ensure_ascii=False)
    assert "001099012345" not in text and salt not in text and "QĐ thử" not in text
    types = {s["entry"]["type"] for s in b["process"]["steps"]}
    assert types.isdisjoint({"object.read", "field.revealed", "policy.denied", "upload.staged"})
    for s in b["process"]["steps"]:
        if s["entry"]["type"] in ("record.created", "record.updated", "task.completed"):
            assert s["body"] is None  # data_digest có salt: không bao giờ trả


def _detect_on(r: dict) -> None:
    r["policies"]["pii"]["document_detect"] = ["CCCD", "PHONE", "BANK_ACCOUNT"]


async def test_identical_file_from_another_record_does_not_leak_its_scan(flow, verify, local_signer):
    await flow.install_version("0.2.0", mutate=_detect_on)
    first = await flow.ready_record()  # lần đầu tệp này vào hệ thống: được dò, có lá pii.detected
    items = (await flow.api.get(f"{URL}/{first}/lineage", headers=headers_for("a1"))).json()["items"]
    assert any(i["type"] == "pii.detected" for i in items)
    sid, original = await flow.sealed_with_file()  # bản ghi sau, cùng tệp: dùng lại kết quả dò
    rid = await flow.db.fetchval("SELECT record_id::text FROM seal_requests WHERE seal_id=$1", sid)
    items = (await flow.api.get(f"{URL}/{rid}/lineage", headers=headers_for("a1"))).json()["items"]
    assert [i["type"] for i in items][0] == "record.created"
    assert all(i["type"] != "pii.detected" for i in items)
    b = await _bundle(flow, verify, local_signer, sid, original)
    assert all(s["entry"]["type"] != "pii.detected" for s in b["process"]["steps"])
    assert _claims(b)["pii"] == "pass"  # p1 vẫn rà ở chính bản ghi này


async def test_own_scan_is_attested_with_its_counts(flow, verify, local_signer):
    await flow.install_version("0.2.0", mutate=_detect_on)
    sid, original = await flow.sealed_with_file()  # tệp vào hệ thống lần đầu ở chính bản ghi này
    b = await _bundle(flow, verify, local_signer, sid, original)
    steps = [s for s in b["process"]["steps"] if s["entry"]["type"] == "pii.detected"]
    assert len(steps) == 1 and steps[0]["body"]["sha256"] == hashlib.sha256(original).hexdigest()
    assert _claims(b)["pii"] == "pass"


async def test_seal_view_stays_light_and_old_verifiers_ignore_the_section(flow, verify, local_signer):
    sid, original = await flow.sealed_with_file()
    view = (await verify.get(f"/verify/v1/seals/{sid}")).json()
    assert "process" not in view  # trang công khai không đổi (ALLOWED của test_verify_api)
    b = await _bundle(flow, verify, local_signer, sid, original)
    old = {k: v for k, v in b.items() if k != "process"}
    assert verify_bundle(old, anchor_dir=None).status == verify_bundle(b, anchor_dir=None).status == "VALID"
