import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

from app.ollama_client import OllamaClient
from app.server import create_app


def _make_mock_ollama(model_list=None, meal_resp=None, split_resp=None, reco_resp=None, swap_resp=None):
    models = model_list if model_list is not None else ["llama3.2:3b"]

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/api/tags"):
            return httpx.Response(200, json={"models": [{"name": m} for m in models]})
        if request.url.path.endswith("/api/generate"):
            body = json.loads(request.content.decode("utf-8"))
            prompt = body.get("prompt", "")
            if "nutrition estimator" in prompt:
                return httpx.Response(
                    200,
                    json={
                        "response": json.dumps(
                            meal_resp
                            or {
                                "meal_name": "2 Eggs & Rice",
                                "calories": 410,
                                "protein_g": 18,
                                "carbs_g": 48,
                                "fat_g": 15,
                                "notes": "Estimated",
                            }
                        )
                    },
                )
            if "workout split" in prompt:
                return httpx.Response(
                    200,
                    json={
                        "response": json.dumps(
                            split_resp
                            or {
                                "days": [
                                    {
                                        "name": "Day 1 · Push",
                                        "exercises": [
                                            {"name": "DB Press", "muscle": "chest", "sets": 3, "reps": "10"}
                                        ],
                                    },
                                    {
                                        "name": "Day 2 · Pull",
                                        "exercises": [
                                            {"name": "DB Row", "muscle": "back", "sets": 3, "reps": "10"}
                                        ],
                                    },
                                    {
                                        "name": "Day 3 · Legs",
                                        "exercises": [
                                            {"name": "Goblet Squat", "muscle": "quads", "sets": 3, "reps": "12"}
                                        ],
                                    },
                                ]
                            }
                        )
                    },
                )
            if "Suggest 1 effective exercise" in prompt:
                return httpx.Response(
                    200,
                    json={
                        "response": json.dumps(
                            swap_resp
                            or {
                                "name": "Incline Dumbbell Fly",
                                "muscle": "chest",
                                "sets": 3,
                                "reps": "12",
                                "coach_note": "Control the stretch!",
                            }
                        )
                    },
                )
            return httpx.Response(
                200,
                json={
                    "response": json.dumps(
                        reco_resp
                        or {
                            "summary": "Solid pace today—add 30g protein at dinner.",
                            "tip_type": "nutrition",
                        }
                    )
                },
            )
        return httpx.Response(404)

    return OllamaClient(transport=httpx.MockTransport(handler))


