# SPDX-FileCopyrightText: 2026 PSA_OVNCR
# SPDX-License-Identifier: Apache-2.0
"""Ứng dụng C "Tiếp nhận văn bản đến" (``apps/van-ban-den``, ``docs/tac-tu-ai.md``): manifest khớp BPMN, trợ
lý AI chỉ
được tạo nháp, quyết định thuộc về người, và lõi không biết tên ứng dụng (AT-14)."""

from pathlib import Path

import yaml
from dxos_core.identity.jwt import Principal
from dxos_core.policy.pdp import decide
from dxos_core.registry.bpmn import check_against_manifest
from dxos_core.registry.validator import validate_manifest
from helpers import at14

ROOT = Path(__file__).resolve().parents[2]
APP = "van-ban-den"


def _manifest():
    return validate_manifest(yaml.safe_load((ROOT / f"apps/{APP}/manifest.yaml").read_text(encoding="utf-8")))


def _p(sub: str, role: str, *, agent: bool = False) -> Principal:
    roles = {f"app:{APP}:{role}"} | ({"dxos-agent"} if agent else set())
    return Principal(sub, frozenset(roles), False, is_agent=agent)


def test_manifest_and_bpmn_agree_and_the_seal_follows_the_leaders_decision():
    m = _manifest()
    assert (m.app.id, m.app.version, set(m.app.spaces)) == (APP, "1.1.0", {"P", "I"})
    pm = check_against_manifest((ROOT / f"apps/{APP}" / m.workflow.bpmn).read_bytes(), m)
    assert pm.seal_tasks == {"chi_dao"}


def test_the_ai_assistant_may_create_drafts_but_never_sees_or_decides():
    m = _manifest()
    ai = _p("ai", "tro_ly_ai", agent=True)
    assert decide(ai, "create", m, "van_ban_den", None).allow is True
    assert decide(ai, "read", m, "van_ban_den", "ai").allow is True            # bản ghi của chính nó
    assert decide(ai, "read", m, "van_ban_den", "van_thu1").allow is False     # bản ghi người khác tạo
    assert decide(ai, "reveal_pii", m, "van_ban_den", None).allow is False
    assert "tro_ly_ai" not in m.policies.pii.reveal_roles
    assert all(t.role != "tro_ly_ai" for t in m.workflow.tasks.values())
    # văn thư đọc và sửa được nháp do trợ lý tạo để trình
    vt = _p("van_thu1", "van_thu")
    assert decide(vt, "read", m, "van_ban_den", "ai").allow
    assert decide(vt, "update", m, "van_ban_den", "ai").allow


def test_the_leader_cannot_decide_without_a_summary_the_issuer_and_a_recipient():
    guards = _manifest().workflow.tasks["chi_dao"].guards
    assert {"attachments_clean", "pii_reviewed", "field_required:trich_yeu",
            "field_required:co_quan_ban_hanh", "field_required:don_vi_nhan"} <= set(guards)


def test_1_1_0_is_an_additive_upgrade_of_1_0_0_even_after_sealing():
    """Bản demo đã niêm phong hồ sơ của 1.0.0: 1.1.0 phải nâng được, giữ nguyên chính sách niêm phong."""
    import subprocess

    from dxos_core.registry.upgrade import check_upgrade

    old = subprocess.run(["git", "show", "cd63444:apps/van-ban-den/manifest.yaml"], cwd=ROOT,
                         capture_output=True, text=True)
    if old.returncode != 0:
        import pytest

        pytest.skip("không có lịch sử git (bản phân phối không kèm .git)")
    m_old = validate_manifest(yaml.safe_load(old.stdout))
    assert m_old.app.version == "1.0.0"
    check_upgrade(m_old, _manifest(), sealed_before=True)
    fields = _manifest().collections["van_ban_den"].fields
    new_fields = set(fields) - set(m_old.collections["van_ban_den"].fields)
    assert new_fields == {"lien_ket_doi_soat", "don_vi_nhan", "han_giai_quyet"}


def test_core_never_names_app_c():
    assert {"van-ban-den", "van_ban_den", "tro_ly_ai", "lanh_dao"} <= at14.identifiers(ROOT)
    assert at14.scan(ROOT) == []


def test_web_fixture_is_exactly_what_the_core_would_serve():
    """Fixture của test web = đúng thân ``GET /api/v1/apps/van-ban-den/manifest`` (không chép tay schema)."""
    import json

    from dxos_core.registry.client_view import client_view

    m = _manifest()
    pm = check_against_manifest((ROOT / f"apps/{APP}" / m.workflow.bpmn).read_bytes(), m)
    want = client_view(m, {t: sorted(v) for t, v in pm.decisions_by_task.items()})
    got = json.loads((ROOT / f"apps/{APP}/web/test/fixtures/manifest-view.json").read_text(encoding="utf-8"))
    assert got == want
