# SPDX-FileCopyrightText: 2026 PSA_OVNCR
# SPDX-License-Identifier: Apache-2.0
"""Dòng đời bản ghi dựng từ sổ cái (``GET …/records/{rid}/lineage``, ``docs/pha-he.md``)."""

import pytest
from helpers.api import activate, last_event_type, running_api, tok
from helpers.flow import URL as FLOW_URL
from helpers.flow import headers_for

pytestmark = pytest.mark.integration

URL_T = "/api/v1/apps/test-app/collections/item/records"
KEYS = {"idx", "ts", "type", "about", "actor_ref", "agent", "signed", "anchored"}


@pytest.fixture
async def api(make_settings, core_dsn, core_conn, test_jwks):
    await activate(core_conn)
    async with running_api(make_settings(database_url=core_dsn)) as client:
        yield client


async def test_lineage_lists_only_this_record_in_ledger_order(api, core_conn):
    a = tok("owner_a1", "app:test-app:member")
    rid = (await api.post(URL_T, json={"title": "t"}, headers=a)).json()["id"]
    other = (await api.post(URL_T, json={"title": "khac"}, headers=a)).json()["id"]
    await api.patch(f"{URL_T}/{rid}", json={"title": "t2"}, headers={**a, "If-Match": '"1"'})
    body = (await api.get(f"{URL_T}/{rid}/lineage", headers=a)).json()
    assert body["record_id"] == rid and body["truncated"] is False
    assert [i["type"] for i in body["items"]] == ["record.created", "record.updated"]
    assert all(set(i) == KEYS and i["about"] == "record" for i in body["items"])
    idxs = [i["idx"] for i in body["items"]]
    assert idxs == sorted(idxs)
    # lá của bản ghi khác không lọt vào
    other_idx = await core_conn.fetchval(
        "SELECT idx FROM ledger_entries WHERE subject=$1 AND type='record.created'", other)
    assert other_idx not in idxs
    # không lộ băm thân lá hay băm lá, không lộ sub
    text = (await api.get(f"{URL_T}/{rid}/lineage", headers=a)).text
    assert "body_sha256" not in text and "leaf_hash" not in text and "owner_a1" not in text


async def test_lineage_unsigned_then_signed_never_anchored_without_anchor(api, core_conn):
    a = tok("owner_a1", "app:test-app:member")
    rid = (await api.post(URL_T, json={"title": "t"}, headers=a)).json()["id"]
    body = (await api.get(f"{URL_T}/{rid}/lineage", headers=a)).json()
    item = body["items"][0]
    signed_size = await core_conn.fetchval("SELECT COALESCE(MAX(tree_size), 0) FROM tree_heads")
    assert body["signed_tree_size"] == signed_size
    assert item["signed"] is (item["idx"] < signed_size)
    assert body["anchored_tree_size"] == 0 and item["anchored"] is False


async def test_lineage_needs_read_permission_same_404_and_denied_leaf(api, core_conn):   # như AT-06
    a, b = tok("owner_a1", "app:test-app:member"), tok("owner_b1", "app:test-app:member")
    rid = (await api.post(URL_T, json={"title": "t"}, headers=a)).json()["id"]
    r = await api.get(f"{URL_T}/{rid}/lineage", headers=b)
    assert r.status_code == 404
    assert await last_event_type(core_conn) == "policy.denied"
    # lá policy.denied đó không hiện trong dòng đời
    types = [i["type"] for i in (await api.get(f"{URL_T}/{rid}/lineage", headers=a)).json()["items"]]
    assert "policy.denied" not in types
    assert (await api.get(f"{URL_T}/khong-phai-uuid/lineage", headers=a)).status_code == 404


async def test_lineage_of_sealed_record_has_file_review_and_seal(flow, local_signer):
    rid = await flow.approved_record()
    row = await flow.seal_row(rid)
    r = await flow.api.get(f"{FLOW_URL}/{rid}/lineage", headers=headers_for("a1"))
    assert r.status_code == 200
    items = r.json()["items"]
    types = [i["type"] for i in items]
    assert types[0] == "record.created"
    assert "workflow.started" in types and "task.completed" in types
    files = [i["type"] for i in items if i["about"] == "file"]
    assert files[:2] == ["upload.staged", "object.clean"]
    sealed = [i for i in items if i["type"] == "record.sealed"]
    assert len(sealed) == 1 and sealed[0]["about"] == "seal" and sealed[0]["idx"] == row["leaf_index"]
    assert [i["idx"] for i in items] == sorted({i["idx"] for i in items})          # không lặp, đúng thứ tự
