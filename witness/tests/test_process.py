# SPDX-FileCopyrightText: 2026 PSA_OVNCR
# SPDX-License-Identifier: Apache-2.0
"""Chứng nhận quy trình ``dxos-process/1`` (``dxos_witness.process``) và vector dùng chung với trình duyệt.

Mỗi vector ``sdk/js/test/vectors/process/<tên>.json`` = văn bản gói (hợp lệ khi kiểm chưa ghim) + kết quả kỳ
vọng của ``verify_process`` (``ok``, ``code``, ``claims``). ``sdk/js/test/process.test.ts`` chạy cùng các
vector
và phải ra đúng như vậy. Khóa sinh từ hạt giống, chữ ký ed25519 tất định: dựng lại ra đúng từng byte.
Sinh lại: ``DXOS_WRITE_VECTORS=1 python -m pytest witness/tests/test_process.py``.
"""

import base64
import copy
import hashlib
import json
import os
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from dxos_proof.canonical import canonical_bytes
from dxos_proof.merkle import inclusion_proof, root
from dxos_witness.bundle import verify_bundle
from dxos_witness.cli import _no_duplicate_keys, main
from dxos_witness.process import verify_process

VEC_DIR = Path(__file__).resolve().parents[2] / "sdk" / "js" / "test" / "vectors" / "process"
APP = "van-ban-den"
RECORD = "0b9f6c1e-4c39-4f61-9b2a-3a1d7f6e0c55"
OTHER = "7d1e2f3a-0000-4000-8000-000000000001"
UPLOAD = "5c8a1b2d-1111-4222-8333-444455556666"
FILE = "bản scan công văn đến".encode()
SHA = hashlib.sha256(FILE).hexdigest()
SEAL_ID = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
AGENT, CLERK, LEADER, AUTHOR, HEAD = ("a" * 64, "c" * 64, "d" * 64, "e" * 64, "f" * 64)
LABEL = "dxos-agent-tiep-nhan"


def _key(tag: str) -> Ed25519PrivateKey:
    return Ed25519PrivateKey.from_private_bytes(
        hashlib.sha256(f"dxos-process-vectors/{tag}".encode()).digest()
    )


def _b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")


def _pub(sk: Ed25519PrivateKey) -> str:
    return _b64(sk.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw))


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _flip_hex(h: str) -> str:
    return ("0" if h[0] != "0" else "1") + h[1:]


CLEAN_BODY = {"upload_id": UPLOAD, "sha256": SHA, "size": len(FILE), "record_id": RECORD}
PII_BODY = {"sha256": SHA, "counts": {"CCCD": 1, "PHONE": 1}, "detector": "dxos-pii/1"}


def step(
    type_: str,
    actor: str | None = None,
    *,
    subject: str = RECORD,
    body: dict | None = None,
    app: str = APP,
    include: bool = True,
) -> dict:
    return {"type": type_, "actor": actor, "subject": subject, "body": body, "app": app, "include": include}


CLEAN = step("object.clean", subject=UPLOAD, body=CLEAN_BODY)
PII = step("pii.detected", subject=SHA, body=PII_BODY, app=None)  # như pii/job.py: không gắn app
APP_C = [
    step("record.created", AGENT),
    CLEAN,
    PII,
    step("record.updated", AGENT),
    step("record.updated", CLERK),
    step("workflow.started", CLERK),
    step("pii.reviewed", CLERK),
    step("task.completed", LEADER),
    step("workflow.completed", LEADER),
]
APP_A = [
    step("record.created", AUTHOR),
    CLEAN,
    step("pii.detected", subject=SHA, body={**PII_BODY, "counts": {}}, app=APP),
    step("workflow.started", AUTHOR),
    step("task.completed", HEAD),
    step("task.completed", LEADER),
    step("workflow.completed", LEADER),
]


