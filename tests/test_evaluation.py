import importlib.util
import json
from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("aula_eval", ROOT / "eval" / "run.py")
evaluation = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(evaluation)


class EvaluationFixtureTests(unittest.TestCase):
    def test_fixture_has_balanced_unique_splits_and_valid_statuses(self):
        fixture = json.loads((ROOT / "eval" / "queries.json").read_text(encoding="utf-8"))
        queries = fixture["queries"]
        self.assertEqual(len(queries), 40)
        self.assertEqual(len({item["id"] for item in queries}), 40)
        self.assertEqual([sum(item["split"] == split for item in queries)
                          for split in ("tune", "heldout")], [20, 20])
        self.assertTrue(all(item["expected_status"] in {"found", "clarify", "no_evidence"}
                            for item in queries))
        self.assertTrue(all("acceptable_lessons" in item and "acceptable_activity_ids" in item
                            for item in queries))

    def test_positive_matching_accepts_lesson_catalog_and_exact_ids(self):
        lesson_case = {"expected_status": "found", "acceptable_lessons": [7],
                       "acceptable_activity_ids": []}
        response = {"status": "found", "activity_id": "a7", "candidate_ids": ["a7"]}
        catalog = [{"id": "a7", "lesson": "Lección 7"}]
        result = evaluation.evaluate_response(lesson_case, response, catalog)
        self.assertTrue(result["top3_retrieval_hit"])
        self.assertTrue(result["full_flow_hit"])

        exact_case = {"expected_status": "found", "acceptable_lessons": [],
                      "acceptable_activity_ids": ["im7-u2-l7-a3"]}
        exact = {"status": "found", "activity_id": "im7-u2-l7-a3",
                 "candidate_ids": ["im7-u2-l7-a3"]}
        self.assertTrue(evaluation.evaluate_response(exact_case, exact, [])["full_flow_hit"])

    def test_abstentions_distinguish_correct_from_false(self):
        case = {"expected_status": "clarify", "acceptable_lessons": [],
                "acceptable_activity_ids": []}
        result = evaluation.evaluate_response(case, {"status": "clarify"}, [])
        self.assertTrue(result["correct_abstention"])
        self.assertFalse(result["false_abstention"])
        case["expected_status"] = "found"
        result = evaluation.evaluate_response(case, {"status": "no_evidence"}, [])
        self.assertFalse(result["correct_abstention"])
        self.assertTrue(result["false_abstention"])


if __name__ == "__main__":
    unittest.main()
