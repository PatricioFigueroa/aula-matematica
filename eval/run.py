#!/usr/bin/env python3
"""Run the public, offline-curated query set against an Aula Matemática API."""
from __future__ import annotations

import argparse
import json
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIXTURE = HERE / "queries.json"


def request_json(base_url: str, path: str, payload: dict | None = None):
    data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode()
    req = urllib.request.Request(base_url.rstrip("/") + path, data=data,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as response:
        return json.loads(response.read().decode("utf-8"))


def normalized_lesson(value):
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        # Catalogs may label lessons as "7", "7.2", or "Lección 7".
        import re
        match = re.search(r"(?:lecci[oó]n\s*)?(\d+)", value, re.IGNORECASE)
        return int(match.group(1)) if match else None
    return None


def evaluate_response(case, response, activities):
    if not isinstance(response, dict):
        raise ValueError("API response must be a JSON object")
    candidates = response.get("candidate_ids") or []
    activity_lessons = {str(a.get("id")): normalized_lesson(a.get("lesson"))
                        for a in activities if isinstance(a, dict) and a.get("id") is not None}
    accepted_ids = set(map(str, case["acceptable_activity_ids"]))
    accepted_lessons = set(case["acceptable_lessons"])
    accepted_ids.update(aid for aid, lesson in activity_lessons.items() if lesson in accepted_lessons)
    top3_hit = (case["expected_status"] == "found" and
                bool(set(map(str, candidates[:3])) & accepted_ids))
    status = response.get("status")
    if status is None:
        return {"candidate_ids": candidates, "top3_retrieval_hit": top3_hit}
    if status == "degraded":
        raise ValueError("Provider unavailable or rate limited")
    full_hit = (status == case["expected_status"] and
                (status != "found" or str(response.get("activity_id")) in accepted_ids))
    abstained = status in ("clarify", "no_evidence")
    return {
        "status": status,
        "activity_id": response.get("activity_id"),
        "candidate_ids": candidates,
        "top3_retrieval_hit": top3_hit,
        "full_flow_hit": full_hit,
        "abstention": abstained,
        "correct_abstention": abstained and status == case["expected_status"],
        "false_abstention": abstained and case["expected_status"] == "found",
        "model_calls": response.get("model_calls"),
    }


def summarize(rows, key):
    attempted = [row[key] for row in rows if row.get(key)]
    results = [result for result in attempted if not result.get("error")]
    return {
        "queries": len(attempted),
        "completed": len(results),
        "errors": sum(bool(result.get("error")) for result in attempted),
        "top3_retrieval_hits": sum(bool(r.get("top3_retrieval_hit")) for r in results),
        "full_flow_hits": None if key == "retrieval" else sum(bool(r.get("full_flow_hit")) for r in results),
        "correct_abstentions": None if key == "retrieval" else sum(bool(r.get("correct_abstention")) for r in results),
        "false_abstentions": None if key == "retrieval" else sum(bool(r.get("false_abstention")) for r in results),
        "mean_latency_ms": round(sum(r["latency_ms"] for r in attempted) / len(attempted), 2) if attempted else None,
        "model_calls": sum(r["model_calls"] for r in results if isinstance(r.get("model_calls"), (int, float))),
    }


def run(base_url: str, output: Path, baseline_path: str):
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    catalog_error = None
    try:
        catalog = request_json(base_url, "/actividades").get("activities", [])
    except (urllib.error.URLError, TimeoutError, OSError, ValueError, json.JSONDecodeError) as exc:
        catalog = []
        catalog_error = f"{type(exc).__name__}: {exc}"
    rows = []
    for case in fixture["queries"]:
        row = {**case, "retrieval": None, "flow": None}
        for key, path in (("retrieval", baseline_path), ("flow", "/buscar")):
            start = time.perf_counter()
            try:
                query = {"query": case["query"]}
                if case.get("representation"):
                    query["representation"] = case["representation"]
                response = request_json(base_url, path, query)
                elapsed = round((time.perf_counter() - start) * 1000, 2)
                result = evaluate_response(case, response, catalog)
                result["latency_ms"] = elapsed
                row[key] = result
            except (urllib.error.URLError, TimeoutError, OSError, ValueError, json.JSONDecodeError) as exc:
                row[key] = {"error": f"{type(exc).__name__}: {exc}",
                            "latency_ms": round((time.perf_counter() - start) * 1000, 2)}
        rows.append(row)
    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "base_url": base_url,
        "source": fixture["source"],
        "catalog_error": catalog_error,
        "criteria": fixture["criteria"],
        "summary": {"direct_retrieval": summarize(rows, "retrieval"),
                    "langgraph_flow": summarize(rows, "flow")},
        "by_split": {
            split: {key: summarize([row for row in rows if row["split"] == split], key) for key in ("retrieval", "flow")}
            for split in ("tune", "heldout")
        },
        "results": rows,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    md = ["# Aula Matemática evaluation", "", f"Generated: {report['generated_at']}",
          f"API: `{base_url}`", "", "| Path | Queries | Top-3 hits | Full-flow hits | Correct abstentions | False abstentions | Mean latency (ms) | Model calls |",
          "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for name, summary in report["summary"].items():
        md.append(f"| {name} | {summary['queries']} ({summary['errors']} errors) | {summary['top3_retrieval_hits']} | {summary['full_flow_hits']} | {summary['correct_abstentions']} | {summary['false_abstentions']} | {summary['mean_latency_ms']} | {summary['model_calls']} |")
    md += ["", "## Per-query outcomes", "", "| ID | Split | Expected | Retrieval result | Retrieval ms | Graph status | Graph activity | Flow hit | Flow ms | Model calls |", "|---|---|---|---|---:|---|---|---|---:|---:|"]
    for row in rows:
        retrieval = row["retrieval"]
        flow = row["flow"]
        retrieval_text = retrieval.get("error", f"top-3 hit={retrieval.get('top3_retrieval_hit')}")
        status_text = flow.get("error", str(flow.get("status")))
        activity_text = flow.get("activity_id") or "—"
        flow_hit = flow.get("full_flow_hit", "—")
        cells = [row["id"], row["split"], row["expected_status"], retrieval_text,
                 retrieval.get("latency_ms"), status_text, str(activity_text), str(flow_hit),
                 flow.get("latency_ms"), flow.get("model_calls", "—")]
        md.append("| " + " | ".join(str(cell).replace("|", "\\|").replace("\n", " ") for cell in cells) + " |")
    if catalog_error:
        safe_catalog_error = catalog_error.replace("|", "\\|").replace("\n", " ")
        md += ["", f"Catalog error: `{safe_catalog_error}`"]
    md.append("")
    output.with_suffix(".md").write_text("\n".join(md), encoding="utf-8")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", required=True, help="Aula Matemática API base URL")
    parser.add_argument("--output", type=Path, default=HERE / "results.json")
    parser.add_argument("--baseline-path", default="/evaluacion/recuperar",
                        help="Direct Chroma retrieval route (default: /evaluacion/recuperar)")
    args = parser.parse_args()
    report = run(args.base_url, args.output, args.baseline_path)
    print(json.dumps(report["summary"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
