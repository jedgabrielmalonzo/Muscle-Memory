"""Fitness domain calculations, starter splits, XP curves, and anatomy state logic."""

from __future__ import annotations

from datetime import date
from typing import Any

CANONICAL_MUSCLES: tuple[str, ...] = (
    "chest",
    "shoulders",
    "biceps",
    "triceps",
    "forearms",
    "core",
    "back",
    "glutes",
    "quads",
    "hamstrings",
    "calves",
)

COACH_PERSONAS: dict[str, str] = {
    "supportive": "Warm, encouraging, practical fitness coach focused on sustainable progress.",
    "hypeman": "High-energy gym hypeman celebrating wins, PRs, and momentum with punchy hype.",
    "drill": "No-nonsense, disciplined drill sergeant who keeps standards sharp and direct.",
}


def calculate_targets(
    *,
    age: int,
    height_cm: float,
    weight_kg: float,
    sex: str,
    goal: str,
    workouts_per_week: int,
) -> dict[str, int]:
    """Estimate daily calorie, macro, step, and water targets via Mifflin-St Jeor."""
    sex_offset = 5 if sex.lower() == "male" else -161
    bmr = (10.0 * weight_kg) + (6.25 * height_cm) - (5.0 * age) + sex_offset

    if workouts_per_week >= 6:
        activity = 1.62
    elif workouts_per_week >= 4:
        activity = 1.50
    else:
        activity = 1.38

    tdee = bmr * activity
    goal_key = goal.lower()
    if goal_key == "cut":
        calories = max(1400, round(tdee - 400))
    elif goal_key == "bulk":
        calories = round(tdee + 300)
    else:
        calories = round(tdee)

    protein = max(90, round(weight_kg * 1.9))
    fat = max(45, round((calories * 0.25) / 9.0))
    carbs = max(80, round((calories - protein * 4 - fat * 9) / 4.0))

    return {
        "calorie_target": int(calories),
        "protein_target": int(protein),
        "carbs_target": int(carbs),
        "fat_target": int(fat),
        "step_target": 8000,
        "water_target_ml": 2500,
    }


def xp_to_level(xp: int) -> dict[str, int]:
    """Convert cumulative XP to level and progress within current level."""
    xp = max(0, int(xp))
    level = 1
    remaining = xp
    threshold = 100
    while remaining >= threshold:
        remaining -= threshold
        level += 1
        threshold = 100 + (level - 1) * 50
    return {
        "xp": xp,
        "level": level,
        "xp_in_level": remaining,
        "xp_for_next": threshold,
    }


def _ex(name: str, muscle: str, sets: int, reps: str, notes: str = "") -> dict[str, Any]:
    return {
        "name": name,
        "muscle": muscle,
        "sets": sets,
        "reps": reps,
        "notes": notes,
    }


