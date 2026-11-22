import unittest

from app.search import Interpretation, Selection, build_search


def activity(identifier, tables=2):
    return {
        "id": identifier,
        "title": "Vueltas a la pista",
        "representation": "tablas",
        "blocks": [{"type": "text", "text": "Compara los tiempos de cada vuelta."}]
        + [{"type": "table", "caption": str(i), "headers": ["Tiempo"], "rows": [["4"]]}
           for i in range(tables)],
    }


class SearchTests(unittest.TestCase):
    def run_search(self, candidates, choices, decision="search", query="Compara dos tablas"):
        requests = []
        selection = iter(choices)

        def retrieve(text, representation):
            requests.append((text, representation))
            return candidates

        graph = build_search(
            lambda q: Interpretation(decision=decision, query=q, refined_query="proporcionalidad"),
            retrieve,
            lambda *_: next(selection),
        )
        return graph.invoke({"query": query, "representation": None}), requests

    def test_cites_evidence_from_retrieved_activity(self):
        result, _ = self.run_search([activity("real")], [Selection(activity_id="real", evidence="Compara los tiempos")])
        self.assertEqual(result["result"]["activity_id"], "real")
        self.assertEqual(result["model_calls"], 2)

    def test_ignores_fabricated_citations_and_retries_once(self):
        result, calls = self.run_search(
            [activity("real")], [Selection(activity_id="inventada", evidence="falso")] * 2
        )
        self.assertEqual(result["result"]["status"], "no_evidence")
        self.assertEqual(len(calls), 2)

    def test_rejects_wrong_number_of_tables_before_generation(self):
        result, calls = self.run_search([activity("real", 1)], [])
        self.assertEqual(result["result"]["status"], "no_evidence")
        self.assertEqual(result["model_calls"], 1)
        self.assertEqual(len(calls), 2)

    def test_scope_and_clarification_skip_retrieval(self):
        for intent, outcome in [("out_of_scope", "no_evidence"), ("clarify", "clarify")]:
            with self.subTest(intent=intent):
                result, calls = self.run_search([], [], decision=intent)
                self.assertEqual(result["result"]["status"], outcome)
                self.assertEqual(calls, [])
