# SPDX-FileCopyrightText: 2026 PSA_OVNCR
# SPDX-License-Identifier: Apache-2.0
"""Cấu hình trust-core, đọc từ biến môi trường tiền tố ``DXOS_``.

Bí mật (khóa S3, token OpenBao, khóa HMAC) không đặt trong biến môi trường mà
đọc từ tệp (Docker secret ở ``/run/secrets/...``); Settings chỉ giữ đường dẫn.
"""

import re
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Tên tổ chức mặc định: còn giá trị này thì lõi từ chối niêm phong (spec 25.3), để tên giữ chỗ không bị ghi
# vĩnh viễn vào tuyên bố khóa chỉ-thêm. dxos_core.seal.keys dùng lại hằng này.
ORG_NAME_DEFAULT = "Tổ chức chưa cấu hình"
MAX_OTS_CALENDARS = 8


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="DXOS_", extra="ignore")

    database_url: str
    s3_endpoint: str
    s3_access_key_file: Path
    s3_secret_key_file: Path
    s3_bucket_staging: str = "dxos-staging"
    s3_bucket_objects: str = "dxos-objects"
    s3_bucket_quarantine: str = "dxos-quarantine"
    clamd_host: str = "clamav"
    clamd_port: int = 3310
    openbao_addr: str = "http://openbao:8200"
    openbao_token_file: Path
    keycloak_issuer: str
    keycloak_jwks_url: str
    jwt_audience: str = "dxos-api"
    # Installer (Plan 02 Task 11): service account dxos-installer tạo realm role app:<id>:<role> khi admin
    # duyệt app.
    # Không đặt installer_client_secret_file thì duyệt app trả 503 (keycloak_admin_from_settings trả None).
    keycloak_token_url: str = "http://keycloak:8080/auth/realms/dxos/protocol/openid-connect/token"  # noqa: S105 (URL, không phải mật khẩu)
    keycloak_admin_url: str = "http://keycloak:8080/auth/admin/realms/dxos"
    installer_client_id: str = "dxos-installer"
    installer_client_secret_file: Path | None = None
    # Bốn mắt khi duyệt app (P2-D21): người duyệt phải khác người nộp. Chỉ bật cho demo một người
    # (DXOS_ALLOW_SELF_APPROVAL=true); khi đó lá app.installed ghi self_approved: true.
    allow_self_approval: bool = False
    actor_hmac_key_file: Path
    anchor_repo_dir: Path
    max_upload_mb_default: int = 15
    # Neo STH (Task 16). Không đặt anchor_remote thì không neo (stack vẫn chạy, STH vẫn ký).
    anchor_remote: str | None = None
    anchor_git_ssh_command: str = (
        "ssh -i /run/secrets/anchor-deploy-key -o IdentitiesOnly=yes -o BatchMode=yes"
        " -o ConnectTimeout=15 -o ServerAliveInterval=15 -o ServerAliveCountMax=4"
        " -o StrictHostKeyChecking=accept-new -o UserKnownHostsFile=/var/lib/dxos/anchor-known-hosts")
    # Flowable REST (Plan 02 Task 4). Không đặt flowable_password_file thì mọi thao tác workflow trả 503.
    flowable_url: str = "http://flowable:8080/flowable-rest/service"
    flowable_user: str = "rest-admin"
    flowable_password_file: Path | None = None
    # Múi giờ tính năm cho số văn bản đánh lại theo năm (spec 25.4). Biến môi trường DXOS_TIMEZONE.
    timezone: str = "Asia/Ho_Chi_Minh"
    # Tuyên bố khóa seal-key (spec 25.3; Plan 02 Task 6 tạo trường, Task 7 dùng để dựng tuyên bố).
    # Biến môi trường DXOS_ORG_NAME, DXOS_ORG_ID, DXOS_SEAL_KEY_VALIDITY_DAYS, DXOS_SEAL_PURPOSE,
    # DXOS_KEY_POLICY_URL. Tên tổ chức là cấu hình triển khai, không phải định danh app (không vi phạm I3).
    org_name: str = ORG_NAME_DEFAULT
    org_id: str | None = None
    # Tên miền chính thức của tổ chức (DXOS_ORG_DOMAIN, ví dụ "saomai.vn"): nơi tổ chức công bố khóa niêm
    # phong
    # ở https://<tên miền>/.well-known/dxos-issuer.json (docs/cong-bo-khoa.md). Lõi chỉ báo lại tên miền đã
    # khai,
    # không tự kiểm; người nhận kiểm bằng dxos-witness --issuer-domain hoặc cổng đối soát. Rỗng = không khai.
    org_domain: str | None = None
    # Tối đa 10 năm (NĐ 23/2025 Điều 7 khoản 4).
    seal_key_validity_days: int = Field(3650, ge=1, le=3650)
    seal_purpose: str = "Niêm phong văn bản và bản ghi do tổ chức ban hành qua DX-OS Trust Core"
    key_policy_url: str | None = None
    # Niêm phong (Plan 02 Task 7). public_base_url: gốc của verify_url (DXOS_PUBLIC_BASE_URL).
    # sth_after_seal: xếp việc lập STH + neo ngay sau mỗi lần niêm phong (DXOS_STH_AFTER_SEAL).
    public_base_url: str = "https://localhost"
    sth_after_seal: bool = True
    # OpenTimestamps (Plan 03 Task 14, P3-D10): URL calendar https, phân tách bằng dấu phẩy
    # (DXOS_OTS_CALENDARS). Rỗng (mặc định) = tắt, không gửi request nào. Chỉ có tác dụng khi đã neo.
    ots_calendars: str = ""
    # OCR cho PDF scan (docs/ocr.md). DXOS_OCR_LANGS: ngôn ngữ Tesseract, ví dụ "vie+eng"; rỗng (mặc định) =
    # tắt, khi đó PDF không có lớp chữ bị từ chối ở bước kiểm (NO_TEXT_LAYER). Compose bật "vie+eng".
    ocr_langs: str = ""
    ocr_command: str = "tesseract"
    ocr_dpi: int = Field(300, ge=100, le=600)
    ocr_max_pages: int = Field(50, ge=1, le=200)
    ocr_timeout_s: float = Field(120.0, gt=0, le=600)

    @field_validator("org_name", "seal_purpose", mode="before")
    @classmethod
    def _blank_is_default(cls, v: object, info) -> object:
        """Compose truyền ``${DXOS_ORG_NAME:-}``: chuỗi rỗng nghĩa là "chưa đặt", dùng mặc định. Nhờ vậy tên
        rỗng không bao giờ lọt vào tuyên bố khóa (tên mặc định thì lõi từ chối niêm phong)."""
        if isinstance(v, str) and not v.strip():
            return cls.model_fields[info.field_name].default
        return v

    @field_validator("org_id", "key_policy_url", "org_domain", mode="before")
    @classmethod
    def _blank_is_none(cls, v: object) -> object:
        return None if isinstance(v, str) and not v.strip() else v

    @field_validator("org_domain")
    @classmethod
    def _check_org_domain(cls, v: str | None) -> str | None:
        if v is None:
            return None
        v = v.strip().lower().rstrip(".")
        label = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
        if len(v) > 253 or not re.fullmatch(rf"{label}(?:\.{label})+", v):
            raise ValueError(f"DXOS_ORG_DOMAIN phải là tên miền trần, ví dụ 'saomai.vn': {v!r}")
        return v

    @field_validator("ocr_langs")
    @classmethod
    def _check_ocr_langs(cls, v: str) -> str:
        v = v.strip()
        if v and not re.fullmatch(r"[a-z_]{3,16}(\+[a-z_]{3,16}){0,4}", v):
            raise ValueError(f"DXOS_OCR_LANGS phải dạng 'vie' hoặc 'vie+eng': {v!r}")
        return v

    @field_validator("ots_calendars")
    @classmethod
    def _check_ots_calendars(cls, v: str) -> str:
        urls = split_ots_calendars(v)
        if len(urls) > MAX_OTS_CALENDARS:
            raise ValueError(f"DXOS_OTS_CALENDARS: tối đa {MAX_OTS_CALENDARS} calendar")
        for u in urls:
            parts = urlsplit(u)
            try:
                _ = parts.port          # urlsplit chỉ kiểm cổng khi đọc: "a.example:abc" → ValueError
            except ValueError as exc:
                raise ValueError(f"calendar OpenTimestamps phải là URL https:// có cổng hợp lệ: {u!r}"
                                 ) from exc
            if (parts.scheme != "https" or not parts.hostname or parts.username is not None
                    or parts.password is not None or parts.query or parts.fragment
                    or any(c.isspace() or c == "," for c in u)):
                raise ValueError(f"calendar OpenTimestamps phải là URL https://<máy>[/đường dẫn]: {u!r}")
        if len(set(urls)) != len(urls):
            raise ValueError("DXOS_OTS_CALENDARS có calendar trùng nhau")
        return v

    @field_validator("timezone")
    @classmethod
    def _check_timezone(cls, v: str) -> str:
        try:
            ZoneInfo(v)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError(f"múi giờ không hợp lệ: {v!r}") from exc
        return v