def _templates_by_equipment(equipment: str) -> dict[str, list[dict[str, Any]]]:
    eq = equipment.lower()
    if eq == "bodyweight":
        return {
            "Push": [
                _ex("Push-Ups", "chest", 4, "12-15"),
                _ex("Pike Push-Ups", "shoulders", 3, "8-12"),
                _ex("Diamond Push-Ups", "triceps", 3, "10-12"),
                _ex("Plank Shoulder Taps", "core", 3, "20"),
            ],
            "Pull": [
                _ex("Inverted Rows / Towel Rows", "back", 4, "10-12"),
                _ex("Doorframe / Chin-Up Negatives", "biceps", 3, "6-10"),
                _ex("Dead Hang Hold", "forearms", 3, "30s"),
                _ex("Superman Hold", "back", 3, "30s"),
            ],
            "Legs & Core": [
                _ex("Bulgarian Split Squats", "quads", 4, "10/leg"),
                _ex("Single-Leg Glute Bridge", "glutes", 3, "12/leg"),
                _ex("Nordic / Sliding Leg Curls", "hamstrings", 3, "8-10"),
                _ex("Standing Calf Raises", "calves", 3, "20"),
                _ex("Hollow Body Hold", "core", 3, "30s"),
            ],
            "Upper": [
                _ex("Incline / Standard Push-Ups", "chest", 4, "12-15"),
                _ex("Inverted Rows", "back", 4, "10-12"),
                _ex("Pike Push-Ups", "shoulders", 3, "8-10"),
                _ex("Bench Dips", "triceps", 3, "12"),
                _ex("Towel Hammer Curls", "biceps", 3, "12"),
            ],
            "Lower": [
                _ex("Tempo Bodyweight Squats", "quads", 4, "15"),
                _ex("Hip Thrusts", "glutes", 4, "15"),
                _ex("Good Mornings (BW)", "hamstrings", 3, "15"),
                _ex("Single-Leg Calf Raises", "calves", 3, "15/leg"),
                _ex("Bicycle Crunches", "core", 3, "20"),
            ],
            "Full Body": [
                _ex("Push-Ups", "chest", 3, "12"),
                _ex("Inverted Rows", "back", 3, "10"),
                _ex("Reverse Lunges", "quads", 3, "12/leg"),
                _ex("Glute Bridges", "glutes", 3, "15"),
                _ex("Plank", "core", 3, "45s"),
            ],
        }
    if eq == "dumbbells":
        return {
            "Push": [
                _ex("Dumbbell Bench / Floor Press", "chest", 4, "10-12"),
                _ex("Dumbbell Overhead Press", "shoulders", 3, "10"),
                _ex("Incline Dumbbell Fly", "chest", 3, "12"),
                _ex("Overhead Triceps Extension", "triceps", 3, "12"),
            ],
            "Pull": [
                _ex("One-Arm Dumbbell Row", "back", 4, "10/side"),
                _ex("Dumbbell Rear Delt Raise", "shoulders", 3, "12-15"),
                _ex("Dumbbell Bicep Curls", "biceps", 3, "12"),
                _ex("Hammer Curls", "forearms", 3, "12"),
            ],
            "Legs & Core": [
                _ex("Goblet Squats", "quads", 4, "10-12"),
                _ex("Dumbbell Romanian Deadlift", "hamstrings", 4, "10"),
                _ex("Dumbbell Glute Bridge", "glutes", 3, "12"),
                _ex("Dumbbell Standing Calf Raise", "calves", 3, "15"),
                _ex("Weighted Russian Twists", "core", 3, "20"),
            ],
            "Upper": [
                _ex("Dumbbell Bench Press", "chest", 4, "10"),
                _ex("Bent-Over Dumbbell Row", "back", 4, "10"),
                _ex("Lateral Raises", "shoulders", 3, "12-15"),
                _ex("Dumbbell Curls", "biceps", 3, "12"),
                _ex("Skullcrushers", "triceps", 3, "12"),
            ],
            "Lower": [
                _ex("Dumbbell Split Squats", "quads", 4, "10/leg"),
                _ex("Dumbbell RDL", "hamstrings", 4, "10"),
                _ex("Dumbbell Hip Thrusts", "glutes", 3, "12"),
                _ex("Single-Leg Calf Raises", "calves", 3, "15"),
                _ex("Dead Bugs", "core", 3, "12/side"),
            ],
            "Full Body": [
                _ex("Goblet Squats", "quads", 3, "12"),
                _ex("Dumbbell Floor Press", "chest", 3, "12"),
                _ex("One-Arm Dumbbell Row", "back", 3, "10/side"),
                _ex("Dumbbell Shoulder Press", "shoulders", 3, "10"),
                _ex("Plank Pull-Throughs", "core", 3, "12"),
            ],
        }
    return {
        "Push": [
            _ex("Barbell / Machine Bench Press", "chest", 4, "8-10"),
            _ex("Seated Dumbbell Shoulder Press", "shoulders", 3, "10"),
            _ex("Cable Chest Fly", "chest", 3, "12"),
            _ex("Cable Triceps Pushdown", "triceps", 3, "12"),
        ],
        "Pull": [
            _ex("Lat Pulldown / Pull-Ups", "back", 4, "8-12"),
            _ex("Seated Cable Row", "back", 4, "10"),
            _ex("EZ-Bar Bicep Curl", "biceps", 3, "10-12"),
            _ex("Reverse Wrist / Hammer Curl", "forearms", 3, "12"),
        ],
        "Legs & Core": [
            _ex("Barbell Back Squat / Leg Press", "quads", 4, "8-10"),
            _ex("Romanian Deadlift", "hamstrings", 4, "8-10"),
            _ex("Hip Thrust Machine", "glutes", 3, "10-12"),
            _ex("Seated Calf Raise", "calves", 3, "15"),
            _ex("Cable Crunch", "core", 3, "15"),
        ],
        "Upper": [
            _ex("Incline Barbell Press", "chest", 4, "8-10"),
            _ex("Chest-Supported Row", "back", 4, "10"),
            _ex("Cable Lateral Raise", "shoulders", 3, "12-15"),
            _ex("Incline Dumbbell Curl", "biceps", 3, "12"),
            _ex("Overhead Cable Extension", "triceps", 3, "12"),
        ],
        "Lower": [
            _ex("Hack Squat / Leg Press", "quads", 4, "10"),
            _ex("Seated Leg Curl", "hamstrings", 4, "12"),
            _ex("Bulgarian Split Squat", "glutes", 3, "10/leg"),
            _ex("Standing Calf Raise", "calves", 3, "15"),
            _ex("Hanging Knee Raises", "core", 3, "12"),
        ],
        "Full Body": [
            _ex("Leg Press", "quads", 3, "10"),
            _ex("Machine Chest Press", "chest", 3, "10"),
            _ex("Lat Pulldown", "back", 3, "10"),
            _ex("Lateral Raises", "shoulders", 3, "12"),
            _ex("Hanging Leg Raises", "core", 3, "12"),
        ],
    }


