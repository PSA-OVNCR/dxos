# SPDX-FileCopyrightText: 2026 PSA_OVNCR
# SPDX-License-Identifier: Apache-2.0
"""FastAPI dependency lấy ``Principal`` từ header ``Authorization: Bearer``.

APISIX đã kiểm token ở lớp ngoài; lõi kiểm lại (phòng thủ nhiều lớp, không tin mạng nội bộ).
"""

from fastapi import APIRouter, Depends, Request

from dxos_core.errors import ProblemError
from dxos_core.identity.jwt import AuthError, IdpUnavailable, JwksVerifier, Principal
from dxos_core.ledger.log import actor_ref

_WWW_AUTH = {"WWW-Authenticate": 'Bearer realm="dxos"'}
_WWW_AUTH_INVALID = {"WWW-Authenticate": 'Bearer realm="dxos", error="invalid_token"'}


async def require_principal(request: Request) -> Principal:
    header = request.headers.get("authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise ProblemError(401, "unauthenticated", "Unauthenticated", "missing bearer token",
                           headers=_WWW_AUTH)
    verifier: JwksVerifier = request.app.state.verifier
    try:
        p = await verifier.verify(token.strip())
    except IdpUnavailable as exc:
        raise ProblemError(503, "idp-unavailable", "Identity provider unavailable") from exc
    except AuthError as exc:
        raise ProblemError(401, "unauthenticated", "Unauthenticated", "invalid token",
                           headers=_WWW_AUTH_INVALID) from exc
    if p.is_agent:
        await _register_agent(request, p)
    return p


async def _register_agent(request: Request, p: Principal) -> None:
    """Ghi ``actor_ref`` của tác tử AI vào ``agent_actors`` một lần (``docs/tac-tu-ai.md``), để dòng đời bản
    ghi phân biệt việc của AI với việc của người. Nhớ trong tiến trình những ref đã ghi để không chạm DB
    mỗi lần."""
    state = request.app.state
    pool = getattr(state, "pool", None)
    key = getattr(state, "hmac_key", None)
    if pool is None or key is None:
        return
    seen = _seen(state)
    ref = actor_ref(p.sub, key)
    if ref in seen:
        return
    async with pool.acquire() as conn:
        await conn.execute("INSERT INTO core.agent_actors(actor_ref, label) VALUES ($1, $2)"
                           " ON CONFLICT (actor_ref) DO NOTHING", ref, p.agent_label or "agent")
    seen.add(ref)


def _seen(state) -> set[str]:
    try:
        return state.agent_refs_seen
    except AttributeError:
        state.agent_refs_seen = set()
        return state.agent_refs_seen


async def require_admin(p: Principal = Depends(require_principal)) -> Principal:  # noqa: B008
    """Chỉ ``dxos-admin`` (API quản trị /admin/v1, spec 12.3)."""
    if not p.is_admin:
        raise ProblemError(403, "forbidden", "Forbidden", "dxos-admin role required")
    return p


router = APIRouter(tags=["identity"])


@router.get("/api/v1/whoami")
async def whoami(p: Principal = Depends(require_principal)) -> dict:  # noqa: B008
    return {"sub": p.sub, "roles": sorted(p.roles), "is_admin": p.is_admin}
