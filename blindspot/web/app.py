"""Shows saved results. Listens on this computer only."""
from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel, ValidationError
from starlette.middleware.trustedhost import TrustedHostMiddleware

from ..session import resolve, save_result
from ..upload import MAX_BYTES, MAX_MISTAKES, SAMPLE, BadUpload, check_upload, score_upload

PAGE = Path(__file__).with_name("index.html")
TRY_PAGE = Path(__file__).with_name("try.html")
SLOT = '<script id="data" type="application/json">null</script>'


class Resolution(BaseModel):
    item_id: str
    reason: str


class Mistake(BaseModel):
    id: str
    note: str = ""


class MistakeList(BaseModel):
    text: str
    mistakes: list[Mistake]


async def _body(request: Request, limit: int) -> bytes:
    body = bytearray()
    async for part in request.stream():
        body += part
        if len(body) > limit:
            raise HTTPException(413, "That file is too big. The sample is about 25 KB, and the limit is 2 MB.")
    return bytes(body)


def try_page() -> str:
    """The upload page, in the same style as the results page."""
    style = PAGE.read_text(encoding="utf-8").split("<style>")[1].split("</style>")[0]
    return TRY_PAGE.read_text(encoding="utf-8").replace("/*base*/", style)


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

    @app.get("/try", response_class=HTMLResponse)
    def try_it() -> str:
        return try_page()

    @app.get("/api/sample")
    def sample() -> FileResponse:
        return FileResponse(SAMPLE, media_type="application/json", filename="records.json")

    # Uploads are read, answered and forgotten. They never reach the results folder.
    @app.post("/api/check")
    async def check(request: Request) -> dict:
        try:
            return check_upload(await _body(request, MAX_BYTES))
        except BadUpload as error:
            raise HTTPException(422, str(error)) from error

    @app.post("/api/score")
    async def score(request: Request) -> dict:
        try:
            sent = MistakeList.model_validate_json(await _body(request, MAX_BYTES * 2))
        except ValidationError as error:
            raise HTTPException(422, "We couldn't read your list. Reload the page and try again.") from error
        if len(sent.mistakes) > MAX_MISTAKES:
            raise HTTPException(422, f"List {MAX_MISTAKES} mistakes or fewer.")
        try:
            return score_upload(sent.text, [(m.id, m.note) for m in sent.mistakes])
        except BadUpload as error:
            raise HTTPException(422, str(error)) from error

    return app


def export_site(folder: Path, out: Path) -> None:
    """One self-contained page with the results inside it."""
    data = json.dumps(load_results(folder), ensure_ascii=False).replace("<", "\\u003c")
    page = PAGE.read_text(encoding="utf-8")
    if SLOT not in page:
        raise RuntimeError("index.html has no place for the results")
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(page.replace(SLOT, SLOT.replace("null", data)), encoding="utf-8")
