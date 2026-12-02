# SPDX-FileCopyrightText: 2026 PSA_OVNCR
# SPDX-License-Identifier: Apache-2.0
"""Tệp công bố khóa ``dxos-issuer/1`` trên tên miền của tổ chức (``dxos_witness.issuer``,
``docs/cong-bo-khoa.md``)."""

import json

import httpx
import pytest
from dxos_witness.cli import main
from dxos_witness.issuer import (
    IssuerError,
    build_issuer_file,
    check_issuer,
    fetch_issuer,
    issuer_url,
    normalize_domain,
)


@pytest.fixture
def bundle(bundle_env) -> dict:
    """Gói hợp lệ (kiểm chưa ghim) của ``BundleEnv`` trong conftest."""
    return bundle_env.bundle


def _doc(bundle: dict, **over) -> dict:
    keys = {"seal-key": {"1": bundle["seal_key"]["public_key"]}, "sth-key": {"1": "x"}}
    return {
        **build_issuer_file(
            keys, domain="SaoMai.vn.", name="Công ty TNHH Sao Mai", servers=["https://dxos.saomai.vn/"]
        ),
        **over,
    }


def _check(doc, bundle, domain="saomai.vn"):
    sk = bundle["seal_key"]
    return check_issuer(doc, domain=domain, seal_key_version=sk["version"], seal_public_key=sk["public_key"])


def test_built_file_lists_the_key_and_passes(bundle):
    doc = _doc(bundle)
    assert doc["domain"] == "saomai.vn" and doc["servers"] == ["https://dxos.saomai.vn"]
    assert doc["seal_keys"] == [{"version": 1, "public_key": bundle["seal_key"]["public_key"]}]
    r = _check(doc, bundle)
    assert (r.ok, r.code, r.name) == (True, None, "Công ty TNHH Sao Mai")


@pytest.mark.parametrize(
    "over,code",
    [
        ({"format": "dxos-issuer/2"}, "ISSUER_FORMAT"),
        ({"domain": "saomai-vn.com"}, "ISSUER_DOMAIN"),
        ({"seal_keys": []}, "ISSUER_KEY_NOT_LISTED"),
        ({"seal_keys": [{"version": 2, "public_key": "x"}]}, "ISSUER_KEY_NOT_LISTED"),
        ({"seal_keys": [{"version": True, "public_key": "x"}]}, "ISSUER_KEY_NOT_LISTED"),
        ({"seal_keys": "x"}, "ISSUER_KEY_NOT_LISTED"),
    ],
)
def test_wrong_file_fails_with_its_code(bundle, over, code):
    assert _check(_doc(bundle, **over), bundle).code == code


def test_a_lookalike_server_with_its_own_key_is_not_listed_by_the_real_domain(bundle):
    other = {
        **bundle,
        "seal_key": {**bundle["seal_key"], "public_key": "A" * 43 + "="},
    }  # khóa của máy chủ giả
    assert _check(_doc(bundle), other).code == "ISSUER_KEY_NOT_LISTED"
    assert _check(_doc(bundle), bundle, domain="saomai-vn.com").code == "ISSUER_DOMAIN"


def test_domain_rules():
    assert normalize_domain(" SaoMai.VN. ") == "saomai.vn"
    assert issuer_url("saomai.vn") == "https://saomai.vn/.well-known/dxos-issuer.json"
    for bad in ("https://saomai.vn", "saomai", "saomai.vn/x", "-a.vn", "a..vn", ""):
        with pytest.raises(ValueError):
            normalize_domain(bad)


def test_fetch_does_not_follow_redirects_and_caps_size(bundle):
    def app(req: httpx.Request) -> httpx.Response:
        if req.url.host == "redirect.vn":
            return httpx.Response(302, headers={"Location": "https://evil.vn/.well-known/dxos-issuer.json"})
        if req.url.host == "big.vn":
            return httpx.Response(200, content=b"{" + b" " * 70000 + b"}")
        if req.url.host == "dup.vn":
            return httpx.Response(200, content=b'{"format":"a","format":"b"}')
        assert str(req.url) == "https://saomai.vn/.well-known/dxos-issuer.json"
        return httpx.Response(200, json=_doc(bundle))

    with httpx.Client(transport=httpx.MockTransport(app), follow_redirects=False) as c:
        assert _check(fetch_issuer("saomai.vn", client=c), bundle).ok
        for host in ("redirect.vn", "big.vn", "dup.vn"):
            with pytest.raises(IssuerError):
                fetch_issuer(host, client=c)


def _write(tmp_path, name: str, obj) -> str:
    p = tmp_path / name
    p.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
    return str(p)


def test_cli_issuer_check_offline(tmp_path, bundle, capsys):
    b = _write(tmp_path, "goi.json", bundle)
    good = _write(tmp_path, "issuer.json", _doc(bundle))
    assert (
        main(["verify-bundle", b, "--issuer-domain", "saomai.vn", "--issuer-file", good]) == 3
    )  # đạt, chưa ghim
    out = capsys.readouterr().out
    assert "Tên miền: OK: saomai.vn công bố seal-key v1; tổ chức: Công ty TNHH Sao Mai" in out
    bad = _write(tmp_path, "issuer-bad.json", _doc(bundle, seal_keys=[]))
    assert main(["verify-bundle", b, "--issuer-domain", "saomai.vn", "--issuer-file", bad]) == 2
    assert "TÊN MIỀN KHÔNG ĐẠT ISSUER_KEY_NOT_LISTED" in capsys.readouterr().out
    assert main(["verify-bundle", b, "--issuer-domain", "https://saomai.vn", "--issuer-file", good]) == 2
    assert "TÊN MIỀN KHÔNG KIỂM ĐƯỢC" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        main(["verify-bundle", b, "--issuer-file", good])  # --issuer-file cần --issuer-domain


def test_cli_issuer_file_from_a_running_server(fake_ledger, capsys):
    assert (
        main(
            [
                "issuer-file",
                "--server",
                fake_ledger.url,
                "--domain",
                "saomai.vn",
                "--name",
                "Công ty TNHH Sao Mai",
                "--anchor-repo",
                "https://github.com/saomai/dxos-transparency-log",
            ]
        )
        == 0
    )
    doc = json.loads(capsys.readouterr().out)
    assert doc["format"] == "dxos-issuer/1" and doc["servers"] == [fake_ledger.url]
    assert doc["seal_keys"][0]["version"] == 1 and doc["anchor_repo"].endswith("dxos-transparency-log")
