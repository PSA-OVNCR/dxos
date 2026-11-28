# SPDX-FileCopyrightText: 2026 PSA_OVNCR
# SPDX-License-Identifier: Apache-2.0
"""OCR (docs/ocr.md) phải bật ở CẢ trust-core-api lẫn trust-core-worker: worker OCR khi dò dữ liệu cá nhân,
API OCR khi trả chữ đã che cho tác tử AI (``GET /api/v1/objects/{sha}/text``). Lần triển khai 27/11/2026 chỉ
đặt biến cho worker: tệp scan vẫn CLEAN nhưng API trả chữ rỗng và trợ lý không đề xuất được gì."""

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]


def test_both_core_processes_get_the_ocr_languages():
    compose = yaml.safe_load((ROOT / "deploy/compose.yaml").read_text(encoding="utf-8"))
    for name in ("trust-core-api", "trust-core-worker"):
        env = compose["services"][name]["environment"]
        assert env.get("DXOS_OCR_LANGS") == "${DXOS_OCR_LANGS-vie+eng}", name


def test_the_image_ships_tesseract_with_vietnamese():
    dockerfile = (ROOT / "core/Dockerfile").read_text(encoding="utf-8")
    assert "tesseract-ocr-vie" in dockerfile and "tesseract-ocr-eng" in dockerfile
