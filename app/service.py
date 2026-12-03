"""Core application service layer coordinating SQLite state, XP, splits, and history."""

from __future__ import annotations

import json
import math
import sqlite3
from datetime import date, datetime, timedelta, timezone
from typing import Any

from app.fitness import (
    CANONICAL_MUSCLES,
    COACH_PERSONAS,
    build_fallback_split,
    calculate_targets,
    compute_anatomy_states,
    evaluate_quests,
    evaluate_streak_qualified,
    xp_to_level,
)
from app.ollama_client import OllamaClient, OllamaError, normalize_muscle


class ValidationError(ValueError):
    """Raised on invalid client input (mapped to HTTP 400)."""


class NotFoundError(LookupError):
    """Raised when a requested entity does not exist (mapped to HTTP 404)."""


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def today_str() -> str:
    return date.today().isoformat()


def _validate_date(value: str | None) -> str:
    if not value:
        return today_str()
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError as exc:
        raise ValidationError(f"Invalid date '{value}', expected YYYY-MM-DD.") from exc


def _to_int(
    value: Any,
    field: str,
    *,
    min_value: int | None = None,
    max_value: int | None = None,
) -> int:
    if value is None or isinstance(value, bool) or value == "":
        raise ValidationError(f"'{field}' must be an integer.")
    try:
        num = float(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"'{field}' must be an integer.") from exc
    if not math.isfinite(num):
        raise ValidationError(f"'{field}' must be finite.")
    result = int(round(num))
    if min_value is not None and result < min_value:
        raise ValidationError(f"'{field}' must be at least {min_value}.")
    if max_value is not None and result > max_value:
        raise ValidationError(f"'{field}' must be at most {max_value}.")
    return result


def _to_float(
    value: Any,
    field: str,
    *,
    min_value: float | None = None,
    max_value: float | None = None,
) -> float:
    if value is None or isinstance(value, bool) or value == "":
        raise ValidationError(f"'{field}' must be a number.")
    try:
        num = float(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"'{field}' must be a number.") from exc
    if not math.isfinite(num):
        raise ValidationError(f"'{field}' must be finite.")
    if min_value is not None and num < min_value:
        raise ValidationError(f"'{field}' must be at least {min_value}.")
    if max_value is not None and num > max_value:
        raise ValidationError(f"'{field}' must be at most {max_value}.")
    return num


def _row_to_dict(row: sqlite3.Row | None) -> dict[str, Any] | None:
    return dict(row) if row is not None else None


def _get_split_days(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT id, day_index, name, target_muscles_json, exercises_json "
        "FROM split_days ORDER BY day_index ASC"
    ).fetchall()
    result = []
    for r in rows:
        result.append(
            {
                "id": r["id"],
                "day_index": r["day_index"],
                "name": r["name"],
                "target_muscles": json.loads(r["target_muscles_json"]),
                "exercises": json.loads(r["exercises_json"]),
            }
        )
    return result


