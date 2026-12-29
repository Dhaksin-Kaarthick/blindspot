"""Shows saved results. Listens on this computer only."""
from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from starlette.middleware.trustedhost import TrustedHostMiddleware

from ..session import resolve, save_result

PAGE = Path(__file__).with_name("index.html")
SLOT = '<script id="data" type="application/json">null</script>'


class Resolution(BaseModel):
    item_id: str
    reason: str


def load_results(folder: Path) -> list[dict]:
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(folder.glob("*.json"))]


def create_app(folder: Path) -> FastAPI:
    app = FastAPI(title="BlindSpot", docs_url=None, redoc_url=None, openapi_url=None)
    # A web page elsewhere must not be able to reach this server under another name.
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])

    @app.get("/", response_class=HTMLResponse)
    def page() -> str:
        return PAGE.read_text(encoding="utf-8")

    @app.get("/api/results")
    def results() -> list[dict]:
        return load_results(folder)

    @app.post("/api/results/{agent}/resolve")
    def close_item(agent: str, body: Resolution) -> dict:
        result = next((r for r in load_results(folder) if r["agent"] == agent), None)
        if result is None or all(i["id"] != body.item_id for i in result["items"]):
            raise HTTPException(404, "That item is no longer here. Reload the page.")
        try:
            updated = resolve(result, body.item_id, body.reason)
        except ValueError as error:
            raise HTTPException(422, str(error)) from error
        save_result(updated, folder)
        return updated

    return app


def export_site(folder: Path, out: Path) -> None:
    """One self-contained page with the results inside it."""
    data = json.dumps(load_results(folder), ensure_ascii=False).replace("<", "\\u003c")
    page = PAGE.read_text(encoding="utf-8")
    if SLOT not in page:
        raise RuntimeError("index.html has no place for the results")
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(page.replace(SLOT, SLOT.replace("null", data)), encoding="utf-8")
