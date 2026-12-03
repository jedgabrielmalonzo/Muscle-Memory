import tempfile
import unittest
from pathlib import Path

from app.db import get_connection, init_db
from app.fitness import (
    CANONICAL_MUSCLES,
    build_fallback_split,
    calculate_targets,
    compute_anatomy_states,
    evaluate_quests,
    evaluate_streak_qualified,
    xp_to_level,
)


class TestDatabaseAndFitness(unittest.TestCase):
    def test_init_db_creates_expected_tables(self):
        with tempfile.TemporaryDirectory() as tmp:
            db_path = Path(tmp) / "muscle_memory.db"
            init_db(db_path)
            with get_connection(db_path) as conn:
                rows = conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            names = {r["name"] for r in rows}
            expected = {
                "profile",
                "daily_logs",
                "weight_logs",
                "meals",
                "split_days",
                "session_exercises",
                "muscle_xp",
                "athlete_progress",
                "daily_quests",
                "reco_cache",
            }
            self.assertTrue(expected.issubset(names))

    def test_calculate_targets_for_cut_maintain_bulk(self):
        cut = calculate_targets(
            age=26,
            height_cm=175,
            weight_kg=78,
            sex="male",
            goal="cut",
            workouts_per_week=4,
        )
        maint = calculate_targets(
            age=26,
            height_cm=175,
            weight_kg=78,
            sex="male",
            goal="maintain",
            workouts_per_week=4,
        )
        bulk = calculate_targets(
            age=26,
            height_cm=175,
            weight_kg=78,
            sex="male",
            goal="bulk",
            workouts_per_week=4,
        )
        self.assertLess(cut["calorie_target"], maint["calorie_target"])
        self.assertGreater(bulk["calorie_target"], maint["calorie_target"])
        self.assertEqual(cut["step_target"], 8000)
        self.assertEqual(cut["water_target_ml"], 2500)
        self.assertGreaterEqual(cut["protein_target"], 120)

    def test_fallback_splits_valid_muscles_for_all_equipment_and_days(self):
        for eq in ("bodyweight", "dumbbells", "full_gym"):
            for days in (3, 4, 5, 6):
                split = build_fallback_split(eq, days)
                self.assertEqual(len(split), days)
                for day in split:
                    self.assertTrue(day["name"])
                    self.assertGreater(len(day["exercises"]), 0)
                    for ex in day["exercises"]:
                        self.assertIn(ex["muscle"], CANONICAL_MUSCLES)
                        self.assertGreaterEqual(ex["sets"], 1)

    def test_xp_to_level_progression(self):
        lvl1 = xp_to_level(0)
        self.assertEqual(lvl1["level"], 1)
        self.assertEqual(lvl1["xp_in_level"], 0)
        lvl2 = xp_to_level(100)
        self.assertEqual(lvl2["level"], 2)
        lvl_high = xp_to_level(550)
        self.assertGreater(lvl_high["level"], 2)
        self.assertGreater(lvl_high["xp_for_next"], lvl_high["xp_in_level"])

    def test_compute_anatomy_states_targeted_completed_and_recovering(self):
        exercises = [
            {
                "muscle": "chest",
                "target_sets": 4,
                "sets_completed": [True, True, True, True],
            },
            {
                "muscle": "triceps",
                "target_sets": 3,
                "sets_completed": [True, False, False],
            },
        ]
        muscle_xp_rows = {
            "chest": {"xp": 40, "level": 1, "last_worked_date": "2026-12-03"},
            "back": {"xp": 120, "level": 2, "last_worked_date": "2026-12-02"},
            "quads": {"xp": 200, "level": 2, "last_worked_date": "2026-11-28"},
        }
        states = compute_anatomy_states(
            today="2026-12-03",
            is_rest_day=False,
            exercises=exercises,
            muscle_xp_map=muscle_xp_rows,
        )
        self.assertEqual(states["chest"]["status"], "completed")
        self.assertEqual(states["chest"]["progress"], 1.0)
        self.assertEqual(states["triceps"]["status"], "targeted")
        self.assertAlmostEqual(states["triceps"]["progress"], 1 / 3, places=2)
        self.assertEqual(states["back"]["status"], "recovering")
        self.assertEqual(states["quads"]["status"], "resting")

        rest_states = compute_anatomy_states(
            today="2026-12-03",
            is_rest_day=True,
            exercises=exercises,
            muscle_xp_map=muscle_xp_rows,
        )
        self.assertEqual(rest_states["back"]["status"], "recovering")
        self.assertEqual(rest_states["triceps"]["status"], "resting")

    def test_quests_and_rest_day_streak_rules(self):
        quests = evaluate_quests(
            water_ml=2500,
            water_target_ml=2500,
            steps=8500,
            step_target=8000,
            workout_completed=False,
            is_rest_day=True,
            meals_count=1,
        )
        self.assertEqual(len(quests), 3)
        by_key = {q["quest_key"]: q for q in quests}
        self.assertTrue(by_key["water"]["completed"])
        self.assertTrue(by_key["steps"]["completed"])
        self.assertTrue(by_key["workout_or_recovery"]["completed"])

        self.assertTrue(
            evaluate_streak_qualified(
                completed_sets_count=0,
                water_ml=2500,
                water_target_ml=2500,
                steps=8000,
                step_target=8000,
                meals_count=0,
            )
        )
        self.assertTrue(
            evaluate_streak_qualified(
                completed_sets_count=1,
                water_ml=0,
                water_target_ml=2500,
                steps=0,
                step_target=8000,
                meals_count=0,
            )
        )
        self.assertFalse(
            evaluate_streak_qualified(
                completed_sets_count=0,
                water_ml=500,
                water_target_ml=2500,
                steps=1000,
                step_target=8000,
                meals_count=1,
            )
        )


if __name__ == "__main__":
    unittest.main()
