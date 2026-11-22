import logging
import os
from collections import deque
from functools import lru_cache
from threading import Lock
from time import monotonic, perf_counter
from typing import Literal

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Request
from fastapi.staticfiles import StaticFiles
from groq import APIError
from langchain_core.exceptions import OutputParserException
from pydantic import BaseModel, Field, field_validator

from app.catalog import ROOT, load_catalog
from app.model import SearchModel
from app.search import Representation, build_search, requested_representation

logger = logging.getLogger("aula")
DEGRADED = "La búsqueda está temporalmente ocupada. Puedes explorar e imprimir las actividades del catálogo."


class SearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=400)
    representation: Representation | None = None

    @field_validator("query", mode="before")
    @classmethod
    def strip_query(cls, query):
        return query.strip() if isinstance(query, str) else query


class SearchResponse(BaseModel):
    status: Literal["found", "clarify", "no_evidence", "degraded"]
    message: str
    activity_id: str | None = None
    evidence: str | None = None
    candidate_ids: list[str] = Field(default_factory=list)
    model_calls: int | None = None


def create_app(*, model=None, retrieve=None):
    load_dotenv(ROOT / ".env")
    raw, catalog = load_catalog()
    api = FastAPI(title="Aula Matemática", version="0.1.0")
    lock = Lock()
    recent = deque()
    evaluation_enabled = os.getenv("EVALUATION_ENABLED") == "1"
    if model is None and (key := os.getenv("GROQ_API_KEY")):
        model = SearchModel(key, os.getenv("GROQ_MODEL", "openai/gpt-oss-20b"))

    @lru_cache(maxsize=1)
    def get_index():
        from app.index import ActivityIndex, Embeddings

        return ActivityIndex(raw, catalog, Embeddings())

    def lookup(query, representation):
        if retrieve is not None:
            return retrieve(query, representation)
        # Serialize lazy startup and use one ONNX session in the free instance.
        with lock:
            return get_index().retrieve(query, representation)

    graph = build_search(model.interpret, lookup, model.choose) if model is not None else None

    def allow(host):
        with lock:
            now = monotonic()
            while recent and now - recent[0][0] >= 60:
                recent.popleft()
            if len(recent) >= 8 or sum(client == host for _, client in recent) >= 5:
                return False
            recent.append((now, host))
            return True

    @api.get("/salud")
    def health():
        return {"catalog": len(catalog), "search_configured": graph is not None}

    @api.get("/actividades")
    def activities():
        return {"activities": list(catalog.values())}

    @api.get("/actividades/{identifier}")
    def activity(identifier: str):
        if identifier not in catalog:
            raise HTTPException(404, "Actividad no encontrada.")
        return catalog[identifier]

    @api.post("/buscar", response_model=SearchResponse)
    def search(body: SearchRequest, request: Request):
        host = request.client.host if request.client else "unknown"
        local_evaluation = evaluation_enabled and host in {"127.0.0.1", "::1"}
        if graph is None or (not local_evaluation and not allow(host)):
            return SearchResponse(status="degraded", message=DEGRADED)
        start = perf_counter()
        try:
            state = graph.invoke(body.model_dump())
        except (APIError, OutputParserException, OSError, ValueError) as error:
            logger.warning("search_degraded error=%s", type(error).__name__)
            return SearchResponse(status="degraded", message=DEGRADED)
        result = state["result"]
        logger.info("search status=%s steps=%s model_calls=%d latency_ms=%.0f", result["status"],
                    state["steps"], state["model_calls"], (perf_counter() - start) * 1000)
        return SearchResponse(**result, candidate_ids=[item["id"] for item in state.get("candidates", [])],
                              model_calls=state["model_calls"])

    if evaluation_enabled:
        @api.post("/evaluacion/recuperar")
        def baseline(body: SearchRequest):
            candidates = lookup(body.query, body.representation or requested_representation(body.query))
            return {"candidate_ids": [item["id"] for item in candidates]}

    if (web := ROOT / "frontend" / "dist").is_dir():
        api.mount("/", StaticFiles(directory=web, html=True), name="frontend")
    return api


app = create_app()
