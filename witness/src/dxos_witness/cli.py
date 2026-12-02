# SPDX-FileCopyrightText: 2026 PSA_OVNCR
# SPDX-License-Identifier: Apache-2.0
"""Dòng lệnh ``dxos-witness``.

    dxos-witness sync --server https://dxos.example --anchor-dir ./dxos-transparency-log --state-dir ./state
    dxos-witness verify-bundle dxos-seal-<id>.json [--anchor-dir ./dxos-transparency-log] [--file tep-goc.pdf]
                 [--issuer-domain saomai.vn [--issuer-file dxos-issuer.json]]
    dxos-witness issuer-file --server https://dxos.saomai.vn --domain saomai.vn --name "Công ty TNHH Sao Mai"

Mã thoát của ``sync``: 0 khi ``OK``/``FIRST_RUN``; 2 khi phát hiện bất thường hoặc không kiểm được.
Mã thoát của ``verify-bundle``: 0 khi ``VALID`` và khóa đã ghim từ repo neo; 3 khi ``VALID`` nhưng chưa ghim
(không có ``--anchor-dir``); 2 khi ``INVALID``, không đọc được đầu vào, hoặc gói có chứng nhận quy trình mà
chứng nhận đó không đạt (``process.py``), hoặc có ``--issuer-domain`` mà tên miền đó không công bố khóa niêm
phong của gói (``issuer.py``). Gói không có chứng nhận quy trình (gói cũ) vẫn theo ba mã trên.
"""

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

from dxos_witness.bundle import verify_bundle
from dxos_witness.issuer import (
    IssuerError,
    build_issuer_file,
    check_issuer,
    fetch_issuer,
    issuer_url,
    normalize_domain,
    parse_issuer,
)
from dxos_witness.process import ProcessResult, verify_process
from dxos_witness.sync import WitnessError, sync


def _pull(anchor_dir: Path) -> None:
    if (anchor_dir / ".git").is_dir():
        subprocess.run(["git", "-C", str(anchor_dir), "pull", "-q", "--ff-only"], check=True)  # noqa: S603, S607


def _no_duplicate_keys(pairs: list[tuple[str, object]]) -> dict:
    out: dict = {}
    for k, v in pairs:
        if k in out:
            raise ValueError(f"khóa JSON trùng: {k!r}")
        out[k] = v
    return out


def _file_sha256(path: Path) -> str:
    """SHA-256 của tệp, tính ngay tại máy này; tệp không được gửi đi đâu."""
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _verify_bundle_cmd(args: argparse.Namespace) -> int:
    try:
        bundle = json.loads(args.bundle.read_bytes().decode("utf-8"), object_pairs_hook=_no_duplicate_keys)
    except Exception as exc:  # noqa: BLE001 — fail-closed: kể cả RecursionError (JSON lồng quá sâu)
        print(f"INVALID MALFORMED: không đọc được gói {args.bundle}: {type(exc).__name__}: {exc}")
        return 2
    try:
        file_sha256 = None if args.file is None else _file_sha256(args.file)
    except OSError as exc:
        print(f"ERROR không đọc được --file {args.file}: {exc}")
        return 2
    r = verify_bundle(bundle, anchor_dir=args.anchor_dir, file_sha256=file_sha256)
    print(f"{r.status} {r.detail}")
    if r.issuer is not None:
        print(f"Niêm phong bởi: {r.issuer}")
    if r.status != "VALID":
        return 2
    proc = verify_process(bundle)
    if proc is not None:
        _print_process(proc)
        if not proc.ok:
            return 2
    if args.issuer_domain is not None and not _issuer_ok(args, bundle):
        return 2
    if not r.pinned:
        print("CẢNH BÁO: khóa chưa ghim. Kết quả chỉ cho thấy gói tự nhất quán; chạy lại với --anchor-dir")
        return 3
    return 0


_STATUS = {"pass": "ĐẠT", "warn": "LƯU Ý", "unproven": "CHƯA CHỨNG MINH", "none": "KHÔNG ÁP DỤNG"}


def _claim_text(c: dict) -> str:
    key, status = c["key"], c["status"]
    if key == "quarantine":
        return "không kèm tệp" if status == "none" else f"{c['proven']}/{c['files']} tệp có lá object.clean"
    if key == "four_eyes":
        done = f"{c['approvers']} người hoàn thành bước duyệt"
        return {"pass": f"{done}; người duyệt cuối khác người tạo và người trình",
                "unproven": "không có bước duyệt",
                "warn": "người duyệt cuối trùng người tạo, người trình hoặc là tác tử AI"}[status]
    if key == "pii":
        found = ", ".join(f"{k} {v}" for k, v in c["counts"].items())
        text = {"pass": "đã có người rà" if found else "đã dò, không phát hiện",
                "warn": "có phát hiện mà không có bước người rà",
                "none": "không có kết quả dò hay bước rà"}[status]
        return text + (f" (phát hiện: {found})" if found else "")
    names = ", ".join(c["agents"])
    return {"none": "không có bước nào do tác tử AI làm (theo nhãn của máy chủ)",
            "pass": f"tác tử {names}: người đã lưu lại nội dung trước lần trình cuối",
            "warn": f"tác tử {names}: chưa có người lưu lại trước khi trình, hoặc tác tử đã quyết"}[status]


