import re
from collections.abc import Callable
from typing import Literal, TypedDict

from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, ConfigDict

Representation = Literal["tablas", "graficos", "ecuaciones", "otra"]


class Interpretation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["search", "clarify", "out_of_scope"]
    query: str
    refined_query: str


class Selection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    activity_id: str
    evidence: str


class SearchState(TypedDict, total=False):
    query: str
    representation: Representation | None
    interpretation: Interpretation
    candidates: list[dict]
    retried: bool
    model_calls: int
    result: dict
    steps: list[str]


def activity_text(activity: dict) -> str:
    parts = [activity["title"]]
    for block in activity["blocks"]:
        if block["type"] == "text":
            parts.append(block["text"])
        else:
            parts.extend([block["caption"], " | ".join(block["headers"])])
            parts.extend(" | ".join(row) for row in block["rows"])
    return "\n".join(parts)


def normalized(text: str) -> str:
    return " ".join(text.casefold().split())


def requested_representation(query: str) -> Representation | None:
    if re.search(r"\btablas?\b", query, re.I):
        return "tablas"
    if re.search(r"\bgr[áa]fic[oa]s?\b", query, re.I):
        return "graficos"
    if re.search(r"\becuaci[oó](?:n|nes)\b", query, re.I):
        return "ecuaciones"
    return None


NO_EVIDENCE = "El catálogo de proporcionalidad de 7° básico no tiene una actividad que cumpla esa búsqueda."


def build_search(interpret: Callable, retrieve: Callable, choose: Callable):
    def understand(state: SearchState) -> dict:
        intent = interpret(state["query"])
        return {"interpretation": intent, "model_calls": 1, "steps": [intent.decision]}

    def route_intent(state: SearchState) -> str:
        return state["interpretation"].decision

    def collect(state: SearchState) -> dict:
        retried = "candidates" in state
        intent = state["interpretation"]
        query = (intent.refined_query if retried else intent.query).strip() or state["query"]
        representation = state.get("representation") or requested_representation(state["query"])
        candidates = retrieve(query[:400], representation)
        if re.search(r"\b(?:dos|2|un par de)\s+tablas\b", state["query"], re.I):
            candidates = [item for item in candidates if sum(b["type"] == "table" for b in item["blocks"]) >= 2]
        return {"candidates": candidates, "retried": retried, "result": {},
                "steps": [*state["steps"], "retry" if retried else "retrieve"]}

    def select(state: SearchState) -> dict:
        selected = choose(state["query"], state["candidates"])
        activity = next((item for item in state["candidates"] if item["id"] == selected.activity_id), None)
        evidence = selected.evidence.strip()
        result = {}
        if activity and 8 <= len(evidence) <= 320 and normalized(evidence) in normalized(activity_text(activity)):
            result = {"status": "found", "message": "Encontramos una actividad para tu búsqueda.",
                      "activity_id": activity["id"], "evidence": evidence}
        return {"result": result, "model_calls": state["model_calls"] + 1,
                "steps": [*state["steps"], "validated" if result else "rejected"]}

    def retry_or_finish(state: SearchState) -> str:
        return "fallback" if state["retried"] else "retrieve"

    def after_collect(state: SearchState) -> str:
        return "select" if state["candidates"] else retry_or_finish(state)

    def after_select(state: SearchState) -> str:
        return END if state["result"] else retry_or_finish(state)

    def clarify(_: SearchState) -> dict:
        return {"result": {"status": "clarify", "message": "¿Qué quieres que tu curso compare o represente? Puedes indicar tablas, gráficos o ecuaciones."}}

    def fallback(_: SearchState) -> dict:
        return {"result": {"status": "no_evidence", "message": NO_EVIDENCE}}

    graph = StateGraph(SearchState)
    for name, node in (("understand", understand), ("retrieve", collect), ("select", select),
                       ("clarify", clarify), ("fallback", fallback)):
        graph.add_node(name, node)
    graph.add_edge(START, "understand")
    graph.add_conditional_edges("understand", route_intent, {"search": "retrieve", "clarify": "clarify", "out_of_scope": "fallback"})
    graph.add_conditional_edges("retrieve", after_collect, ["select", "retrieve", "fallback"])
    graph.add_conditional_edges("select", after_select, [END, "retrieve", "fallback"])
    graph.add_edge("clarify", END)
    graph.add_edge("fallback", END)
    return graph.compile()
