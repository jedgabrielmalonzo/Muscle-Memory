import json
import unittest

import httpx

from app.ollama_client import OllamaClient, OllamaError


class TestOllamaClient(unittest.TestCase):
    def test_health_and_models_unreachable_returns_graceful_status(self):
        def handler(request: httpx.Request) -> httpx.Response:
            raise httpx.ConnectError("connection refused", request=request)

        client = OllamaClient(transport=httpx.MockTransport(handler))
        status = client.health_and_models("http://127.0.0.1:11434")
        self.assertFalse(status["reachable"])
        self.assertEqual(status["models"], [])

    def test_health_and_models_lists_available_models(self):
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                200,
                json={"models": [{"name": "llama3.2:3b", "size": 2000000000}]},
            )

        client = OllamaClient(transport=httpx.MockTransport(handler))
        status = client.health_and_models("http://127.0.0.1:11434")
        self.assertTrue(status["reachable"])
        self.assertEqual(status["models"], ["llama3.2:3b"])

    def test_estimate_meal_handles_markdown_fenced_json(self):
        payload = {
            "response": """```json
            {"meal_name": "Chicken Rice Bowl", "calories": 620, "protein_g": 45, "carbs_g": 68, "fat_g": 16, "notes": "Estimated standard bowl"}
            ```"""
        }

        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json=payload)

        client = OllamaClient(transport=httpx.MockTransport(handler))
        result = client.estimate_meal(
            "http://127.0.0.1:11434", "llama3.2:3b", "chicken rice bowl"
        )
        self.assertEqual(result["name"], "Chicken Rice Bowl")
        self.assertEqual(result["calories"], 620)
        self.assertEqual(result["protein_g"], 45.0)

    def test_estimate_meal_raises_on_malformed_json(self):
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json={"response": "not valid json at all"})

        client = OllamaClient(transport=httpx.MockTransport(handler))
        with self.assertRaises(OllamaError):
            client.estimate_meal("http://127.0.0.1:11434", "llama3.2:3b", "eggs")

    def test_generate_split_validates_and_normalizes_muscles(self):
        split_json = {
            "days": [
                {
                    "name": "Day 1 · Upper Power",
                    "exercises": [
                        {"name": "Incline Press", "muscle": "Chest", "sets": 4, "reps": "8-10"},
                        {"name": "Row", "muscle": "lats", "sets": 4, "reps": "10"},
                    ],
                },
                {
                    "name": "Day 2 · Lower",
                    "exercises": [
                        {"name": "Squat", "muscle": "quads", "sets": 4, "reps": "8"},
                    ],
                },
                {
                    "name": "Day 3 · Arms & Core",
                    "exercises": [
                        {"name": "Curl", "muscle": "biceps", "sets": 3, "reps": "12"},
                    ],
                },
            ]
        }

        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(200, json={"response": json.dumps(split_json)})

        client = OllamaClient(transport=httpx.MockTransport(handler))
        days = client.generate_split(
            "http://127.0.0.1:11434",
            "llama3.2:3b",
            {"goal": "cut", "equipment": "dumbbells", "workouts_per_week": 3},
        )
        self.assertEqual(len(days), 3)
        self.assertEqual(days[0]["exercises"][0]["muscle"], "chest")
        self.assertEqual(days[0]["exercises"][1]["muscle"], "back")

    def test_generate_reco_includes_persona_and_returns_summary(self):
        captured = {}

        def handler(request: httpx.Request) -> httpx.Response:
            captured["body"] = json.loads(request.content.decode("utf-8"))
            return httpx.Response(
                200,
                json={"response": json.dumps({"summary": "Drink 500ml water and hit those rows!", "tip_type": "hydration"})},
            )

        client = OllamaClient(transport=httpx.MockTransport(handler))
        reco = client.generate_reco(
            "http://127.0.0.1:11434",
            "llama3.2:3b",
            {"calories_remaining": 600, "water_ml": 1000},
            persona="drill",
        )
        self.assertIn("drill sergeant", captured["body"]["prompt"].lower())
        self.assertEqual(reco["tip_type"], "hydration")
        self.assertIn("500ml", reco["summary"])

    def test_generate_split_and_suggest_raise_ollama_error_on_non_numeric_sets(self):
        def bad_split_handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                200,
                json={
                    "response": json.dumps(
                        {
                            "days": [
                                {
                                    "name": "Day 1",
                                    "exercises": [{"name": "Push-Up", "muscle": "chest", "sets": None, "reps": "10"}],
                                }
                            ]
                        }
                    )
                },
            )

        client = OllamaClient(transport=httpx.MockTransport(bad_split_handler))
        with self.assertRaises(OllamaError):
            client.generate_split(
                "http://127.0.0.1:11434",
                "llama3.2:3b",
                {"goal": "cut", "equipment": "bodyweight", "workouts_per_week": 3},
            )

        def bad_swap_handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                200,
                json={"response": json.dumps({"name": "Dip", "muscle": "chest", "sets": "abc", "reps": "10"})},
            )

        client2 = OllamaClient(transport=httpx.MockTransport(bad_swap_handler))
        with self.assertRaises(OllamaError):
            client2.suggest_muscle_exercise(
                "http://127.0.0.1:11434",
                "llama3.2:3b",
                muscle="chest",
                equipment="bodyweight",
                persona="supportive",
                existing_names=[],
            )


if __name__ == "__main__":
    unittest.main()
