# SPDX-FileCopyrightText: 2026 PSA_OVNCR
# SPDX-License-Identifier: Apache-2.0
"""Kiểm **chứng nhận quy trình** ``dxos-process/1`` trong gói niêm phong (``docs/pha-he.md``, mục "Chứng nhận
quy trình"). Chỉ gọi sau khi ``verify_bundle`` đã cho ``VALID``: mục này dựa vào ``sth`` (đã kiểm chữ ký và
neo) và ``payload`` (đã kiểm chữ ký) của chính gói.

Các bước, bước đầu tiên sai → ``ok=False`` kèm mã:

1. ``process`` phải là object, ``format == "dxos-process/1"`` → ``PROCESS_FORMAT``; ``tree_size`` phải bằng
   ``sth.tree_size`` → ``PROCESS_TREE``; ``steps`` là mảng, ``agents`` là object ``{actor_ref: nhãn}``.
2. Mỗi bước: ``entry`` đúng 7 trường của lá (sai → ``PROCESS_MALFORMED``); loại thuộc danh sách →
   ``PROCESS_TYPE``; ``idx`` tăng dần và nhỏ hơn lá niêm phong → ``PROCESS_ORDER``; ``app_id`` là app của
   niêm phong (riêng ``pii.detected`` được là null: kết quả dò dùng chung giữa các app) → ``PROCESS_LINK``;
   inclusion proof trong ``sth`` → ``PROCESS_INCLUSION``; ``body`` (nếu có) khớp ``body_sha256`` →
   ``PROCESS_BODY``.
3. Nối với niêm phong (``PROCESS_LINK``): lá của bản ghi có ``subject == payload.record_id``; ``object.clean``
   phải có ``body`` với ``upload_id == subject`` và ``record_id`` của niêm phong; ``pii.detected`` phải có
   ``body`` với ``sha256 == subject``, tệp thuộc niêm phong và lần dò đứng sau ``object.clean`` của chính bản
   ghi cho tệp đó. Đúng một ``record.created`` và nó đứng đầu → ``PROCESS_RECORD``.
4. Bốn kết luận (``claims``), mỗi cái ``pass`` / ``warn`` / ``unproven`` / ``none``:
   ``quarantine`` (mọi tệp trong niêm phong có lá ``object.clean``), ``four_eyes`` (người xong bước duyệt
   cuối khác người tạo và người trình), ``pii`` (có bước người rà; hoặc đã dò mà không phát hiện), ``ai``
   (sau lần ghi cuối của tác tử có một người lưu lại trước lần trình cuối; tác tử không làm bước quyết định).
   Nhãn tác tử AI do máy chủ khai (``agents``), không phải bằng chứng mật mã.

``sdk/js/src/proof/process.ts`` dịch đúng từng bước này; vector dùng chung ở ``sdk/js/test/vectors/process/``.
"""

import re
from dataclasses import dataclass, field
from typing import Any, NoReturn

from dxos_proof.canonical import canonical_bytes, sha256_hex
from dxos_proof.merkle import leaf_hash, verify_inclusion

PROCESS_FORMAT = "dxos-process/1"
ENTRY_FIELDS = ("idx", "ts", "type", "app_id", "subject", "actor_ref", "body_sha256")
RECORD_TYPES = frozenset(
    {
        "record.created",
        "record.updated",
        "workflow.started",
        "task.completed",
        "workflow.completed",
        "pii.reviewed",
    }
)
STEP_TYPES = RECORD_TYPES | {"object.clean", "pii.detected"}
DECISION_TYPES = frozenset({"workflow.started", "task.completed", "workflow.completed", "pii.reviewed"})
WRITE_TYPES = frozenset({"record.created", "record.updated"})
_HEX64 = re.compile(r"[0-9a-f]{64}")


@dataclass(frozen=True)
class Claim:
    key: str  # quarantine | four_eyes | pii | ai
    status: str  # pass | warn | unproven | none
    files: int = 0
    proven: int = 0
    approvers: int = 0
    counts: dict[str, int] = field(default_factory=dict)
    agents: tuple[str, ...] = ()

    def as_dict(self) -> dict[str, Any]:
        return {
            "key": self.key,
            "status": self.status,
            "files": self.files,
            "proven": self.proven,
            "approvers": self.approvers,
            "counts": dict(sorted(self.counts.items())),
            "agents": list(self.agents),
        }


@dataclass(frozen=True)
class ProcessResult:
    ok: bool
    code: str | None
    detail: str
    steps: int = 0
    claims: tuple[Claim, ...] = ()


class _Fail(Exception):
    def __init__(self, code: str, detail: str) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code


def _fail(code: str, detail: str) -> NoReturn:
    raise _Fail(code, detail)


def _is_int(v: Any) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def _hex_list(v: Any, name: str) -> list[bytes]:
    if not isinstance(v, list) or not all(isinstance(x, str) and _HEX64.fullmatch(x) for x in v):
        _fail("PROCESS_MALFORMED", f"{name} phải là mảng các chuỗi 64 hex thường")
    return [bytes.fromhex(x) for x in v]


