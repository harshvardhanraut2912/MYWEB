"""Controlled HTTP testing client endpoint (/request) for approved test domains."""

from typing import Literal, Optional
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field

from api.security import require_allowed_domain, require_api_token


class HttpRequestPayload(BaseModel):
    method: Literal["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD"] = "GET"
    url: str = Field(..., min_length=1)
    headers: dict[str, str] = Field(default_factory=dict)
    body: Optional[str] = None
    timeout: float = Field(default=10.0, ge=0.5, le=30.0)


def create_request_router() -> APIRouter:
    router = APIRouter(dependencies=[Depends(require_api_token)])

    @router.post("/request")
    def send_http_request(payload: HttpRequestPayload) -> dict:
        """Controlled HTTP client for approved test endpoints (outside browser JS context)."""
        if not payload.url.startswith(("http://", "https://")):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="URL must start with http:// or https://.",
            )
        require_allowed_domain(payload.url)

        data = payload.body.encode("utf-8") if payload.body is not None else None
        req = Request(
            url=payload.url,
            data=data,
            headers=payload.headers,
            method=payload.method,
        )
        try:
            with urlopen(req, timeout=payload.timeout) as resp:
                resp_body = resp.read().decode("utf-8", errors="replace")
                return {
                    "ok": True,
                    "source": "http_test_client",
                    "status": resp.status,
                    "headers": dict(resp.headers.items()),
                    "body": resp_body,
                }
        except HTTPError as err:
            err_body = err.read().decode("utf-8", errors="replace")
            return {
                "ok": False,
                "source": "http_test_client",
                "status": err.code,
                "headers": dict(err.headers.items()) if err.headers else {},
                "body": err_body,
            }
        except URLError as err:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Request failed: {err.reason}",
            )

    return router