class TestMuscleMemoryAPI(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "muscle_memory.db"
        self.app = create_app(
            db_path=self.db_path,
            ollama_client=_make_mock_ollama(model_list=[]),
        )
        self.client = self.app.test_client()

    def tearDown(self):
        self.tmp.cleanup()

    def _onboard(self, **overrides):
        payload = {
            "nickname": "Jed",
            "age": 26,
            "height_cm": 175,
            "weight_kg": 75,
            "sex": "male",
            "unit": "kg",
            "goal": "cut",
            "equipment": "dumbbells",
            "workouts_per_week": 3,
            "coach_persona": "supportive",
        }
        payload.update(overrides)
        return self.client.post("/api/onboarding", json=payload)

    def test_health_and_initial_unboarded_state(self):
        r = self.client.get("/api/health")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.get_json()["status"], "ok")

        state = self.client.get("/api/state?date=2026-12-03").get_json()
        self.assertFalse(state["onboarded"])

    def test_onboarding_with_no_ollama_model_uses_fallback_split(self):
        resp = self._onboard()
        self.assertEqual(resp.status_code, 200)
        data = resp.get_json()
        self.assertTrue(data["onboarded"])
        self.assertEqual(len(data["split_days"]), 3)
        self.assertGreater(len(data["exercises"]), 0)
        self.assertEqual(data["profile"]["nickname"], "Jed")

    def test_steps_water_weight_and_validation(self):
        self._onboard()
        bad_steps = self.client.post("/api/daily/steps?date=2026-12-03", json={"delta": -100})
        self.assertEqual(bad_steps.status_code, 400)

        r1 = self.client.post("/api/daily/steps?date=2026-12-03", json={"delta": 2500})
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(r1.get_json()["daily_log"]["steps"], 2500)

        r2 = self.client.post("/api/daily/water?date=2026-12-03", json={"delta_ml": 500})
        self.assertEqual(r2.status_code, 200)
        self.assertEqual(r2.get_json()["daily_log"]["water_ml"], 500)

        rw = self.client.post("/api/daily/weight?date=2026-12-03", json={"weight": 74.5, "unit": "kg"})
        self.assertEqual(rw.status_code, 200)
        self.assertEqual(rw.get_json()["profile"]["weight_kg"], 74.5)

    def test_set_toggling_is_idempotent_for_xp_and_updates_weight_reps(self):
        self._onboard()
        state = self.client.get("/api/state?date=2026-12-03").get_json()
        ex = state["exercises"][0]
        ex_id = ex["id"]
        muscle = ex["muscle"]

        patch_resp = self.client.patch(
            f"/api/workout/exercise/{ex_id}",
            json={"set_index": 0, "completed": True, "weight": 22.5, "reps": 10},
        )
        self.assertEqual(patch_resp.status_code, 200)
        after_first = patch_resp.get_json()
        xp_after_first = after_first["anatomy"][muscle]["xp"]
        athlete_xp_first = after_first["athlete"]["xp"]
        self.assertGreater(xp_after_first, 0)
        self.assertGreater(athlete_xp_first, 0)

        # Sending completed=True on the same already-completed set must not double-award XP
        patch_repeat = self.client.patch(
            f"/api/workout/exercise/{ex_id}",
            json={"set_index": 0, "completed": True, "weight": 22.5, "reps": 10},
        )
        self.assertEqual(patch_repeat.status_code, 200)
        self.assertEqual(patch_repeat.get_json()["anatomy"][muscle]["xp"], xp_after_first)
        self.assertEqual(patch_repeat.get_json()["athlete"]["xp"], athlete_xp_first)

        # Updating weight only persists weight & reps without clobbering completed status
        updated_ex = next(e for e in patch_repeat.get_json()["exercises"] if e["id"] == ex_id)
        self.assertEqual(updated_ex["set_weights"][0], 22.5)
        self.assertEqual(updated_ex["set_reps"][0], 10)
        self.assertTrue(updated_ex["sets_completed"][0])

        # Patching completed=True on set 1 preserves weight on set 0
        patch_set1 = self.client.patch(
            f"/api/workout/exercise/{ex_id}",
            json={"set_index": 1, "completed": True},
        ).get_json()
        ex_after = next(e for e in patch_set1["exercises"] if e["id"] == ex_id)
        self.assertEqual(ex_after["set_weights"][0], 22.5)
        self.assertTrue(ex_after["sets_completed"][1])

    def test_rest_day_and_rolling_rotation(self):
        self._onboard()
        s1 = self.client.get("/api/state?date=2026-12-03").get_json()
        first_day_id = s1["daily_log"]["active_split_day_id"]

        # Mark rest day -> does not advance rotation_index
        rest = self.client.post("/api/daily/rest?date=2026-12-03", json={"is_rest_day": True}).get_json()
        self.assertTrue(rest["daily_log"]["is_rest_day"])
        self.assertEqual(rest["athlete"]["rotation_index"], 0)

        # Unmark rest day and advance rotation
        self.client.post("/api/daily/rest?date=2026-12-03", json={"is_rest_day": False})
        adv = self.client.post("/api/daily/advance-split?date=2026-12-03", json={}).get_json()
        self.assertEqual(adv["athlete"]["rotation_index"], 1)
        self.assertNotEqual(adv["daily_log"]["active_split_day_id"], first_day_id)

    def test_hybrid_ai_meal_and_smart_reco_with_mock_ollama(self):
        app_ai = create_app(
            db_path=self.db_path,
            ollama_client=_make_mock_ollama(model_list=["llama3.2:3b"]),
        )
        client = app_ai.test_client()
        client.post(
            "/api/onboarding",
            json={
                "age": 26,
                "height_cm": 175,
                "weight_kg": 75,
                "sex": "male",
                "goal": "maintain",
                "equipment": "dumbbells",
                "workouts_per_week": 3,
                "ollama_model": "llama3.2:3b",
            },
        )
        est = client.post("/api/meals/estimate", json={"text": "2 eggs and rice"})
        self.assertEqual(est.status_code, 200)
        self.assertEqual(est.get_json()["calories"], 410)

        add_meal = client.post(
            "/api/meals?date=2026-12-03",
            json={"name": "2 Eggs & Rice", "calories": 410, "protein_g": 18, "carbs_g": 48, "fat_g": 15, "source": "ai"},
        )
        self.assertEqual(add_meal.status_code, 200)
        self.assertEqual(add_meal.get_json()["nutrition_totals"]["calories"], 410)

        reco = client.post("/api/ai/reco?date=2026-12-03", json={})
        self.assertEqual(reco.status_code, 200)
        self.assertIn("protein", reco.get_json()["reco"]["summary"].lower())

        swap = client.post("/api/ai/muscle-exercise?date=2026-12-03", json={"muscle": "chest", "add_to_today": True})
        self.assertEqual(swap.status_code, 200)
        names = [e["name"] for e in swap.get_json()["state"]["exercises"]]
        self.assertIn("Incline Dumbbell Fly", names)

    def test_history_calendar_and_day_detail(self):
        self._onboard()
        self.client.post("/api/daily/steps?date=2026-12-01", json={"delta": 8200})
        self.client.post(
            "/api/meals?date=2026-12-01",
            json={"name": "Oats", "calories": 350, "protein_g": 12, "carbs_g": 55, "fat_g": 7},
        )
        hist = self.client.get("/api/history?month=2026-12").get_json()
        dates = {d["date"]: d for d in hist["days"]}
        self.assertIn("2026-12-01", dates)
        self.assertEqual(dates["2026-12-01"]["calories"], 350)

        detail = self.client.get("/api/history/day/2026-12-01").get_json()
        self.assertEqual(detail["daily_log"]["steps"], 8200)
        self.assertEqual(len(detail["meals"]), 1)

    def test_startup_status_endpoint(self):
        with patch("app.server.startup_win.get_startup_status", return_value={"enabled": False, "supported": True, "shortcut_path": "x", "launcher_path": "y"}):
            resp = self.client.get("/api/startup")
            self.assertEqual(resp.status_code, 200)
            self.assertFalse(resp.get_json()["enabled"])

    def test_frontend_static_assets_served(self):
        with self.client.get("/") as r_index:
            self.assertEqual(r_index.status_code, 200)
            self.assertIn(b"Muscle Memory", r_index.data)

        with self.client.get("/css/styles.css") as r_css:
            self.assertEqual(r_css.status_code, 200)

        with self.client.get("/js/app.js") as r_js:
            self.assertEqual(r_js.status_code, 200)

    def test_mutations_do_not_wipe_ollama_and_bad_inputs_return_400(self):
        self._onboard()
        water = self.client.post("/api/daily/water?date=2026-12-03", json={"delta_ml": 250}).get_json()
        self.assertNotIn("ollama", water)

        for method, url, payload in [
            ("post", "/api/daily/steps?date=2026-12-03", {"delta": "abc"}),
            ("post", "/api/daily/water?date=2026-12-03", {"delta_ml": ""}),
            ("post", "/api/meals?date=2026-12-03", {"name": "Oats", "calories": "not-a-num"}),
            ("put", "/api/splits?date=2026-12-03", {"days": [{"name": "Day 1", "exercises": []}]}),
            ("put", "/api/profile", {"unit": "stones"}),
        ]:
            resp = getattr(self.client, method)(url, json=payload)
            self.assertEqual(resp.status_code, 400, f"Expected 400 for {url} {payload}, got {resp.status_code}")

    def test_rotation_does_not_double_advance_and_update_splits_no_duplicate_exercises(self):
        self._onboard()
        state = self.client.get("/api/state?date=2026-12-03").get_json()
        # Complete every exercise on Day 1
        for ex in state["exercises"]:
            self.client.patch(f"/api/workout/exercise/{ex['id']}", json={"complete_all": True})
        after_complete = self.client.get("/api/state?date=2026-12-03").get_json()
        self.assertEqual(after_complete["athlete"]["rotation_index"], 1)

        # Adding and completing a bonus exercise must not advance rotation_index a second time
        bonus = self.client.post(
            "/api/workout/exercise?date=2026-12-03",
            json={"name": "Plank", "muscle": "core", "sets": 1, "reps": "30s"},
        ).get_json()
        bonus_ex = next(e for e in bonus["exercises"] if e["name"] == "Plank")
        after_bonus = self.client.patch(
            f"/api/workout/exercise/{bonus_ex['id']}", json={"complete_all": True}
        ).get_json()
        self.assertEqual(after_bonus["athlete"]["rotation_index"], 1)

        # Advancing to next split day after completing Day 1 should load Day 2 (not skip to Day 3)
        adv = self.client.post("/api/daily/advance-split?date=2026-12-03", json={}).get_json()
        self.assertEqual(adv["active_split_day"]["day_index"], 1)

        # Updating splits on a fresh unseen date must not duplicate Day 1 exercises
        put_resp = self.client.put(
            "/api/splits?date=2026-12-09",
            json={
                "days": [
                    {
                        "name": "Day 1 · Custom",
                        "exercises": [{"name": "Push-Up", "muscle": "chest", "sets": 3, "reps": "10"}],
                    }
                ]
            },
        )
        self.assertEqual(put_resp.status_code, 200)
        self.assertEqual(len(put_resp.get_json()["exercises"]), 1)

    def test_concurrent_write_succeeds_during_slow_ollama_call(self):
        import threading

        entered_ollama = threading.Event()
        release_ollama = threading.Event()

        def slow_handler(request: httpx.Request) -> httpx.Response:
            if request.url.path.endswith("/api/generate"):
                entered_ollama.set()
                release_ollama.wait(timeout=3.0)
                return httpx.Response(
                    200,
                    json={"response": json.dumps({"summary": "Keep pushing!", "tip_type": "general"})},
                )
            return httpx.Response(200, json={"models": [{"name": "llama3.2:3b"}]})

        app_slow = create_app(
            db_path=self.db_path,
            ollama_client=OllamaClient(transport=httpx.MockTransport(slow_handler)),
        )
        c1 = app_slow.test_client()
        c2 = app_slow.test_client()
        c1.post(
            "/api/onboarding",
            json={
                "age": 25, "height_cm": 175, "weight_kg": 75,
                "goal": "maintain", "equipment": "dumbbells",
                "workouts_per_week": 3, "ollama_model": "llama3.2:3b",
                "use_ai_split": False,
            },
        )

        reco_result = {}

        def run_reco():
            reco_result["resp"] = c1.post("/api/ai/reco?date=2026-12-03", json={})

        t = threading.Thread(target=run_reco)
        t.start()
        self.assertTrue(entered_ollama.wait(timeout=2.0))
        water_resp = c2.post("/api/daily/water?date=2026-12-03", json={"delta_ml": 250})
        release_ollama.set()
        t.join(timeout=3.0)

        self.assertEqual(water_resp.status_code, 200)
        self.assertEqual(reco_result["resp"].status_code, 200)


if __name__ == "__main__":
    unittest.main()