def split_ots_calendars(value: str) -> list[str]:
    """``DXOS_OTS_CALENDARS`` (phân tách bằng dấu phẩy) → URL đã chuẩn hóa: bỏ khoảng trắng hai đầu và ``/``
    cuối, bỏ mục rỗng. Validator của ``Settings`` và ``ledger.ots`` dùng chung."""
    return [u.strip().rstrip("/") for u in (value or "").split(",") if u.strip()]


def org_configured(settings: Settings) -> bool:
    """Tên tổ chức đã được đặt thật: không phải ``ORG_NAME_DEFAULT``, không rỗng, không bắt đầu bằng
    ``changeme`` (giá trị giữ chỗ của ``.env.example``; không phân biệt hoa thường, sau khi bỏ khoảng trắng).

    Một chỗ kiểm duy nhất cho R-1, tuyên bố khóa và trạng thái quản trị: tên đã vào tuyên bố khóa (chỉ-thêm,
    đã neo) thì không sửa được.
    """
    name = settings.org_name.strip()
    return bool(name) and name != ORG_NAME_DEFAULT and not name.casefold().startswith("changeme")


def read_secret(path: Path) -> str:
    """Đọc một bí mật từ tệp, bỏ khoảng trắng/xuống dòng ở hai đầu. Tệp rỗng là lỗi."""
    value = path.read_text(encoding="utf-8").strip()
    if not value:
        raise ValueError(f"tệp bí mật rỗng: {path}")
    return value