def build(steps: list[dict], *, agents: dict | None = None, after_seal: list[dict] | None = None) -> dict:
    """Gói hợp lệ (STH đã neo = STH của gói) với ``steps`` ở idx 0.., lá niêm phong ngay sau, rồi
    ``after_seal`` và hai lá của bản ghi khác. ``process.steps`` gồm các bước ``include`` (kể cả bước sau
    niêm phong)."""
    seal_sk, sth_sk = _key("seal-key"), _key("sth-key")
    payload = {
        "seal_id": SEAL_ID,
        "app_id": APP,
        "record_id": RECORD,
        "record_digest": _sha(b"digest"),
        "attachments": [SHA],
        "issued_at": "2026-11-30T09:00:00Z",
        "public_fields": {"so_ky_hieu": "12/UBND-VP"},
        "key_version": 1,
    }
    seal_body = {"seal_id": SEAL_ID, "payload_sha256": _sha(canonical_bytes(payload))}
    specs = [
        *steps,
        {"seal": True},
        *(after_seal or []),
        step("record.created", AUTHOR, subject=OTHER, include=False),
        step("record.updated", AUTHOR, subject=OTHER, include=False),
    ]
    entries, chosen, seal_idx = [], [], None
    for i, s in enumerate(specs):
        if s.get("seal"):
            seal_idx = i
            e = {
                "idx": i,
                "ts": f"2026-11-30T08:59:{i:02d}Z",
                "type": "record.sealed",
                "app_id": APP,
                "subject": SEAL_ID,
                "actor_ref": None,
                "body_sha256": _sha(canonical_bytes(seal_body)),
            }
        else:
            body_sha = (
                _sha(canonical_bytes(s["body"])) if s["body"] is not None else _sha(f"body-{i}".encode())
            )
            e = {
                "idx": i,
                "ts": f"2026-11-30T08:{i:02d}:00Z",
                "type": s["type"],
                "app_id": s["app"],
                "subject": s["subject"],
                "actor_ref": s["actor"],
                "body_sha256": body_sha,
            }
            if s["include"]:
                chosen.append((e, copy.deepcopy(s["body"])))
        entries.append(e)
    leaves = [canonical_bytes(e) for e in entries]
    size = len(leaves)
    th = {"tree_size": size, "root_hash": root(leaves).hex(), "ts": "2026-11-30T09:05:00Z", "key_version": 1}
    th["signature"] = _b64(sth_sk.sign(canonical_bytes(th)))
    statement = {
        "format": "dxos-key-statement/1",
        "key": "seal-key",
        "version": 1,
        "serial": "seal-key/v1",
        "issuer": {"name": "UBND xã Thử", "id": None},
        "algorithm": "ed25519",
        "public_key": _pub(seal_sk),
        "valid_from": "2026-11-01T00:00:00Z",
        "valid_until": "2036-10-30T00:00:00Z",
        "purpose": "Niêm phong (thử)",
        "policy_url": None,
    }
    return {
        "format": "dxos-seal-bundle/1",
        "status": "VALID",
        "payload": payload,
        "signature": _b64(seal_sk.sign(canonical_bytes(payload))),
        "seal_key": {"version": 1, "public_key": _pub(seal_sk), "statement": statement},
        "ledger": {"entry": copy.deepcopy(entries[seal_idx]), "body": seal_body},
        "inclusion": {
            "leaf_index": seal_idx,
            "tree_size": size,
            "proof": [p.hex() for p in inclusion_proof(seal_idx, leaves)],
        },
        "sth": th,
        "sth_keys": {"1": _pub(sth_sk)},
        "anchored": {
            "sth": copy.deepcopy(th),
            "repo": "https://github.com/x/dxos-transparency-log",
            "commit_sha": "c" * 40,
            "consistency": [],
        },
        "generated_at": "2026-11-30T10:00:00Z",
        "process": {
            "format": "dxos-process/1",
            "tree_size": size,
            "steps": [
                {
                    "entry": copy.deepcopy(e),
                    "body": b,
                    "proof": [p.hex() for p in inclusion_proof(e["idx"], leaves)],
                }
                for e, b in chosen
            ],
            "agents": {AGENT: LABEL} if agents is None else agents,
        },
    }


def _claims(
    q=("pass", 1, 1), f=("pass", 1), p=("pass", {"CCCD": 1, "PHONE": 1}), a=("pass", [LABEL])
) -> list:
    return [
        {
            "key": "quarantine",
            "status": q[0],
            "files": q[1],
            "proven": q[2],
            "approvers": 0,
            "counts": {},
            "agents": [],
        },
        {
            "key": "four_eyes",
            "status": f[0],
            "files": 0,
            "proven": 0,
            "approvers": f[1],
            "counts": {},
            "agents": [],
        },
        {"key": "pii", "status": p[0], "files": 0, "proven": 0, "approvers": 0, "counts": p[1], "agents": []},
        {"key": "ai", "status": a[0], "files": 0, "proven": 0, "approvers": 0, "counts": {}, "agents": a[1]},
    ]


def _ok(claims: list) -> dict:
    return {"ok": True, "code": None, "claims": claims}


def _bad(code: str) -> dict:
    return {"ok": False, "code": code, "claims": []}


def _mut(fn):
    def apply(b: dict) -> dict:
        fn(b)
        return b

    return apply


def _set_step(i: int, **kv):
    return _mut(lambda b: b["process"]["steps"][i].update(kv))


