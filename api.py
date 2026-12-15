"""CodeFind HTTP entry point. All SQLite reads run on the owning event loop."""
import json
import logging
from contextlib import asynccontextmanager
from time import perf_counter

from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from snapshot import ROOT, definition, find, read_lines, revision, snapshot

log = logging.getLogger("uvicorn.error")


@asynccontextmanager
async def lifespan(app):
    snapshot()
    yield


app = FastAPI(title="CodeFind", lifespan=lifespan)


class SearchRequest(BaseModel):
    question: str = Field(min_length=1, max_length=300)


@app.middleware("http")
async def record_request(request: Request, call_next):
    start = perf_counter()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        route = request.scope.get("route")
        if route or status >= 400:
            event = dict(
                route=getattr(route, "path", "other"),
                status=status,
                duration_ms=round((perf_counter() - start) * 1000, 3),
            )
            if hasattr(request.state, "hits"):
                event.update(hits=request.state.hits, search_ms=request.state.search_ms)
            log.info(json.dumps(event))


@app.get("/api/health")
async def health():
    _, files, symbols = snapshot()
    return {"status": "ok", "commit": revision().commit, "files": len(files), "definitions": len(symbols)}


@app.post("/api/search")
async def search_code(body: SearchRequest, request: Request):
    start = perf_counter()
    try:
        hits = find(body.question)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    request.state.search_ms = round((perf_counter() - start) * 1000, 3)
    request.state.hits = len(hits)
    return {"results": hits, "ms": request.state.search_ms}


@app.get("/api/symbols/{symbol_id}")
async def get_symbol(symbol_id: str):
    try:
        path, first, last, _ = definition(symbol_id)
        return {"lines": read_lines(symbol_id), "commit": revision().commit,
                "url": revision().url(path, first, last)}
    except ValueError as error:
        raise HTTPException(404, "Unknown definition") from error


app.mount("/", StaticFiles(directory=ROOT / "web", html=True), name="web")