def build_fallback_split(equipment: str, days: int) -> list[dict[str, Any]]:
    """Return a clean starter split for equipment ('bodyweight'|'dumbbells'|'full_gym') and 3..6 days."""
    templates = _templates_by_equipment(equipment)
    if days <= 3:
        sequence = ["Push", "Pull", "Legs & Core"]
    elif days == 4:
        sequence = ["Upper", "Lower", "Push", "Pull"]
    elif days == 5:
        sequence = ["Push", "Pull", "Legs & Core", "Upper", "Lower"]
    else:
        sequence = ["Push", "Pull", "Legs & Core", "Push", "Pull", "Full Body"]

    split_days: list[dict[str, Any]] = []
    for idx, label in enumerate(sequence):
        exercises = [dict(item) for item in templates[label]]
        muscles = sorted({ex["muscle"] for ex in exercises})
        split_days.append(
            {
                "day_index": idx,
                "name": f"Day {idx + 1} · {label}",
                "target_muscles": muscles,
                "exercises": exercises,
            }
        )
    return split_days


def _days_since(date_str: str, today_str: str) -> int | None:
    if not date_str:
        return None
    try:
        d1 = date.fromisoformat(date_str)
        d2 = date.fromisoformat(today_str)
        return (d2 - d1).days
    except ValueError:
        return None


def compute_anatomy_states(
    *,
    today: str,
    is_rest_day: bool,
    exercises: list[dict[str, Any]],
    muscle_xp_map: dict[str, dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    """Compute visual status, progress, and XP metadata for every canonical muscle."""
    target_totals: dict[str, int] = {m: 0 for m in CANONICAL_MUSCLES}
    done_totals: dict[str, int] = {m: 0 for m in CANONICAL_MUSCLES}

    if not is_rest_day:
        for ex in exercises:
            muscle = ex.get("muscle", "")
            if muscle not in target_totals:
                continue
            sets_done = ex.get("sets_completed") or []
            total_sets = max(int(ex.get("target_sets", len(sets_done) or 1)), len(sets_done))
            target_totals[muscle] += total_sets
            done_totals[muscle] += sum(1 for done in sets_done if done)

    states: dict[str, dict[str, Any]] = {}
    for muscle in CANONICAL_MUSCLES:
        xp_row = muscle_xp_map.get(muscle, {})
        xp_info = xp_to_level(int(xp_row.get("xp", 0)))
        last_worked = xp_row.get("last_worked_date", "")
        days_ago = _days_since(last_worked, today)
        is_recovering = days_ago is not None and 1 <= days_ago <= 2

        target_sets = target_totals[muscle]
        done_sets = done_totals[muscle]
        if target_sets > 0:
            progress = round(min(1.0, done_sets / target_sets), 3)
            status = "completed" if done_sets >= target_sets else "targeted"
        elif is_recovering:
            progress = 0.0
            status = "recovering"
        else:
            progress = 0.0
            status = "resting"

        states[muscle] = {
            "muscle": muscle,
            "status": status,
            "progress": progress,
            "target_sets": target_sets,
            "completed_sets": done_sets,
            "last_worked_date": last_worked,
            **xp_info,
        }
    return states


def evaluate_quests(
    *,
    water_ml: int,
    water_target_ml: int,
    steps: int,
    step_target: int,
    workout_completed: bool,
    is_rest_day: bool,
    meals_count: int,
) -> list[dict[str, Any]]:
    """Return the 3 daily mini-quests with live progress and completion status."""
    water_done = water_ml >= max(1, water_target_ml)
    steps_done = steps >= max(1, step_target)
    if is_rest_day:
        third_title = "Recovery Day: Log a meal & stay active"
        third_target = 1
        third_current = 1 if meals_count >= 1 else 0
        third_done = meals_count >= 1
    else:
        third_title = "Complete today's workout split"
        third_target = 1
        third_current = 1 if workout_completed else 0
        third_done = workout_completed

    return [
        {
            "quest_key": "water",
            "title": f"Hydrate ({water_target_ml}ml)",
            "target_value": water_target_ml,
            "current_value": water_ml,
            "xp_reward": 25,
            "completed": water_done,
        },
        {
            "quest_key": "steps",
            "title": f"Hit {step_target:,} steps",
            "target_value": step_target,
            "current_value": steps,
            "xp_reward": 30,
            "completed": steps_done,
        },
        {
            "quest_key": "workout_or_recovery",
            "title": third_title,
            "target_value": third_target,
            "current_value": third_current,
            "xp_reward": 50,
            "completed": third_done,
        },
    ]


def evaluate_streak_qualified(
    *,
    completed_sets_count: int,
    water_ml: int,
    water_target_ml: int,
    steps: int,
    step_target: int,
    meals_count: int,
) -> bool:
    """Keep streak alive on workout days (>=1 set) or rest days (>=2 daily habits)."""
    if completed_sets_count >= 1:
        return True
    habits_hit = 0
    if water_ml >= max(1, water_target_ml):
        habits_hit += 1
    if steps >= max(1, step_target):
        habits_hit += 1
    if meals_count >= 1:
        habits_hit += 1
    return habits_hit >= 2
