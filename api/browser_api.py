"""FastAPI Browser & Console Control API (127.0.0.1:8766)."""

import json
from typing import Literal, Optional

from fastapi import APIRouter, Depends, FastAPI, HTTPException, status
from pydantic import BaseModel, Field

from api.bridge import run_async_on_gtk, run_sync_on_gtk
from api.request_api import create_request_router
from api.security import extract_host, require_allowed_domain, require_api_token
from browser.engine import BrowserEngine


class NavigatePayload(BaseModel):
    url: str = Field(..., min_length=1)


class ExecutePayload(BaseModel):
    code: str = Field(..., min_length=1)
    domain: Optional[str] = None


class ConsoleRequestPayload(BaseModel):
    method: Literal["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD"] = "GET"
    url: str = Field(..., min_length=1)
    headers: dict[str, str] = Field(default_factory=dict)
    body: Optional[str] = None
    credentials: Literal["include", "same-origin", "omit"] = "include"


def create_browser_api(engine: BrowserEngine) -> FastAPI:
    app = FastAPI(title="MiniBrowser Control API", version="1.0.0")
    protected = APIRouter(dependencies=[Depends(require_api_token)])

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok"}

    @protected.get("/status")
    def get_status() -> dict:
        return run_sync_on_gtk(engine.get_status)

    @protected.post("/navigate")
    def navigate(payload: NavigatePayload) -> dict:
        if not payload.url.startswith(("http://", "https://")):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="URL must start with http:// or https://.",
            )
        require_allowed_domain(payload.url)
        run_sync_on_gtk(lambda: engine.load_uri(payload.url))
        return {"ok": True, "url": payload.url}

    @protected.post("/execute")
    def execute_js(payload: ExecutePayload) -> dict:
        current_uri = run_sync_on_gtk(engine.get_uri)
        if payload.domain:
            expected_host = require_allowed_domain(payload.domain)
            current_host = extract_host(current_uri)
            if not (current_host == expected_host or current_host.endswith(f".{expected_host}")):
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail=f"Browser is currently on '{current_host or 'none'}', not '{expected_host}'.",
                )
        elif current_uri and not current_uri.startswith("about:"):
            require_allowed_domain(current_uri)

        # NOTE (Testing): Keep /execute returning the raw JS result as-is;
        # when finalizing the project, do not add site-specific response filtering here.
        try:
            if "await " in payload.code:
                result = run_async_on_gtk(
                    lambda cb: engine.call_async_javascript(payload.code, None, cb)
                )
            else:
                result = run_async_on_gtk(
                    lambda cb: engine.evaluate_javascript(payload.code, cb)
                )
            return {"ok": True, "url": current_uri, "result": result}
        except Exception as exc:
            return {"ok": False, "url": current_uri, "error": str(exc)}

    @protected.post("/console/request")
    def console_fetch_request(payload: ConsoleRequestPayload) -> dict:
        """Send an HTTP request directly inside the browser's JavaScript console (fetch)."""
        current_uri = run_sync_on_gtk(engine.get_uri)
        if current_uri and not current_uri.startswith("about:"):
            require_allowed_domain(current_uri)
        require_allowed_domain(payload.url)

        js_body = """
        const opts = { method: method, credentials: credentials };
        const parsedHeaders = JSON.parse(headersJson);
        if (Object.keys(parsedHeaders).length > 0) {
            opts.headers = parsedHeaders;
        }
        if (hasBody === "1") {
            opts.body = bodyStr;
        }
        const resp = await fetch(targetUrl, opts);
        const text = await resp.text();
        const respHeaders = {};
        resp.headers.forEach((v, k) => { respHeaders[k] = v; });
        return {
            status: resp.status,
            statusText: resp.statusText,
            headers: respHeaders,
            body: text
        };
        """
        args = {
            "targetUrl": payload.url,
            "method": payload.method,
            "credentials": payload.credentials,
            "headersJson": json.dumps(payload.headers),
            "hasBody": "1" if payload.body is not None else "0",
            "bodyStr": payload.body or "",
        }
        # NOTE (Testing): Keep /execute returning the raw JS result as-is;
        # when finalizing the project, do not add site-specific response filtering here.
        try:
            result = run_async_on_gtk(
                lambda cb: engine.call_async_javascript(js_body, args, cb)
            )
            return {"ok": True, "source": "browser_console", "response": result}
        except Exception as exc:
            return {"ok": False, "source": "browser_console", "error": str(exc)}

    app.include_router(protected)
    app.include_router(create_request_router())
    return app