def _replace_split_days(
    conn: sqlite3.Connection, split_days: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    if not isinstance(split_days, list) or not split_days or len(split_days) > 7:
        raise ValidationError("Provide between 1 and 7 split days.")
    validated: list[tuple[int, str, str, str]] = []
    for idx, day in enumerate(split_days):
        if not isinstance(day, dict):
            raise ValidationError(f"Split day {idx + 1} must be an object.")
        day_name = str(day.get("name", "")).strip()[:60]
        if not day_name:
            raise ValidationError(f"Split day {idx + 1} requires a name.")
        raw_exercises = day.get("exercises")
        if not isinstance(raw_exercises, list) or not raw_exercises:
            raise ValidationError(f"Split day '{day_name}' must have at least 1 exercise.")
        exercises = []
        for ex in raw_exercises:
            if not isinstance(ex, dict):
                raise ValidationError(f"Invalid exercise entry in '{day_name}'.")
            ex_name = str(ex.get("name", "")).strip()[:80]
            if not ex_name:
                raise ValidationError(f"Exercise in '{day_name}' requires a name.")
            muscle = normalize_muscle(str(ex.get("muscle", "core")))
            sets = _to_int(ex.get("sets", 3), "sets", min_value=1, max_value=8)
            reps = str(ex.get("reps", "10")).strip()[:24] or "10"
            exercises.append(
                {
                    "name": ex_name,
                    "muscle": muscle,
                    "sets": sets,
                    "reps": reps,
                    "notes": str(ex.get("notes", "")).strip()[:120],
                }
            )
        muscles = sorted({ex["muscle"] for ex in exercises})
        validated.append((idx, day_name, json.dumps(muscles), json.dumps(exercises)))

    conn.execute("DELETE FROM split_days")
    for row in validated:
        conn.execute(
            "INSERT INTO split_days (day_index, name, target_muscles_json, exercises_json) "
            "VALUES (?, ?, ?, ?)",
            row,
        )
    return _get_split_days(conn)


def _materialize_day_exercises(
    conn: sqlite3.Connection, target_date: str, split_day: dict[str, Any]
) -> None:
    for order, ex in enumerate(split_day["exercises"]):
        sets_count = max(1, int(ex.get("sets", 3)))
        sets_completed = [False] * sets_count
        set_weights: list[float | None] = [None] * sets_count
        set_reps: list[int | None] = [None] * sets_count
        conn.execute(
            "INSERT INTO session_exercises "
            "(date, split_day_id, name, muscle, target_sets, target_reps, "
            "sets_completed_json, set_weights_json, set_reps_json, sort_order, is_bonus) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)",
            (
                target_date,
                split_day["id"],
                ex["name"],
                normalize_muscle(ex["muscle"]),
                sets_count,
                str(ex.get("reps", "10")),
                json.dumps(sets_completed),
                json.dumps(set_weights),
                json.dumps(set_reps),
                order,
            ),
        )


def _ensure_daily_log(
    conn: sqlite3.Connection, target_date: str, split_days: list[dict[str, Any]]
) -> dict[str, Any]:
    row = conn.execute(
        "SELECT * FROM daily_logs WHERE date = ?", (target_date,)
    ).fetchone()
    if row is None:
        prog = conn.execute(
            "SELECT rotation_index FROM athlete_progress WHERE id = 1"
        ).fetchone()
        rot = int(prog["rotation_index"]) if prog else 0
        active_day = split_days[rot % len(split_days)] if split_days else None
        active_id = active_day["id"] if active_day else None
        conn.execute(
            "INSERT INTO daily_logs "
            "(date, steps, water_ml, is_rest_day, active_split_day_id, "
            "workout_completed, streak_qualified, updated_at) "
            "VALUES (?, 0, 0, 0, ?, 0, 0, ?)",
            (target_date, active_id, now_iso()),
        )
        if active_day is not None:
            _materialize_day_exercises(conn, target_date, active_day)
        row = conn.execute(
            "SELECT * FROM daily_logs WHERE date = ?", (target_date,)
        ).fetchone()
    else:
        split_ids = {d["id"] for d in split_days}
        if split_days and row["active_split_day_id"] not in split_ids:
            prog = conn.execute(
                "SELECT rotation_index FROM athlete_progress WHERE id = 1"
            ).fetchone()
            rot = int(prog["rotation_index"]) if prog else 0
            active_day = split_days[rot % len(split_days)]
            conn.execute(
                "UPDATE daily_logs SET active_split_day_id = ?, updated_at = ? WHERE date = ?",
                (active_day["id"], now_iso(), target_date),
            )
            existing_ex = conn.execute(
                "SELECT COUNT(*) AS c FROM session_exercises WHERE date = ?", (target_date,)
            ).fetchone()["c"]
            if existing_ex == 0 and not row["is_rest_day"]:
                _materialize_day_exercises(conn, target_date, active_day)
            row = conn.execute(
                "SELECT * FROM daily_logs WHERE date = ?", (target_date,)
            ).fetchone()
    return dict(row)


def _get_session_exercises(conn: sqlite3.Connection, target_date: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM session_exercises WHERE date = ? ORDER BY sort_order ASC, id ASC",
        (target_date,),
    ).fetchall()
    result = []
    for r in rows:
        result.append(
            {
                "id": r["id"],
                "date": r["date"],
                "split_day_id": r["split_day_id"],
                "name": r["name"],
                "muscle": r["muscle"],
                "target_sets": r["target_sets"],
                "target_reps": r["target_reps"],
                "sets_completed": json.loads(r["sets_completed_json"]),
                "set_weights": json.loads(r["set_weights_json"]),
                "set_reps": json.loads(r["set_reps_json"]),
                "sort_order": r["sort_order"],
                "is_bonus": bool(r["is_bonus"]),
            }
        )
    return result


def _get_meals(conn: sqlite3.Connection, target_date: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM meals WHERE date = ? ORDER BY id DESC", (target_date,)
    ).fetchall()
    return [dict(r) for r in rows]


def _sync_quests_and_streak(conn: sqlite3.Connection, target_date: str) -> None:
    profile = conn.execute("SELECT * FROM profile WHERE id = 1").fetchone()
    if profile is None:
        return
    daily = conn.execute(
        "SELECT * FROM daily_logs WHERE date = ?", (target_date,)
    ).fetchone()
    if daily is None:
        return
    exercises = _get_session_exercises(conn, target_date)
    meals_count = conn.execute(
        "SELECT COUNT(*) AS c FROM meals WHERE date = ?", (target_date,)
    ).fetchone()["c"]

    completed_sets = sum(
        sum(1 for done in ex["sets_completed"] if done) for ex in exercises
    )
    all_exercises_done = bool(exercises) and all(
        all(ex["sets_completed"]) for ex in exercises if ex["sets_completed"]
    )
    if not daily["is_rest_day"] and all_exercises_done and not daily["workout_completed"]:
        should_advance = not bool(daily["rotation_advanced"])
        conn.execute(
            "UPDATE daily_logs SET workout_completed = 1, "
            "rotation_advanced = 1, updated_at = ? WHERE date = ?",
            (now_iso(), target_date),
        )
        if should_advance:
            conn.execute(
                "UPDATE athlete_progress SET rotation_index = rotation_index + 1 WHERE id = 1"
            )
        daily = conn.execute(
            "SELECT * FROM daily_logs WHERE date = ?", (target_date,)
        ).fetchone()
    elif not daily["is_rest_day"] and not all_exercises_done and daily["workout_completed"]:
        conn.execute(
            "UPDATE daily_logs SET workout_completed = 0, updated_at = ? WHERE date = ?",
            (now_iso(), target_date),
        )
        daily = conn.execute(
            "SELECT * FROM daily_logs WHERE date = ?", (target_date,)
        ).fetchone()

    quests = evaluate_quests(
        water_ml=daily["water_ml"],
        water_target_ml=profile["water_target_ml"],
        steps=daily["steps"],
        step_target=profile["step_target"],
        workout_completed=bool(daily["workout_completed"]),
        is_rest_day=bool(daily["is_rest_day"]),
        meals_count=meals_count,
    )
    xp_delta = 0
    for q in quests:
        existing = conn.execute(
            "SELECT xp_awarded FROM daily_quests WHERE date = ? AND quest_key = ?",
            (target_date, q["quest_key"]),
        ).fetchone()
        already_awarded = bool(existing["xp_awarded"]) if existing else False
        award_now = q["completed"] and not already_awarded
        if award_now:
            xp_delta += q["xp_reward"]
        conn.execute(
            "INSERT INTO daily_quests "
            "(date, quest_key, title, target_value, current_value, xp_reward, completed, xp_awarded) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(date, quest_key) DO UPDATE SET "
            "title=excluded.title, target_value=excluded.target_value, "
            "current_value=excluded.current_value, completed=excluded.completed, "
            "xp_awarded=MAX(daily_quests.xp_awarded, excluded.xp_awarded)",
            (
                target_date,
                q["quest_key"],
                q["title"],
                q["target_value"],
                q["current_value"],
                q["xp_reward"],
                1 if q["completed"] else 0,
                1 if (already_awarded or award_now) else 0,
            ),
        )

    if xp_delta > 0:
        _add_athlete_xp(conn, xp_delta)

    qualified = evaluate_streak_qualified(
        completed_sets_count=completed_sets,
        water_ml=daily["water_ml"],
        water_target_ml=profile["water_target_ml"],
        steps=daily["steps"],
        step_target=profile["step_target"],
        meals_count=meals_count,
    )
    if qualified and not daily["streak_qualified"]:
        conn.execute(
            "UPDATE daily_logs SET streak_qualified = 1, updated_at = ? WHERE date = ?",
            (now_iso(), target_date),
        )
        prog = conn.execute("SELECT * FROM athlete_progress WHERE id = 1").fetchone()
        last_date = prog["last_streak_date"]
        cur_streak = int(prog["current_streak"])
        longest = int(prog["longest_streak"])
        if last_date != target_date:
            yesterday = (date.fromisoformat(target_date) - timedelta(days=1)).isoformat()
            if last_date == yesterday:
                cur_streak += 1
            elif not last_date or target_date > last_date:
                cur_streak = 1
            longest = max(longest, cur_streak)
            new_last = max(last_date, target_date) if last_date else target_date
            conn.execute(
                "UPDATE athlete_progress SET current_streak = ?, longest_streak = ?, "
                "last_streak_date = ? WHERE id = 1",
                (cur_streak, longest, new_last),
            )


def _add_athlete_xp(conn: sqlite3.Connection, delta: int) -> None:
    prog = conn.execute("SELECT xp FROM athlete_progress WHERE id = 1").fetchone()
    new_xp = max(0, int(prog["xp"]) + delta)
    lvl = xp_to_level(new_xp)["level"]
    conn.execute(
        "UPDATE athlete_progress SET xp = ?, level = ? WHERE id = 1",
        (new_xp, lvl),
    )


def _add_muscle_xp(
    conn: sqlite3.Connection, muscle: str, delta: int, worked_date: str
) -> None:
    row = conn.execute(
        "SELECT xp, last_worked_date FROM muscle_xp WHERE muscle = ?", (muscle,)
    ).fetchone()
    cur_xp = int(row["xp"]) if row else 0
    new_xp = max(0, cur_xp + delta)
    lvl = xp_to_level(new_xp)["level"]
    last_date = (
        worked_date
        if delta > 0 and (not row or worked_date >= row["last_worked_date"])
        else (row["last_worked_date"] if row else "")
    )
    conn.execute(
        "INSERT INTO muscle_xp (muscle, xp, level, last_worked_date) "
        "VALUES (?, ?, ?, ?) "
        "ON CONFLICT(muscle) DO UPDATE SET xp=excluded.xp, level=excluded.level, "
        "last_worked_date=excluded.last_worked_date",
        (muscle, new_xp, lvl, last_date),
    )


def get_state(
    conn: sqlite3.Connection,
    target_date: str | None,
    ollama_client: OllamaClient,
    check_ollama: bool = True,
) -> dict[str, Any]:
    day = _validate_date(target_date)
    profile_row = conn.execute("SELECT * FROM profile WHERE id = 1").fetchone()
    if profile_row is None:
        ollama_status = (
            ollama_client.health_and_models("http://127.0.0.1:11434")
            if check_ollama
            else {"reachable": False, "models": []}
        )
        return {
            "onboarded": False,
            "date": day,
            "ollama": ollama_status,
        }

    profile = dict(profile_row)
    split_days = _get_split_days(conn)
    daily_log = _ensure_daily_log(conn, day, split_days)
    _sync_quests_and_streak(conn, day)
    daily_log = dict(
        conn.execute("SELECT * FROM daily_logs WHERE date = ?", (day,)).fetchone()
    )
    daily_log["is_rest_day"] = bool(daily_log["is_rest_day"])
    daily_log["workout_completed"] = bool(daily_log["workout_completed"])
    daily_log["streak_qualified"] = bool(daily_log["streak_qualified"])

    exercises = _get_session_exercises(conn, day)
    meals = _get_meals(conn, day)
    nutrition_totals = {
        "calories": sum(int(m["calories"]) for m in meals),
        "protein_g": round(sum(float(m["protein_g"]) for m in meals), 1),
        "carbs_g": round(sum(float(m["carbs_g"]) for m in meals), 1),
        "fat_g": round(sum(float(m["fat_g"]) for m in meals), 1),
    }

    muscle_rows = {
        r["muscle"]: dict(r)
        for r in conn.execute("SELECT * FROM muscle_xp").fetchall()
    }
    anatomy = compute_anatomy_states(
        today=day,
        is_rest_day=daily_log["is_rest_day"],
        exercises=exercises,
        muscle_xp_map=muscle_rows,
    )

    prog_row = dict(
        conn.execute("SELECT * FROM athlete_progress WHERE id = 1").fetchone()
    )
    athlete_xp_info = xp_to_level(prog_row["xp"])
    athlete = {**prog_row, **athlete_xp_info}

    quests_rows = conn.execute(
        "SELECT quest_key, title, target_value, current_value, xp_reward, completed "
        "FROM daily_quests WHERE date = ?",
        (day,),
    ).fetchall()
    quests = [
        {**dict(q), "completed": bool(q["completed"])}
        for q in quests_rows
    ]

    reco_row = conn.execute(
        "SELECT date, persona, summary, tip_type, updated_at FROM reco_cache WHERE date = ?",
        (day,),
    ).fetchone()
    reco = dict(reco_row) if reco_row else None

    active_split = next(
        (d for d in split_days if d["id"] == daily_log["active_split_day_id"]),
        None,
    )
    payload: dict[str, Any] = {
        "onboarded": True,
        "date": day,
        "profile": profile,
        "daily_log": daily_log,
        "active_split_day": active_split,
        "split_days": split_days,
        "exercises": exercises,
        "meals": meals,
        "nutrition_totals": nutrition_totals,
        "anatomy": anatomy,
        "athlete": athlete,
        "quests": quests,
        "reco": reco,
    }
    if check_ollama:
        payload["ollama"] = ollama_client.health_and_models(profile["ollama_url"])
    return payload


def complete_onboarding(
    conn: sqlite3.Connection,
    payload: dict[str, Any],
    ollama_client: OllamaClient,
    target_date: str | None = None,
    pre_generated_split: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    age = _to_int(payload.get("age", 25), "age", min_value=13, max_value=100)
    height_cm = _to_float(payload.get("height_cm", 175.0), "height_cm", min_value=100.0, max_value=250.0)
    weight_kg = _to_float(payload.get("weight_kg", 75.0), "weight_kg", min_value=20.0, max_value=500.0)
    sex = str(payload.get("sex", "male")).lower()
    if sex not in {"male", "female"}:
        sex = "male"
    unit = str(payload.get("unit", "kg")).lower()
    if unit not in {"kg", "lbs"}:
        unit = "kg"
    goal = str(payload.get("goal", "maintain")).lower()
    if goal not in {"cut", "maintain", "bulk"}:
        goal = "maintain"
    equipment = str(payload.get("equipment", "dumbbells")).lower()
    if equipment not in {"bodyweight", "dumbbells", "full_gym"}:
        equipment = "dumbbells"
    workouts_per_week = _to_int(
        payload.get("workouts_per_week", 4), "workouts_per_week", min_value=3, max_value=6
    )
    persona = str(payload.get("coach_persona", "supportive")).lower()
    if persona not in COACH_PERSONAS:
        persona = "supportive"

    defaults = calculate_targets(
        age=age,
        height_cm=height_cm,
        weight_kg=weight_kg,
        sex=sex,
        goal=goal,
        workouts_per_week=workouts_per_week,
    )
    calorie_target = _to_int(payload.get("calorie_target") or defaults["calorie_target"], "calorie_target", min_value=800, max_value=10000)
    protein_target = _to_int(payload.get("protein_target") or defaults["protein_target"], "protein_target", min_value=20, max_value=600)
    carbs_target = _to_int(payload.get("carbs_target") or defaults["carbs_target"], "carbs_target", min_value=0, max_value=1500)
    fat_target = _to_int(payload.get("fat_target") or defaults["fat_target"], "fat_target", min_value=10, max_value=500)
    step_target = _to_int(payload.get("step_target") or defaults["step_target"], "step_target", min_value=500, max_value=100000)
    water_target_ml = _to_int(payload.get("water_target_ml") or defaults["water_target_ml"], "water_target_ml", min_value=250, max_value=15000)
    ollama_url = str(payload.get("ollama_url") or "http://127.0.0.1:11434").strip()
    ollama_model = str(payload.get("ollama_model") or "").strip()
    nickname = str(payload.get("nickname") or "").strip()[:40]
    ts = now_iso()

    conn.execute(
        """
        INSERT INTO profile (
            id, nickname, age, height_cm, weight_kg, sex, unit, goal, equipment,
            workouts_per_week, calorie_target, protein_target, carbs_target, fat_target,
            step_target, water_target_ml, coach_persona, ollama_url, ollama_model,
            created_at, updated_at
        ) VALUES (1, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(id) DO UPDATE SET
            nickname=excluded.nickname, age=excluded.age, height_cm=excluded.height_cm,
            weight_kg=excluded.weight_kg, sex=excluded.sex, unit=excluded.unit,
            goal=excluded.goal, equipment=excluded.equipment,
            workouts_per_week=excluded.workouts_per_week,
            calorie_target=excluded.calorie_target, protein_target=excluded.protein_target,
            carbs_target=excluded.carbs_target, fat_target=excluded.fat_target,
            step_target=excluded.step_target, water_target_ml=excluded.water_target_ml,
            coach_persona=excluded.coach_persona, ollama_url=excluded.ollama_url,
            ollama_model=excluded.ollama_model, updated_at=excluded.updated_at
        """,
        (
            nickname, age, height_cm, weight_kg, sex, unit, goal, equipment,
            workouts_per_week, calorie_target, protein_target, carbs_target, fat_target,
            step_target, water_target_ml, persona, ollama_url, ollama_model, ts, ts,
        ),
    )

    day = _validate_date(target_date)
    existing_weight = conn.execute(
        "SELECT COUNT(*) AS c FROM weight_logs"
    ).fetchone()["c"]
    if existing_weight == 0:
        conn.execute(
            "INSERT INTO weight_logs (date, weight_kg, note, created_at) VALUES (?, ?, ?, ?)",
            (day, weight_kg, "Starting weight", ts),
        )

    split_days = pre_generated_split
    if split_days is None and ollama_model and payload.get("use_ai_split", True):
        try:
            split_days = ollama_client.generate_split(
                ollama_url,
                ollama_model,
                {
                    "goal": goal,
                    "equipment": equipment,
                    "workouts_per_week": workouts_per_week,
                },
            )
        except OllamaError:
            split_days = None

    if split_days is None:
        split_days = build_fallback_split(equipment, workouts_per_week)

    _replace_split_days(conn, split_days)
    conn.execute("DELETE FROM session_exercises WHERE date = ?", (day,))
    conn.execute("DELETE FROM daily_logs WHERE date = ?", (day,))
    return get_state(conn, day, ollama_client)


def update_profile(
    conn: sqlite3.Connection, payload: dict[str, Any], ollama_client: OllamaClient
) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM profile WHERE id = 1").fetchone()
    if row is None:
        raise NotFoundError("Profile not found; complete onboarding first.")
    allowed_enums: dict[str, set[str]] = {
        "sex": {"male", "female"},
        "unit": {"kg", "lbs"},
        "goal": {"cut", "maintain", "bulk"},
        "equipment": {"bodyweight", "dumbbells", "full_gym"},
        "coach_persona": set(COACH_PERSONAS),
    }
    allowed_str = {"nickname", "ollama_url", "ollama_model", *allowed_enums}
    allowed_int = {
        "age", "workouts_per_week", "calorie_target", "protein_target",
        "carbs_target", "fat_target", "step_target", "water_target_ml", "port",
    }
    allowed_float = {"height_cm", "weight_kg"}

    updates: dict[str, Any] = {}
    for k, v in payload.items():
        if k in allowed_str and v is not None:
            val_s = str(v).strip()
            if k in allowed_enums and val_s not in allowed_enums[k]:
                raise ValidationError(f"Invalid {k}: '{val_s}'.")
            if k == "ollama_url" and not (val_s.startswith("http://") or val_s.startswith("https://")):
                raise ValidationError("ollama_url must start with http:// or https://.")
            updates[k] = val_s
        elif k in allowed_int and v is not None:
            updates[k] = _to_int(v, k, min_value=1)
        elif k in allowed_float and v is not None:
            updates[k] = _to_float(v, k, min_value=1.0)

    if updates:
        updates["updated_at"] = now_iso()
        cols = ", ".join(f"{k} = ?" for k in updates)
        conn.execute(
            f"UPDATE profile SET {cols} WHERE id = 1",
            list(updates.values()),
        )
    return get_state(conn, payload.get("date"), ollama_client, check_ollama=False)


def update_steps(
    conn: sqlite3.Connection,
    target_date: str | None,
    payload: dict[str, Any],
    ollama_client: OllamaClient,
) -> dict[str, Any]:
    day = _validate_date(target_date)
    split_days = _get_split_days(conn)
    daily = _ensure_daily_log(conn, day, split_days)

    if "steps" in payload and payload["steps"] is not None:
        new_steps = _to_int(payload["steps"], "steps", min_value=0)
    elif "delta" in payload and payload["delta"] is not None:
        delta = _to_int(payload["delta"], "delta", min_value=0)
        new_steps = daily["steps"] + delta
    else:
        raise ValidationError("Provide 'delta' or 'steps'.")

    conn.execute(
        "UPDATE daily_logs SET steps = ?, updated_at = ? WHERE date = ?",
        (new_steps, now_iso(), day),
    )
    return get_state(conn, day, ollama_client, check_ollama=False)


def update_water(
    conn: sqlite3.Connection,
    target_date: str | None,
    payload: dict[str, Any],
    ollama_client: OllamaClient,
) -> dict[str, Any]:
    day = _validate_date(target_date)
    split_days = _get_split_days(conn)
    daily = _ensure_daily_log(conn, day, split_days)

    if "water_ml" in payload and payload["water_ml"] is not None:
        new_water = _to_int(payload["water_ml"], "water_ml", min_value=0)
    elif "delta_ml" in payload and payload["delta_ml"] is not None:
        delta = _to_int(payload["delta_ml"], "delta_ml", min_value=0)
        new_water = daily["water_ml"] + delta
    else:
        raise ValidationError("Provide 'delta_ml' or 'water_ml'.")

    conn.execute(
        "UPDATE daily_logs SET water_ml = ?, updated_at = ? WHERE date = ?",
        (new_water, now_iso(), day),
    )
    return get_state(conn, day, ollama_client, check_ollama=False)


def log_weight(
    conn: sqlite3.Connection,
    target_date: str | None,
    payload: dict[str, Any],
    ollama_client: OllamaClient,
) -> dict[str, Any]:
    day = _validate_date(target_date)
    try:
        raw_weight = float(payload.get("weight", payload.get("weight_kg", 0)))
    except (TypeError, ValueError) as exc:
        raise ValidationError("Weight must be a number.") from exc
    if raw_weight <= 20 or raw_weight > 500:
        raise ValidationError("Weight must be between 20 and 500.")
    unit = str(payload.get("unit", "kg")).lower()
    weight_kg = round(raw_weight / 2.20462, 2) if unit == "lbs" else round(raw_weight, 2)
    note = str(payload.get("note", "")).strip()[:120]
    ts = now_iso()
    conn.execute(
        "INSERT INTO weight_logs (date, weight_kg, note, created_at) VALUES (?, ?, ?, ?)",
        (day, weight_kg, note, ts),
    )
    conn.execute(
        "UPDATE profile SET weight_kg = ?, updated_at = ? WHERE id = 1",
        (weight_kg, ts),
    )
    return get_state(conn, day, ollama_client, check_ollama=False)


def toggle_rest_day(
    conn: sqlite3.Connection,
    target_date: str | None,
    is_rest_day: bool,
    ollama_client: OllamaClient,
) -> dict[str, Any]:
    day = _validate_date(target_date)
    split_days = _get_split_days(conn)
    _ensure_daily_log(conn, day, split_days)
    conn.execute(
        "UPDATE daily_logs SET is_rest_day = ?, updated_at = ? WHERE date = ?",
        (1 if is_rest_day else 0, now_iso(), day),
    )
    return get_state(conn, day, ollama_client, check_ollama=False)


def advance_split(
    conn: sqlite3.Connection,
    target_date: str | None,
    ollama_client: OllamaClient,
) -> dict[str, Any]:
    day = _validate_date(target_date)
    split_days = _get_split_days(conn)
    if not split_days:
        raise ValidationError("No workout split configured.")
    daily = _ensure_daily_log(conn, day, split_days)
    prog = conn.execute(
        "SELECT rotation_index FROM athlete_progress WHERE id = 1"
    ).fetchone()
    if daily["rotation_advanced"]:
        next_rot = int(prog["rotation_index"]) % len(split_days)
    else:
        next_rot = (int(prog["rotation_index"]) + 1) % len(split_days)
        conn.execute(
            "UPDATE athlete_progress SET rotation_index = ? WHERE id = 1",
            (next_rot,),
        )
    next_day = split_days[next_rot]
    conn.execute(
        "UPDATE daily_logs SET active_split_day_id = ?, is_rest_day = 0, "
        "workout_completed = 0, rotation_advanced = 0, updated_at = ? WHERE date = ?",
        (next_day["id"], now_iso(), day),
    )
    conn.execute(
        "DELETE FROM session_exercises WHERE date = ? AND is_bonus = 0", (day,)
    )
    _materialize_day_exercises(conn, day, next_day)
    return get_state(conn, day, ollama_client, check_ollama=False)


def add_exercise_to_day(
    conn: sqlite3.Connection,
    target_date: str | None,
    payload: dict[str, Any],
    ollama_client: OllamaClient,
) -> dict[str, Any]:
    day = _validate_date(target_date)
    name = str(payload.get("name", "")).strip()
    if not name:
        raise ValidationError("Exercise name is required.")
    muscle = normalize_muscle(str(payload.get("muscle", "core")))
    sets_count = _to_int(payload.get("sets", 3), "sets", min_value=1, max_value=8)
    reps = str(payload.get("reps", "10")).strip()[:24] or "10"
    split_days = _get_split_days(conn)
    daily = _ensure_daily_log(conn, day, split_days)

    max_order = conn.execute(
        "SELECT COALESCE(MAX(sort_order), -1) AS m FROM session_exercises WHERE date = ?",
        (day,),
    ).fetchone()["m"]
    conn.execute(
        "INSERT INTO session_exercises "
        "(date, split_day_id, name, muscle, target_sets, target_reps, "
        "sets_completed_json, set_weights_json, set_reps_json, sort_order, is_bonus) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (
            day,
            daily["active_split_day_id"],
            name[:80],
            muscle,
            sets_count,
            reps,
            json.dumps([False] * sets_count),
            json.dumps([None] * sets_count),
            json.dumps([None] * sets_count),
            int(max_order) + 1,
            1 if payload.get("is_bonus", True) else 0,
        ),
    )
    return get_state(conn, day, ollama_client, check_ollama=False)


def patch_exercise(
    conn: sqlite3.Connection,
    exercise_id: int,
    payload: dict[str, Any],
    ollama_client: OllamaClient,
) -> dict[str, Any]:
    if not conn.in_transaction:
        conn.execute("BEGIN IMMEDIATE")
    row = conn.execute(
        "SELECT * FROM session_exercises WHERE id = ?", (exercise_id,)
    ).fetchone()
    if row is None:
        raise NotFoundError("Exercise not found.")

    sets_completed = list(json.loads(row["sets_completed_json"]))
    set_weights = list(json.loads(row["set_weights_json"]))
    set_reps = list(json.loads(row["set_reps_json"]))
    before_done = sum(1 for x in sets_completed if x)

    updated_completed = False
    updated_weights = False
    updated_reps = False

    if "complete_all" in payload and payload["complete_all"] is not None:
        flag = bool(payload["complete_all"])
        sets_completed = [flag] * len(sets_completed)
        updated_completed = True
    elif "set_index" in payload and payload["set_index"] is not None:
        idx = _to_int(payload["set_index"], "set_index", min_value=0, max_value=len(sets_completed) - 1)
        if "completed" in payload and payload["completed"] is not None:
            sets_completed[idx] = bool(payload["completed"])
            updated_completed = True
        if "weight" in payload:
            w = payload["weight"]
            if w is not None and w != "":
                set_weights[idx] = round(_to_float(w, "weight", min_value=0.0, max_value=2000.0), 2)
            else:
                set_weights[idx] = None
            updated_weights = True
        if "reps" in payload:
            rp = payload["reps"]
            if rp is not None and rp != "":
                set_reps[idx] = _to_int(rp, "reps", min_value=0, max_value=1000)
            else:
                set_reps[idx] = None
            updated_reps = True
    else:
        raise ValidationError("Provide 'set_index' or 'complete_all'.")

    after_done = sum(1 for x in sets_completed if x)
    delta_sets = after_done - before_done
    if delta_sets != 0:
        _add_muscle_xp(conn, row["muscle"], delta_sets * 15, row["date"])
        _add_athlete_xp(conn, delta_sets * 10)

    cols: list[str] = []
    vals: list[Any] = []
    if updated_completed:
        cols.append("sets_completed_json = ?")
        vals.append(json.dumps(sets_completed))
    if updated_weights:
        cols.append("set_weights_json = ?")
        vals.append(json.dumps(set_weights))
    if updated_reps:
        cols.append("set_reps_json = ?")
        vals.append(json.dumps(set_reps))
    if cols:
        vals.append(exercise_id)
        conn.execute(
            f"UPDATE session_exercises SET {', '.join(cols)} WHERE id = ?",
            vals,
        )
    return get_state(conn, row["date"], ollama_client, check_ollama=False)


def delete_exercise(
    conn: sqlite3.Connection, exercise_id: int, ollama_client: OllamaClient
) -> dict[str, Any]:
    row = conn.execute(
        "SELECT date FROM session_exercises WHERE id = ?", (exercise_id,)
    ).fetchone()
    if row is None:
        raise NotFoundError("Exercise not found.")
    day = row["date"]
    conn.execute("DELETE FROM session_exercises WHERE id = ?", (exercise_id,))
    return get_state(conn, day, ollama_client, check_ollama=False)


def update_splits(
    conn: sqlite3.Connection,
    split_days: list[dict[str, Any]],
    ollama_client: OllamaClient,
    target_date: str | None = None,
) -> dict[str, Any]:
    saved = _replace_split_days(conn, split_days)
    day = _validate_date(target_date)
    if saved:
        conn.execute(
            "UPDATE athlete_progress SET rotation_index = 0 WHERE id = 1"
        )
        _ensure_daily_log(conn, day, saved)
        conn.execute(
            "UPDATE daily_logs SET active_split_day_id = ?, workout_completed = 0, "
            "rotation_advanced = 0, updated_at = ? WHERE date = ?",
            (saved[0]["id"], now_iso(), day),
        )
        conn.execute(
            "DELETE FROM session_exercises WHERE date = ? AND is_bonus = 0", (day,)
        )
        _materialize_day_exercises(conn, day, saved[0])
    return get_state(conn, day, ollama_client, check_ollama=False)


def get_split_generation_profile(conn: sqlite3.Connection) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM profile WHERE id = 1").fetchone()
    if row is None:
        raise NotFoundError("Complete onboarding first.")
    return dict(row)


def generate_and_save_split(
    conn: sqlite3.Connection,
    ollama_client: OllamaClient,
    target_date: str | None = None,
) -> dict[str, Any]:
    profile = get_split_generation_profile(conn)
    if profile["ollama_model"]:
        split_days = ollama_client.generate_split(
            profile["ollama_url"], profile["ollama_model"], profile
        )
    else:
        split_days = build_fallback_split(
            profile["equipment"], int(profile["workouts_per_week"])
        )
    return update_splits(conn, split_days, ollama_client, target_date)


def add_meal(
    conn: sqlite3.Connection,
    target_date: str | None,
    payload: dict[str, Any],
    ollama_client: OllamaClient,
) -> dict[str, Any]:
    day = _validate_date(target_date)
    name = str(payload.get("name", "")).strip()
    if not name:
        raise ValidationError("Meal name is required.")
    calories = _to_int(payload.get("calories"), "calories", min_value=0, max_value=20000)
    protein = _to_float(payload.get("protein_g") if payload.get("protein_g") not in (None, "") else 0, "protein_g", min_value=0.0, max_value=1000.0)
    carbs = _to_float(payload.get("carbs_g") if payload.get("carbs_g") not in (None, "") else 0, "carbs_g", min_value=0.0, max_value=2000.0)
    fat = _to_float(payload.get("fat_g") if payload.get("fat_g") not in (None, "") else 0, "fat_g", min_value=0.0, max_value=1000.0)
    source = "ai" if payload.get("source") == "ai" else "manual"
    raw_input = str(payload.get("raw_input", "")).strip()[:240]

    split_days = _get_split_days(conn)
    _ensure_daily_log(conn, day, split_days)
    conn.execute(
        "INSERT INTO meals (date, name, calories, protein_g, carbs_g, fat_g, source, raw_input, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (day, name[:120], calories, round(protein, 1), round(carbs, 1), round(fat, 1), source, raw_input, now_iso()),
    )
    return get_state(conn, day, ollama_client, check_ollama=False)


def delete_meal(
    conn: sqlite3.Connection, meal_id: int, ollama_client: OllamaClient
) -> dict[str, Any]:
    row = conn.execute("SELECT date FROM meals WHERE id = ?", (meal_id,)).fetchone()
    if row is None:
        raise NotFoundError("Meal not found.")
    day = row["date"]
    conn.execute("DELETE FROM meals WHERE id = ?", (meal_id,))
    return get_state(conn, day, ollama_client, check_ollama=False)


def prepare_reco_context(
    conn: sqlite3.Connection,
    target_date: str | None,
    ollama_client: OllamaClient,
) -> dict[str, Any]:
    day = _validate_date(target_date)
    state = get_state(conn, day, ollama_client, check_ollama=False)
    if not state["onboarded"]:
        raise ValidationError("Complete onboarding first.")
    profile = state["profile"]
    totals = state["nutrition_totals"]
    remaining_cal = profile["calorie_target"] - totals["calories"]
    remaining_protein = round(profile["protein_target"] - totals["protein_g"], 1)
    return {
        "day": day,
        "state": state,
        "profile": profile,
        "persona": profile["coach_persona"],
        "remaining_cal": remaining_cal,
        "remaining_protein": remaining_protein,
        "context": {
            "goal": profile["goal"],
            "calories_consumed": totals["calories"],
            "calories_remaining": remaining_cal,
            "protein_remaining_g": remaining_protein,
            "water_ml": state["daily_log"]["water_ml"],
            "water_target_ml": profile["water_target_ml"],
            "steps": state["daily_log"]["steps"],
            "step_target": profile["step_target"],
            "is_rest_day": state["daily_log"]["is_rest_day"],
            "workout_completed": state["daily_log"]["workout_completed"],
            "split_day": state["active_split_day"]["name"] if state["active_split_day"] else "Rest",
        },
    }


def save_reco_result(
    conn: sqlite3.Connection,
    day: str,
    persona: str,
    reco: dict[str, str],
    ollama_client: OllamaClient,
) -> dict[str, Any]:
    ts = now_iso()
    conn.execute(
        "INSERT INTO reco_cache (date, persona, summary, tip_type, payload_json, updated_at) "
        "VALUES (?, ?, ?, ?, ?, ?) "
        "ON CONFLICT(date) DO UPDATE SET persona=excluded.persona, summary=excluded.summary, "
        "tip_type=excluded.tip_type, updated_at=excluded.updated_at",
        (day, persona, reco["summary"], reco["tip_type"], "{}", ts),
    )
    return get_state(conn, day, ollama_client, check_ollama=False)


def generate_smart_reco(
    conn: sqlite3.Connection,
    target_date: str | None,
    ollama_client: OllamaClient,
) -> dict[str, Any]:
    prep = prepare_reco_context(conn, target_date, ollama_client)
    profile = prep["profile"]
    if profile["ollama_model"]:
        reco = ollama_client.generate_reco(
            profile["ollama_url"], profile["ollama_model"], prep["context"], prep["persona"]
        )
    else:
        reco = _deterministic_fallback_reco(
            prep["state"], prep["remaining_cal"], prep["remaining_protein"]
        )
    return save_reco_result(conn, prep["day"], prep["persona"], reco, ollama_client)


def _deterministic_fallback_reco(
    state: dict[str, Any], remaining_cal: int, remaining_protein: float
) -> dict[str, str]:
    daily = state["daily_log"]
    profile = state["profile"]
    if daily["water_ml"] < profile["water_target_ml"] * 0.5:
        return {
            "summary": f"You're at {daily['water_ml']}ml water—knock back a 500ml glass right now to stay sharp.",
            "tip_type": "hydration",
        }
    if remaining_protein > 35:
        return {
            "summary": f"You have {remaining_cal} kcal and {remaining_protein}g protein left—aim for a lean protein meal next.",
            "tip_type": "nutrition",
        }
    if not daily["is_rest_day"] and not daily["workout_completed"]:
        return {
            "summary": "Check off your active sets to light up today's target muscles and keep your streak rolling.",
            "tip_type": "workout",
        }
    return {
        "summary": "Solid consistency today—hit your step goal and wrap up hydration before tonight.",
        "tip_type": "general",
    }


def get_history_month(conn: sqlite3.Connection, year_month: str | None) -> dict[str, Any]:
    if not year_month:
        year_month = date.today().strftime("%Y-%m")
    if len(year_month) != 7 or year_month[4] != "-":
        raise ValidationError("Expected month format YYYY-MM.")
    prefix = f"{year_month}-%"
    logs = conn.execute(
        "SELECT * FROM daily_logs WHERE date LIKE ? ORDER BY date ASC", (prefix,)
    ).fetchall()
    meal_sums = {
        r["date"]: {
            "calories": int(r["cal"] or 0),
            "protein_g": round(float(r["prot"] or 0), 1),
        }
        for r in conn.execute(
            "SELECT date, SUM(calories) AS cal, SUM(protein_g) AS prot "
            "FROM meals WHERE date LIKE ? GROUP BY date",
            (prefix,),
        ).fetchall()
    }
    days = []
    for log in logs:
        d = log["date"]
        m = meal_sums.get(d, {"calories": 0, "protein_g": 0.0})
        days.append(
            {
                "date": d,
                "steps": log["steps"],
                "water_ml": log["water_ml"],
                "is_rest_day": bool(log["is_rest_day"]),
                "workout_completed": bool(log["workout_completed"]),
                "streak_qualified": bool(log["streak_qualified"]),
                "calories": m["calories"],
                "protein_g": m["protein_g"],
            }
        )
    weights = [
        dict(r)
        for r in conn.execute(
            "SELECT id, date, weight_kg, note FROM weight_logs ORDER BY date ASC, id ASC LIMIT 60"
        ).fetchall()
    ]
    muscles = [
        dict(r)
        for r in conn.execute(
            "SELECT muscle, xp, level, last_worked_date FROM muscle_xp ORDER BY xp DESC"
        ).fetchall()
    ]
    return {
        "month": year_month,
        "days": days,
        "weights": weights,
        "muscles": muscles,
    }


def get_history_day(conn: sqlite3.Connection, target_date: str) -> dict[str, Any]:
    day = _validate_date(target_date)
    log_row = conn.execute(
        "SELECT * FROM daily_logs WHERE date = ?", (day,)
    ).fetchone()
    daily_log = dict(log_row) if log_row else None
    if daily_log:
        daily_log["is_rest_day"] = bool(daily_log["is_rest_day"])
        daily_log["workout_completed"] = bool(daily_log["workout_completed"])
        daily_log["streak_qualified"] = bool(daily_log["streak_qualified"])
    meals = _get_meals(conn, day)
    exercises = _get_session_exercises(conn, day)
    return {
        "date": day,
        "daily_log": daily_log,
        "meals": meals,
        "exercises": exercises,
        "nutrition_totals": {
            "calories": sum(int(m["calories"]) for m in meals),
            "protein_g": round(sum(float(m["protein_g"]) for m in meals), 1),
            "carbs_g": round(sum(float(m["carbs_g"]) for m in meals), 1),
            "fat_g": round(sum(float(m["fat_g"]) for m in meals), 1),
        },
    }
