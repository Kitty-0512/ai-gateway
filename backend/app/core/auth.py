"""Small, signed-cookie authentication for the local commerce application."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time

from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel

from app.core.config import get_settings

router = APIRouter(prefix="/api/auth", tags=["身份认证"])
COOKIE = "commerce_session"
LIFETIME = 8 * 60 * 60


def _secret() -> bytes:
    value = get_settings().ecommerce_admin_token
    if not value:
        raise HTTPException(503, "请先配置 ECOMMERCE_ADMIN_TOKEN")
    return hashlib.sha256(("commerce-session:" + value).encode()).digest()


def _sign(role: str) -> str:
    payload = base64.urlsafe_b64encode(json.dumps({"role": role, "exp": int(time.time()) + LIFETIME}, separators=(",", ":")).encode()).decode().rstrip("=")
    signature = hmac.new(_secret(), payload.encode(), hashlib.sha256).hexdigest()
    return payload + "." + signature


def role_from_request(request: Request) -> str | None:
    token = request.cookies.get(COOKIE, "")
    try:
        payload, signature = token.split(".", 1)
        expected = hmac.new(_secret(), payload.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(signature, expected):
            return None
        data = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        if int(data["exp"]) < time.time():
            return None
        return data["role"] if data["role"] in {"admin", "analyst", "viewer"} else None
    except (ValueError, KeyError, TypeError, HTTPException):
        return None


class LoginIn(BaseModel):
    role: str
    password: str


@router.post("/login")
def login(body: LoginIn, response: Response, request: Request):
    settings = get_settings()
    passwords = {"admin": settings.ecommerce_admin_token, "analyst": settings.ecommerce_analyst_password, "viewer": settings.ecommerce_viewer_password}
    expected = passwords.get(body.role, "")
    if not expected or not hmac.compare_digest(body.password, expected):
        raise HTTPException(401, "角色或密码错误")
    response.set_cookie(COOKIE, _sign(body.role), max_age=LIFETIME, httponly=True, secure=request.url.scheme == "https", samesite="strict", path="/")
    return {"role": body.role}


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie(COOKIE, path="/")
    return {"ok": True}


@router.get("/me")
def me(request: Request):
    role = role_from_request(request)
    if not role:
        raise HTTPException(401, "请先登录")
    return {"role": role}


def allowed(role: str | None, path: str, method: str) -> bool:
    if not role:
        return False
    if role == "admin":
        return True
    if path.startswith("/api/ecommerce/admin"):
        return False
    if role == "analyst":
        return True
    return method == "GET" and path == "/api/ecommerce/overview"
