"""FastAPI Cookie Management API (127.0.0.1:8765) backed by WebKitCookieManager."""

from typing import Literal, Optional

from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, status
from pydantic import BaseModel, Field

from api.bridge import run_async_on_gtk, run_sync_on_gtk
from api.security import (
    extract_host,
    is_domain_allowed,
    require_allowed_domain,
    require_api_token,
)
from browser.engine import BrowserEngine


class CookieCreatePayload(BaseModel):
    name: str = Field(..., min_length=1)
    value: str = Field(default="")
    domain: str = Field(..., min_length=1)
    path: str = Field(default="/", min_length=1)
    secure: bool = False
    httpOnly: bool = False
    sameSite: Literal["Lax", "Strict", "None"] = "Lax"
    isSession: bool = True
    maxAge: int = Field(default=86400, ge=1)


class CookieUpdatePayload(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1)
    value: Optional[str] = None
    domain: Optional[str] = Field(default=None, min_length=1)
    path: Optional[str] = Field(default=None, min_length=1)
    secure: Optional[bool] = None
    httpOnly: Optional[bool] = None
    sameSite: Optional[Literal["Lax", "Strict", "None"]] = None
    isSession: Optional[bool] = None
    maxAge: Optional[int] = Field(default=None, ge=1)


def _serialize_cookie(item: dict) -> dict:
    return {
        "id": item["id"],
        "name": item["name"],
        "value": item["value"],
        "domain": item["domain"],
        "path": item["path"],
        "expires": item["expires"],
        "httpOnly": item["http_only"],
        "secure": item["secure"],
        "sameSite": item["same_site"],
        "isSession": item["is_session"],
    }


def _build_target_uri(engine: BrowserEngine, domain: Optional[str], url: Optional[str]) -> tuple[str, str]:
    if url:
        host = require_allowed_domain(url)
        return host, url
    if domain:
        host = require_allowed_domain(domain)
        scheme = "http" if host in ("localhost", "127.0.0.1", "::1") else "https"
        return host, f"{scheme}://{host}/"

    current_uri = run_sync_on_gtk(engine.get_uri)
    host = require_allowed_domain(current_uri)
    return host, current_uri


def create_cookie_api(engine: BrowserEngine) -> FastAPI:
    app = FastAPI(title="MiniBrowser Cookie API", version="1.0.0")
    router = APIRouter(dependencies=[Depends(require_api_token)])

    @router.get("/cookies")
    def list_cookies(
        domain: Optional[str] = Query(default=None),
        url: Optional[str] = Query(default=None),
    ) -> dict:
        host, target_uri = _build_target_uri(engine, domain, url)
        items = run_async_on_gtk(
            lambda cb: engine.get_cookies_for_uri(target_uri, cb)
        )
        return {
            "domain": host,
            "url": target_uri,
            "count": len(items),
            "cookies": [_serialize_cookie(item) for item in items],
        }

    @router.post("/cookies", status_code=status.HTTP_201_CREATED)
    def add_cookie(payload: CookieCreatePayload) -> dict:
        require_allowed_domain(payload.domain)
        cookie_data = {
            "name": payload.name.strip(),
            "value": payload.value,
            "domain": payload.domain.strip(),
            "path": payload.path.strip() or "/",
            "secure": payload.secure,
            "http_only": payload.httpOnly,
            "same_site": payload.sameSite,
            "is_session": payload.isSession,
            "max_age": payload.maxAge,
        }
        ok = run_async_on_gtk(lambda cb: engine.add_cookie(cookie_data, cb))
        if not ok:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Failed to add cookie to WebKitCookieManager.",
            )
        return {"ok": True, "domain": extract_host(payload.domain)}

    @router.put("/cookies/{cookie_id}")
    def update_cookie(cookie_id: str, payload: CookieUpdatePayload) -> dict:
        all_cookies = run_async_on_gtk(engine.get_all_cookies)
        existing = next((c for c in all_cookies if c["id"] == cookie_id), None)
        if existing is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Cookie not found.",
            )

        require_allowed_domain(existing["domain"])
        new_domain = (payload.domain if payload.domain is not None else existing["domain"]).strip()
        require_allowed_domain(new_domain)

        new_data = {
            "name": (payload.name if payload.name is not None else existing["name"]).strip(),
            "value": payload.value if payload.value is not None else existing["value"],
            "domain": new_domain,
            "path": (payload.path if payload.path is not None else existing["path"]).strip() or "/",
            "secure": payload.secure if payload.secure is not None else existing["secure"],
            "http_only": payload.httpOnly if payload.httpOnly is not None else existing["http_only"],
            "same_site": payload.sameSite if payload.sameSite is not None else existing["same_site"],
            "is_session": payload.isSession if payload.isSession is not None else existing["is_session"],
            "max_age": payload.maxAge if payload.maxAge is not None else 86400,
        }
        ok = run_async_on_gtk(
            lambda cb: engine.update_cookie(existing["cookie"], new_data, cb)
        )
        if not ok:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Failed to update cookie in WebKitCookieManager.",
            )
        return {"ok": True, "name": new_data["name"], "domain": new_domain}

    @router.delete("/cookies/{cookie_id}")
    def delete_cookie(cookie_id: str) -> dict:
        all_cookies = run_async_on_gtk(engine.get_all_cookies)
        existing = next((c for c in all_cookies if c["id"] == cookie_id), None)
        if existing is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Cookie not found.",
            )

        if not is_domain_allowed(existing["domain"]):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Domain is not in the approved test domains allowlist.",
            )

        ok = run_async_on_gtk(
            lambda cb: engine.delete_cookie(existing["cookie"], cb)
        )
        return {"ok": bool(ok), "deleted": existing["name"]}

    @router.delete("/cookies")
    def clear_cookies(
        domain: Optional[str] = Query(default=None),
        url: Optional[str] = Query(default=None),
    ) -> dict:
        host, target_uri = _build_target_uri(engine, domain, url)
        ok = run_async_on_gtk(
            lambda cb: engine.delete_all_cookies_for_uri(target_uri, cb)
        )
        return {"ok": bool(ok), "domain": host}

    app.include_router(router)
    return app