def _print_process(p: ProcessResult) -> None:
    if not p.ok:
        print(f"QUY TRÌNH KHÔNG ĐẠT {p.detail}")
        return
    print(f"Quy trình: {p.detail}")
    for claim in p.claims:
        c = claim.as_dict()
        print(f"  [{_STATUS[c['status']]}] {c['key']}: {_claim_text(c)}")


def _issuer_ok(args: argparse.Namespace, bundle: dict) -> bool:
    """Tên miền người kiểm chọn có công bố đúng khóa seal-key của gói không (``issuer.py``)."""
    sk = bundle.get("seal_key") if isinstance(bundle.get("seal_key"), dict) else {}
    try:
        domain = normalize_domain(args.issuer_domain)
        doc = parse_issuer(args.issuer_file.read_bytes()) if args.issuer_file else fetch_issuer(domain)
    except (ValueError, OSError, IssuerError) as exc:
        print(f"TÊN MIỀN KHÔNG KIỂM ĐƯỢC {exc}")
        return False
    res = check_issuer(doc, domain=domain, seal_key_version=sk.get("version"),
                       seal_public_key=sk.get("public_key"))
    source = args.issuer_file if args.issuer_file else issuer_url(domain)
    if not res.ok:
        print(f"TÊN MIỀN KHÔNG ĐẠT {res.detail} (nguồn: {source})")
        return False
    print(f"Tên miền: {res.detail}" + (f"; tổ chức: {res.name}" if res.name else "") + f" (nguồn: {source})")
    return True


def _issuer_file_cmd(args: argparse.Namespace) -> int:
    import httpx

    try:
        r = httpx.get(f"{args.server.rstrip('/')}/verify/v1/keys", timeout=15.0)
        r.raise_for_status()
        doc = build_issuer_file(r.json(), domain=args.domain, name=args.name,
                                servers=[args.server, *args.extra_server], anchor_repo=args.anchor_repo)
    except (httpx.HTTPError, ValueError) as exc:
        print(f"ERROR không dựng được tệp công bố khóa: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(doc, ensure_ascii=False, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="dxos-witness", description="Witness độc lập cho ledger DX-OS")
    sub = parser.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sync", help="kiểm STH mới nhất so với lần trước và repo neo")
    s.add_argument("--server", required=True, help="địa chỉ DX-OS, ví dụ https://dxos.example")
    s.add_argument("--anchor-dir", required=True, type=Path, help="bản clone repo neo dxos-transparency-log")
    s.add_argument("--state-dir", required=True, type=Path, help="thư mục lưu STH đã kiểm")
    s.add_argument("--no-pull", action="store_true", help="không chạy git pull trong --anchor-dir")
    v = sub.add_parser("verify-bundle", help="kiểm ngoại tuyến gói bằng chứng niêm phong (.json)")
    v.add_argument("bundle", type=Path, help="tệp gói dxos-seal-<id>.json tải từ trang đối soát")
    v.add_argument("--anchor-dir", type=Path, default=None,
                   help="bản clone repo neo dxos-transparency-log (ghim khóa); không git pull")
    v.add_argument("--file", type=Path, default=None,
                   help="tệp gốc để đối chiếu: chỉ tính SHA-256 tại máy, không gửi đi đâu")
    v.add_argument("--issuer-domain", default=None,
                   help="tên miền BẠN biết là của tổ chức (ví dụ saomai.vn): kiểm tệp công bố khóa ở đó")
    v.add_argument("--issuer-file", type=Path, default=None,
                   help="bản đã lưu của tệp công bố khóa (không gọi mạng); cần --issuer-domain")
    f = sub.add_parser("issuer-file", help="in tệp .well-known/dxos-issuer.json để đặt lên tên miền tổ chức")
    f.add_argument("--server", required=True, help="địa chỉ DX-OS của tổ chức, ví dụ https://dxos.saomai.vn")
    f.add_argument("--domain", required=True, help="tên miền chính thức của tổ chức, ví dụ saomai.vn")
    f.add_argument("--name", required=True, help="tên tổ chức, như trong tuyên bố khóa")
    f.add_argument("--anchor-repo", default=None, help="URL repo neo công khai của tổ chức (nếu có)")
    f.add_argument("--extra-server", action="append", default=[], help="máy chủ DX-OS khác của tổ chức")
    args = parser.parse_args(argv)
    if args.cmd == "verify-bundle":
        if args.issuer_file is not None and args.issuer_domain is None:
            parser.error("--issuer-file cần --issuer-domain")
        return _verify_bundle_cmd(args)
    if args.cmd == "issuer-file":
        return _issuer_file_cmd(args)
    try:
        if not args.no_pull:
            _pull(args.anchor_dir)
        r = sync(args.server, args.anchor_dir, args.state_dir)
    except (WitnessError, subprocess.CalledProcessError) as exc:
        print(f"ERROR tree_size=? {exc}")
        return 2
    print(f"{r.status} tree_size={r.tree_size} {r.detail}")
    return 0 if r.status in ("OK", "FIRST_RUN") else 2


if __name__ == "__main__":
    sys.exit(main())