CASES = {  # tên: (gói, kỳ vọng)
    "ok-app-c": (lambda: build(APP_C), _ok(_claims())),
    "ok-app-a": (
        lambda: build(APP_A, agents={}),
        _ok(_claims(f=("pass", 2), p=("pass", {}), a=("none", []))),
    ),
    "ai-not-confirmed": (
        lambda: build([*APP_C[:4], step("workflow.started", CLERK), *APP_C[6:]]),
        _ok(_claims(a=("warn", [LABEL]))),
    ),
    "ai-wrote-after-human": (
        lambda: build([*APP_C[:3], step("record.updated", CLERK), step("record.updated", AGENT), *APP_C[5:]]),
        _ok(_claims(a=("warn", [LABEL]))),
    ),
    "ai-decided": (
        lambda: build([*APP_C[:5], step("workflow.started", AGENT), *APP_C[6:]]),
        _ok(_claims(a=("warn", [LABEL]))),
    ),
    "self-approval": (
        lambda: build([*APP_A[:4], step("task.completed", AUTHOR), APP_A[6]], agents={}),
        _ok(_claims(f=("warn", 1), p=("pass", {}), a=("none", []))),
    ),
    "no-approval-step": (
        lambda: build([*APP_A[:4], APP_A[6]], agents={}),
        _ok(_claims(f=("unproven", 0), p=("pass", {}), a=("none", []))),
    ),
    "pii-found-not-reviewed": (
        lambda: build([*APP_C[:6], *APP_C[7:]]),
        _ok(_claims(p=("warn", {"CCCD": 1, "PHONE": 1}))),
    ),
    "no-pii-result": (
        lambda: build([APP_A[0], APP_A[1], *APP_A[3:]], agents={}),
        _ok(_claims(f=("pass", 2), p=("none", {}), a=("none", []))),
    ),
    "quarantine-unproven": (
        lambda: build([APP_A[0], *APP_A[3:]], agents={}),
        _ok(_claims(q=("unproven", 1, 0), f=("pass", 2), p=("none", {}), a=("none", []))),
    ),
    "absent": (lambda: _mut(lambda b: b.pop("process"))(build(APP_C)), None),
    "format-wrong": (
        lambda: _mut(lambda b: b["process"].update(format="dxos-process/2"))(build(APP_C)),
        _bad("PROCESS_FORMAT"),
    ),
    "tree-size-wrong": (
        lambda: _mut(lambda b: b["process"].update(tree_size=3))(build(APP_C)),
        _bad("PROCESS_TREE"),
    ),
    "tampered-proof": (
        lambda: _mut(
            lambda b: b["process"]["steps"][7]["proof"].__setitem__(
                0, _flip_hex(b["process"]["steps"][7]["proof"][0])
            )
        )(build(APP_C)),
        _bad("PROCESS_INCLUSION"),
    ),
    "tampered-actor": (
        lambda: _mut(lambda b: b["process"]["steps"][7]["entry"].update(actor_ref=CLERK))(build(APP_C)),
        _bad("PROCESS_INCLUSION"),
    ),
    "tampered-body": (
        lambda: _mut(lambda b: b["process"]["steps"][2]["body"]["counts"].update(CCCD=0))(build(APP_C)),
        _bad("PROCESS_BODY"),
    ),
    "step-after-seal": (
        lambda: build(APP_C, after_seal=[step("record.updated", CLERK)]),
        _bad("PROCESS_ORDER"),
    ),
    "foreign-record": (
        lambda: build([*APP_C[:4], step("record.updated", CLERK, subject=OTHER), *APP_C[4:]]),
        _bad("PROCESS_LINK"),
    ),
    "foreign-app": (
        lambda: build([*APP_C[:4], step("record.updated", CLERK, app="chung-nhan"), *APP_C[5:]]),
        _bad("PROCESS_LINK"),
    ),
    "pii-scan-of-other-app": (
        lambda: build(
            [APP_C[0], CLEAN, step("pii.detected", subject=SHA, body=PII_BODY, app="chung-nhan"), *APP_C[3:]]
        ),
        _bad("PROCESS_LINK"),
    ),
    "shared-scan-before-upload": (lambda: build([APP_C[0], PII, CLEAN, *APP_C[3:]]), _bad("PROCESS_LINK")),
    "clean-without-body": (
        lambda: build([APP_C[0], step("object.clean", subject=UPLOAD), *APP_C[2:]]),
        _bad("PROCESS_LINK"),
    ),
    "type-not-allowed": (
        lambda: build([*APP_C[:3], step("object.read", CLERK, subject=SHA), *APP_C[3:]]),
        _bad("PROCESS_TYPE"),
    ),
    "no-record-created": (lambda: build(APP_C[1:]), _bad("PROCESS_RECORD")),
    "entry-extra-field": (
        lambda: _set_step(0, entry={**build(APP_C)["process"]["steps"][0]["entry"], "x": 1})(build(APP_C)),
        _bad("PROCESS_MALFORMED"),
    ),
    "unordered": (
        lambda: _mut(lambda b: b["process"]["steps"].reverse())(build(APP_C)),
        _bad("PROCESS_ORDER"),
    ),
}


