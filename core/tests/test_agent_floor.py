# SPDX-FileCopyrightText: 2026 PSA_OVNCR
# SPDX-License-Identifier: Apache-2.0
"""Tác tử AI (``docs/tac-tu-ai.md``): nhận diện từ token, không bao giờ là quản trị, PDP chặn ``reveal_pii``
(F9), và chữ đã che dữ liệu cá nhân (``pii.masked_text``)."""

import sys
from pathlib import Path

import pytest
from dxos_core.identity.jwt import JwksVerifier, Principal
from dxos_core.pii.detect import Box
from dxos_core.pii.masked_text import MASK, mask_page, masked_text
from dxos_core.pii.ocr import OcrConfig
from dxos_core.policy.pdp import decide
from helpers.files import fixture
from helpers.manifests import manifest
from helpers.tokens import AUDIENCE, ISSUER, JWKS_URL, make_token

FAKE = Path(__file__).resolve().parent / "helpers" / "fake_tesseract.py"


@pytest.fixture
def verifier(test_jwks):
    return JwksVerifier(JWKS_URL, ISSUER, AUDIENCE)


async def test_agent_role_marks_an_agent_that_is_never_admin(verifier):
    p = await verifier.verify(make_token("svc-1", ["dxos-agent", "dxos-admin", "app:test-app:reviewer"],
                                         azp="dxos-agent-tiep-nhan"))
    assert p.is_agent is True and p.is_admin is False and p.agent_label == "dxos-agent-tiep-nhan"
    human = await verifier.verify(make_token("u1", ["dxos-admin"]))
    assert human.is_agent is False and human.is_admin is True and human.agent_label is None


async def test_agent_label_is_dropped_when_malformed(verifier):
    p = await verifier.verify(make_token("svc-1", ["dxos-agent"], azp="tên có dấu cách"))
    assert p.is_agent is True and p.agent_label is None


def test_pdp_never_reveals_pii_to_an_agent_even_with_a_reveal_role():
    m = manifest("test-app")
    role = m.policies.pii.reveal_roles[0]
    human = Principal("u", frozenset({f"app:test-app:{role}"}), False)
    agent = Principal("a", frozenset({f"app:test-app:{role}", "dxos-agent"}), False, is_agent=True)
    assert decide(human, "reveal_pii", m, "item", None).allow is True
    d = decide(agent, "reveal_pii", m, "item", None)
    assert (d.allow, d.reason) == (False, "agent_floor")
    assert decide(agent, "read", m, "item", None).allow is True             # đọc (bản che) vẫn được


# ---------------------------------------------------------------- chữ đã che
def test_text_layer_numbers_are_masked_and_the_rest_kept():
    r = masked_text(fixture("pii-fictional.pdf"), None)
    joined = "\n".join(p.text for p in r.pages)
    for digits in ("079203012345", "0912", "345 678", "1234567890123"):
        assert digits not in joined
    assert "CCCD: " + MASK * 12 in joined and "Dien thoai: " in joined and "Ho so mau" in joined
    assert r.masked_chars >= 12 + 10 + 13 and r.truncated is False and r.ocr_failed == []


def test_scanned_pages_use_ocr_and_are_masked_too():
    cfg = OcrConfig(langs="vie", command=f"{sys.executable} {FAKE}")
    r = masked_text(fixture("scanned-pii.pdf"), cfg)
    assert [(p.page, p.ocr) for p in r.pages] == [(1, True), (2, True)]
    assert all(p.text == "CCCD: " + MASK * 12 + " (hu cau)" for p in r.pages)


def test_ocr_failure_returns_an_empty_page_never_unmasked_text():
    cfg = OcrConfig(langs="vie", command=f"{sys.executable} {FAKE} --fail")
    r = masked_text(fixture("scanned-pii.pdf"), cfg)
    assert r.ocr_failed == [1, 2] and all(p.text == "" for p in r.pages)


def test_long_digit_runs_the_detector_misses_are_masked_short_numbers_kept():
    text = "So 12/QĐ-SM ngay 01/02/2026, DT ban 024 3825 1234, MST 0312345678, tien 1.500.000 dong"
    boxes: list[Box | None] = [None] * len(text)
    out, n = mask_page(text, boxes)
    assert "12/QĐ-SM" in out and "01/02/2026" in out and "1.500.000" in out
    assert "3825" not in out and "0312345678" not in out
    assert n == len("02438251234") + len("0312345678")


@pytest.mark.parametrize("pages,limit,truncated", [(1, 20, False)])
def test_limit_on_pages(pages, limit, truncated):
    r = masked_text(fixture("clean-text.pdf"), None, max_pages=limit)
    assert len(r.pages) == pages and r.truncated is truncated
    assert masked_text(fixture("pii-fictional.pdf"), None, max_pages=1).truncated is True