def _entry(v: Any, i: int) -> dict:
    name = f"steps[{i}].entry"
    if not isinstance(v, dict) or set(v) != set(ENTRY_FIELDS):
        _fail("PROCESS_MALFORMED", f"{name} phải có đúng các trường {', '.join(ENTRY_FIELDS)}")
    ok = (
        _is_int(v["idx"])
        and v["idx"] >= 0
        and isinstance(v["ts"], str)
        and isinstance(v["type"], str)
        and (v["app_id"] is None or isinstance(v["app_id"], str))
        and isinstance(v["subject"], str)
        and (v["actor_ref"] is None or isinstance(v["actor_ref"], str))
        and isinstance(v["body_sha256"], str)
        and _HEX64.fullmatch(v["body_sha256"]) is not None
    )
    if not ok:
        _fail("PROCESS_MALFORMED", f"{name} sai kiểu trường")
    return v


def verify_process(bundle: dict) -> ProcessResult | None:
    """``None`` khi gói không có mục ``process``. Không bao giờ ném ngoại lệ."""
    if not isinstance(bundle, dict) or bundle.get("process") is None:
        return None
    try:
        return _verify(bundle)
    except _Fail as exc:
        return ProcessResult(False, exc.code, str(exc))
    except Exception as exc:  # noqa: BLE001 — fail-closed
        return ProcessResult(False, "PROCESS_MALFORMED", f"PROCESS_MALFORMED: {type(exc).__name__}: {exc}")


def _verify(b: dict) -> ProcessResult:  # noqa: C901, PLR0912, PLR0915 — dịch thẳng các bước ở docstring module
    proc = b["process"]
    if not isinstance(proc, dict) or proc.get("format") != PROCESS_FORMAT:
        _fail("PROCESS_FORMAT", f"process.format phải là {PROCESS_FORMAT}")
    sth, payload, inclusion = b.get("sth"), b.get("payload"), b.get("inclusion")
    if not isinstance(sth, dict) or not isinstance(payload, dict) or not isinstance(inclusion, dict):
        _fail("PROCESS_MALFORMED", "gói thiếu sth, payload hoặc inclusion")
    size = sth.get("tree_size")
    if not _is_int(proc.get("tree_size")) or proc.get("tree_size") != size:
        _fail("PROCESS_TREE", f"process.tree_size {proc.get('tree_size')!r} khác sth.tree_size {size!r}")
    root = bytes.fromhex(sth["root_hash"])
    seal_leaf = inclusion.get("leaf_index")
    record_id, app_id = payload.get("record_id"), payload.get("app_id")
    attachments = payload.get("attachments")
    if not _is_int(seal_leaf) or not isinstance(record_id, str) or not isinstance(attachments, list):
        _fail(
            "PROCESS_MALFORMED", "gói thiếu inclusion.leaf_index, payload.record_id hay payload.attachments"
        )
    steps_raw, agents_raw = proc.get("steps"), proc.get("agents")
    if not isinstance(steps_raw, list):
        _fail("PROCESS_MALFORMED", "process.steps phải là mảng")
    if not isinstance(agents_raw, dict) or not all(
        isinstance(k, str) and _HEX64.fullmatch(k) and isinstance(v, str) for k, v in agents_raw.items()
    ):
        _fail("PROCESS_MALFORMED", "process.agents phải là object {actor_ref: nhãn}")
    agents: dict[str, str] = agents_raw

    steps: list[tuple[dict, dict | None]] = []
    prev = -1
    own_clean: dict[str, int] = {}
    for i, s in enumerate(steps_raw):
        if not isinstance(s, dict) or set(s) != {"entry", "body", "proof"}:
            _fail("PROCESS_MALFORMED", f"steps[{i}] phải có đúng entry, body, proof")
        e = _entry(s["entry"], i)
        body = s["body"]
        if body is not None and not isinstance(body, dict):
            _fail("PROCESS_MALFORMED", f"steps[{i}].body phải là object hoặc null")
        if e["type"] not in STEP_TYPES:
            _fail("PROCESS_TYPE", f"steps[{i}] có loại {e['type']!r} không thuộc chứng nhận quy trình")
        if not (prev < e["idx"] < seal_leaf):
            _fail(
                "PROCESS_ORDER", f"steps[{i}].idx {e['idx']} phải tăng dần, nhỏ hơn lá niêm phong {seal_leaf}"
            )
        prev = e["idx"]
        # Lá pii.detected không gắn app (kết quả dò dùng chung giữa các app): app_id null hoặc app của niêm
        # phong.
        if e["app_id"] != app_id and not (e["type"] == "pii.detected" and e["app_id"] is None):
            _fail("PROCESS_LINK", f"steps[{i}] thuộc app {e['app_id']!r}, không phải app của niêm phong")
        proof = _hex_list(s["proof"], f"steps[{i}].proof")
        if not verify_inclusion(leaf_hash(canonical_bytes(e)), e["idx"], size, proof, root):
            _fail("PROCESS_INCLUSION", f"inclusion proof của lá {e['idx']} trong cây {size} không hợp lệ")
        if body is not None and sha256_hex(canonical_bytes(body)) != e["body_sha256"]:
            _fail("PROCESS_BODY", f"body của lá {e['idx']} không khớp body_sha256")
        t = e["type"]
        if t in RECORD_TYPES and e["subject"] != record_id:
            _fail("PROCESS_LINK", f"lá {e['idx']} ({t}) không thuộc bản ghi của niêm phong")
        if t == "object.clean":
            if (
                body is None
                or body.get("upload_id") != e["subject"]
                or body.get("record_id") != record_id
                or not isinstance(body.get("sha256"), str)
            ):
                _fail("PROCESS_LINK", f"lá {e['idx']} (object.clean) không nối được với tệp của bản ghi")
            own_clean.setdefault(body["sha256"], e["idx"])
        if t == "pii.detected":
            counts = body.get("counts") if body is not None else None
            first = own_clean.get(e["subject"])
            if (
                body is None
                or body.get("sha256") != e["subject"]
                or e["subject"] not in attachments
                or first is None
                or not isinstance(counts, dict)
                or not all(isinstance(k, str) and _is_int(v) and v >= 0 for k, v in counts.items())
            ):
                _fail("PROCESS_LINK", f"lá {e['idx']} (pii.detected) không phải lần dò tệp của bản ghi này")
        steps.append((e, body))
    created = [e for e, _ in steps if e["type"] == "record.created"]
    if len(created) != 1 or steps[0][0]["type"] != "record.created":
        _fail("PROCESS_RECORD", "chứng nhận phải có đúng một lá record.created, đứng đầu")
    claims = (
        _quarantine(steps, attachments),
        _four_eyes(steps, agents),
        _pii(steps, agents),
        _ai(steps, agents),
    )
    return ProcessResult(True, None, f"OK: {len(steps)} bước trong cây {size}", len(steps), claims)


