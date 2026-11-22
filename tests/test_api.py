import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.catalog import load_catalog
from app.main import create_app
from app.search import Interpretation, Selection

ID = "im7-u2-l7-a3"


class FakeModel:
    def interpret(self, query):
        return Interpretation(decision="search", query=query, refined_query="tiempos por vuelta")

    def choose(self, query, candidates):
        activity = next(item for item in candidates if item["id"] == ID)
        evidence = next(block["text"] for block in activity["blocks"] if block["type"] == "text")
        return Selection(activity_id=ID, evidence=evidence[:65])


class ApiTests(unittest.TestCase):
    @patch.dict(os.environ, {"GROQ_API_KEY": ""})
    def test_catalog_remains_available_without_groq(self):
        client = TestClient(create_app())
        self.assertEqual(client.post("/buscar", json={"query": "proporcionalidad"}).json()["status"], "degraded")
        self.assertEqual(client.get(f"/actividades/{ID}").json()["id"], ID)
        self.assertEqual(client.get("/actividades/inventada").status_code, 404)
        self.assertEqual(client.post("/buscar", json={"query": " "}).status_code, 422)

    def test_search_returns_catalog_id_and_exact_evidence(self):
        _, catalog = load_catalog()
        client = TestClient(create_app(model=FakeModel(), retrieve=lambda *_: [catalog[ID]]))
        response = client.post("/buscar", json={"query": "Dos tablas de tiempos por vuelta"})
        self.assertEqual(response.status_code, 200)
        result = response.json()
        self.assertEqual(result["status"], "found")
        self.assertEqual(result["activity_id"], ID)
        self.assertEqual(result["model_calls"], 2)
        self.assertEqual(result["candidate_ids"], [ID])