def _result(bundle: dict) -> dict | None:
    r = verify_process(bundle)
    if r is None:
        return None
    return {"ok": r.ok, "code": r.code, "claims": [c.as_dict() for c in r.claims]}


def anchor_files(bundle: dict) -> dict[str, str]:
    """Repo neo khớp gói (base64 từng tệp, như vector của test_web_vectors): để cổng đối soát kiểm có ghim."""
    sk = bundle["seal_key"]
    files = {
        "keys/seal-key/v1.pub": (sk["public_key"] + "\n").encode(),
        "keys/sth-key/v1.pub": (bundle["sth_keys"]["1"] + "\n").encode(),
        "keys/seal-key/v1.json": canonical_bytes(sk["statement"]) + b"\n",
        f"sth/{bundle['anchored']['sth']['tree_size']:012d}.json": canonical_bytes(bundle["anchored"]["sth"]),
    }
    return {k: base64.b64encode(v).decode("ascii") for k, v in sorted(files.items())}


@pytest.mark.parametrize("name", sorted(CASES))
def test_process_vector(name, tmp_path):
    make, expected = CASES[name]
    bundle = make()
    text = json.dumps(bundle, ensure_ascii=False, separators=(",", ":"))
    parsed = json.loads(text, object_pairs_hook=_no_duplicate_keys)
    files = anchor_files(bundle)
    for rel, data in files.items():
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_bytes(base64.b64decode(data))
    for anchor in (None, tmp_path):  # phần niêm phong luôn hợp lệ, có ghim lẫn chưa: chỉ mục process bị thử
        v = verify_bundle(parsed, anchor_dir=anchor)
        assert v.ok, v.detail
    assert _result(parsed) == expected
    vec = {"bundle_text": text, "anchor_files": files, "expected": expected}
    out = VEC_DIR / f"{name}.json"
    if os.environ.get("DXOS_WRITE_VECTORS") == "1":
        VEC_DIR.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(vec, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    assert out.is_file(), f"thiếu {out}; sinh bằng DXOS_WRITE_VECTORS=1"
    assert json.loads(out.read_text(encoding="utf-8")) == vec, (
        f"{out.name} cũ; sinh lại bằng DXOS_WRITE_VECTORS=1"
    )


def test_no_stray_process_vectors():
    assert {p.stem for p in VEC_DIR.glob("*.json")} == set(CASES)


def test_never_raises_on_garbage():
    base = build(APP_C)
    for garbage in (
        1,
        "x",
        [],
        {"format": "dxos-process/1"},
        {"format": "dxos-process/1", "tree_size": True},
        {**base["process"], "steps": [None]},
        {**base["process"], "agents": {"k": 1}},
    ):
        r = verify_process({**base, "process": garbage})
        assert r is not None and not r.ok and r.code.startswith("PROCESS_")
    assert verify_process({**base, "sth": None}).code == "PROCESS_MALFORMED"


def _write(tmp_path: Path, bundle: dict) -> Path:
    p = tmp_path / "goi.json"
    p.write_text(json.dumps(bundle, ensure_ascii=False), encoding="utf-8")
    return p


def test_cli_prints_claims_and_fails_on_bad_process(tmp_path, capsys):
    assert main(["verify-bundle", str(_write(tmp_path, build(APP_C)))]) == 3  # hợp lệ, chưa ghim
    out = capsys.readouterr().out
    assert "Quy trình: OK: 9 bước" in out and "[ĐẠT] ai: tác tử dxos-agent-tiep-nhan" in out
    assert "(phát hiện: CCCD 1, PHONE 1)" in out
    assert main(["verify-bundle", str(_write(tmp_path, CASES["tampered-body"][0]()))]) == 2
    assert "QUY TRÌNH KHÔNG ĐẠT PROCESS_BODY" in capsys.readouterr().out


def test_cli_old_bundle_without_process_is_unchanged(tmp_path, capsys):
    assert main(["verify-bundle", str(_write(tmp_path, CASES["absent"][0]()))]) == 3
    assert "Quy trình" not in capsys.readouterr().out