# ---------------------------------------------------------------- kết luận
def _quarantine(steps: list[tuple[dict, dict | None]], attachments: list) -> Claim:
    if not attachments:
        return Claim("quarantine", "none")
    clean = {body["sha256"] for e, body in steps if e["type"] == "object.clean" and body is not None}
    proven = sum(1 for a in attachments if a in clean)
    return Claim(
        "quarantine",
        "pass" if proven == len(attachments) else "unproven",
        files=len(attachments),
        proven=proven,
    )


def _four_eyes(steps: list[tuple[dict, dict | None]], agents: dict[str, str]) -> Claim:
    tasks = [e for e, _ in steps if e["type"] == "task.completed"]
    if not tasks:
        return Claim("four_eyes", "unproven")
    approvers = {e["actor_ref"] for e in tasks if e["actor_ref"]}
    creator = steps[0][0]["actor_ref"]
    submitters = {e["actor_ref"] for e, _ in steps if e["type"] == "workflow.started"}
    final = tasks[-1]["actor_ref"]
    bad = final is None or final == creator or final in submitters or final in agents
    return Claim("four_eyes", "warn" if bad else "pass", approvers=len(approvers))


def _pii(steps: list[tuple[dict, dict | None]], agents: dict[str, str]) -> Claim:
    counts: dict[str, int] = {}
    detected = False
    for e, body in steps:
        if e["type"] == "pii.detected" and body is not None:
            detected = True
            for k, v in body["counts"].items():
                counts[k] = counts.get(k, 0) + v
    reviewed = any(
        e["type"] == "pii.reviewed" and e["actor_ref"] and e["actor_ref"] not in agents for e, _ in steps
    )
    found = sum(counts.values()) > 0
    if reviewed:
        status = "pass"
    elif found:
        status = "warn"
    elif detected:
        status = "pass"
    else:
        status = "none"
    return Claim("pii", status, counts=counts)


def _ai(steps: list[tuple[dict, dict | None]], agents: dict[str, str]) -> Claim:
    mine = [e for e, _ in steps if e["actor_ref"] in agents]
    labels = tuple(sorted({agents[e["actor_ref"]] for e in mine}))
    if not mine:
        return Claim("ai", "none")
    if any(e["type"] in DECISION_TYPES for e in mine):
        return Claim("ai", "warn", agents=labels)
    writes = [e["idx"] for e in mine if e["type"] in WRITE_TYPES]
    if not writes:
        return Claim("ai", "pass", agents=labels)
    last_write = max(writes)
    starts = [e["idx"] for e, _ in steps if e["type"] == "workflow.started"]
    last_start = max(starts) if starts else -1
    confirmed = any(
        e["type"] == "record.updated"
        and e["actor_ref"]
        and e["actor_ref"] not in agents
        and last_write < e["idx"] < last_start
        for e, _ in steps
    )
    return Claim("ai", "pass" if confirmed else "warn", agents=labels)
