"""Flask application factory and REST routes for Muscle Memory."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from flask import Flask, jsonify, request, send_from_directory

from app import service, startup_win
from app.db import get_connection, init_db
from app.ollama_client import OllamaClient, OllamaError

DEFAULT_PROJECT_ROOT = Path(__file__).resolve().parent.parent


def create_app(
    db_path: str | Path | None = None,
    ollama_client: OllamaClient | None = None,
    frontend_dir: Path | None = None,
    project_root: Path | None = None,
) -> Flask:
    """Create and configure the Muscle Memory Flask app."""
    root = Path(project_root) if project_root else DEFAULT_PROJECT_ROOT
    resolved_db = Path(db_path) if db_path else (root / "data" / "muscle_memory.db")
    resolved_frontend = Path(frontend_dir) if frontend_dir else (root / "frontend")
    ollama = ollama_client or OllamaClient()

    init_db(resolved_db)

    app = Flask(__name__, static_folder=None)
    app.config["JSON_SORT_KEYS"] = False

    def _json_body() -> dict[str, Any]:
        return request.get_json(silent=True) or {}

    @app.errorhandler(service.ValidationError)
    def _handle_validation(exc: service.ValidationError):
        return jsonify({"error": str(exc)}), 400

    @app.errorhandler(service.NotFoundError)
    def _handle_not_found(exc: service.NotFoundError):
        return jsonify({"error": str(exc)}), 404

    @app.errorhandler(OllamaError)
    def _handle_ollama(exc: OllamaError):
        return jsonify({"error": str(exc)}), 503

    @app.get("/api/health")
    def api_health():
        return jsonify({"status": "ok", "app": "Muscle Memory"})

    @app.get("/api/state")
    def api_state():
        target_date = request.args.get("date")
        check_ollama = request.args.get("check_ollama", "1") != "0"
        with get_connection(resolved_db) as conn:
            return jsonify(
                service.get_state(conn, target_date, ollama, check_ollama=check_ollama)
            )

    @app.post("/api/onboarding")
    def api_onboarding():
        target_date = request.args.get("date")
        with get_connection(resolved_db) as conn:
            return jsonify(
                service.complete_onboarding(conn, _json_body(), ollama, target_date)
            )

    @app.put("/api/profile")
    def api_profile():
        with get_connection(resolved_db) as conn:
            return jsonify(service.update_profile(conn, _json_body(), ollama))

    @app.post("/api/daily/steps")
    def api_steps():
        target_date = request.args.get("date")
        with get_connection(resolved_db) as conn:
            return jsonify(
                service.update_steps(conn, target_date, _json_body(), ollama)
            )

    @app.post("/api/daily/water")
    def api_water():
        target_date = request.args.get("date")
        with get_connection(resolved_db) as conn:
            return jsonify(
                service.update_water(conn, target_date, _json_body(), ollama)
            )

    @app.post("/api/daily/weight")
    def api_weight():
        target_date = request.args.get("date")
        with get_connection(resolved_db) as conn:
            return jsonify(
                service.log_weight(conn, target_date, _json_body(), ollama)
            )

    @app.post("/api/daily/rest")
    def api_rest():
        target_date = request.args.get("date")
        body = _json_body()
        with get_connection(resolved_db) as conn:
            return jsonify(
                service.toggle_rest_day(
                    conn, target_date, bool(body.get("is_rest_day", True)), ollama
                )
            )

    @app.post("/api/daily/advance-split")
    def api_advance_split():
        target_date = request.args.get("date")
        with get_connection(resolved_db) as conn:
            return jsonify(service.advance_split(conn, target_date, ollama))

    @app.post("/api/workout/exercise")
    def api_add_exercise():
        target_date = request.args.get("date")
        with get_connection(resolved_db) as conn:
            return jsonify(
                service.add_exercise_to_day(conn, target_date, _json_body(), ollama)
            )

    @app.patch("/api/workout/exercise/<int:exercise_id>")
    def api_patch_exercise(exercise_id: int):
        with get_connection(resolved_db) as conn:
            return jsonify(
                service.patch_exercise(conn, exercise_id, _json_body(), ollama)
            )

    @app.delete("/api/workout/exercise/<int:exercise_id>")
    def api_delete_exercise(exercise_id: int):
        with get_connection(resolved_db) as conn:
            return jsonify(service.delete_exercise(conn, exercise_id, ollama))

    @app.put("/api/splits")
    def api_put_splits():
        target_date = request.args.get("date")
        body = _json_body()
        with get_connection(resolved_db) as conn:
            return jsonify(
                service.update_splits(
                    conn, body.get("days", []), ollama, target_date
                )
            )

    @app.post("/api/splits/generate")
    def api_generate_splits():
        target_date = request.args.get("date")
        with get_connection(resolved_db) as conn:
            profile = service.get_split_generation_profile(conn)
        if profile["ollama_model"]:
            split_days = ollama.generate_split(
                profile["ollama_url"], profile["ollama_model"], profile
            )
        else:
            from app.fitness import build_fallback_split

            split_days = build_fallback_split(
                profile["equipment"], int(profile["workouts_per_week"])
            )
        with get_connection(resolved_db) as conn:
            return jsonify(
                service.update_splits(conn, split_days, ollama, target_date)
            )

    @app.post("/api/meals/estimate")
    def api_estimate_meal():
        body = _json_body()
        text = str(body.get("text", "")).strip()
        if not text:
            raise service.ValidationError("Meal description text is required.")
        with get_connection(resolved_db) as conn:
            prof = conn.execute(
                "SELECT ollama_url, ollama_model FROM profile WHERE id = 1"
            ).fetchone()
            base_url = prof["ollama_url"] if prof else "http://127.0.0.1:11434"
            model = prof["ollama_model"] if prof else ""
        return jsonify(ollama.estimate_meal(base_url, model, text))

    @app.post("/api/meals")
    def api_add_meal():
        target_date = request.args.get("date")
        with get_connection(resolved_db) as conn:
            return jsonify(
                service.add_meal(conn, target_date, _json_body(), ollama)
            )

    @app.delete("/api/meals/<int:meal_id>")
    def api_delete_meal(meal_id: int):
        with get_connection(resolved_db) as conn:
            return jsonify(service.delete_meal(conn, meal_id, ollama))

    @app.post("/api/ai/reco")
    def api_reco():
        target_date = request.args.get("date")
        with get_connection(resolved_db) as conn:
            prep = service.prepare_reco_context(conn, target_date, ollama)
        profile = prep["profile"]
        if profile["ollama_model"]:
            reco = ollama.generate_reco(
                profile["ollama_url"],
                profile["ollama_model"],
                prep["context"],
                prep["persona"],
            )
        else:
            reco = service._deterministic_fallback_reco(
                prep["state"], prep["remaining_cal"], prep["remaining_protein"]
            )
        with get_connection(resolved_db) as conn:
            return jsonify(
                service.save_reco_result(
                    conn, prep["day"], prep["persona"], reco, ollama
                )
            )

    @app.post("/api/ai/muscle-exercise")
    def api_muscle_exercise():
        target_date = request.args.get("date")
        body = _json_body()
        muscle = str(body.get("muscle", "")).strip()
        if not muscle:
            raise service.ValidationError("Muscle name is required.")
        with get_connection(resolved_db) as conn:
            state = service.get_state(conn, target_date, ollama, check_ollama=False)
            if not state["onboarded"]:
                raise service.ValidationError("Complete onboarding first.")
            prof = state["profile"]
            existing_names = [e["name"] for e in state["exercises"]]
        suggestion = ollama.suggest_muscle_exercise(
            prof["ollama_url"],
            prof["ollama_model"],
            muscle=muscle,
            equipment=prof["equipment"],
            persona=prof["coach_persona"],
            existing_names=existing_names,
        )
        if body.get("add_to_today"):
            with get_connection(resolved_db) as conn:
                new_state = service.add_exercise_to_day(
                    conn, target_date, {**suggestion, "is_bonus": True}, ollama
                )
            return jsonify({"suggestion": suggestion, "state": new_state})
        return jsonify({"suggestion": suggestion})

    @app.get("/api/history")
    def api_history():
        month = request.args.get("month")
        with get_connection(resolved_db) as conn:
            return jsonify(service.get_history_month(conn, month))

    @app.get("/api/history/day/<target_date>")
    def api_history_day(target_date: str):
        with get_connection(resolved_db) as conn:
            return jsonify(service.get_history_day(conn, target_date))

    @app.get("/api/ollama/status")
    def api_ollama_status():
        with get_connection(resolved_db) as conn:
            prof = conn.execute(
                "SELECT ollama_url FROM profile WHERE id = 1"
            ).fetchone()
            base_url = prof["ollama_url"] if prof else "http://127.0.0.1:11434"
        return jsonify(ollama.health_and_models(base_url))

    @app.post("/api/ollama/pull")
    def api_ollama_pull():
        body = _json_body()
        model = str(body.get("model", "")).strip() or "llama3.2:3b"
        with get_connection(resolved_db) as conn:
            prof = conn.execute(
                "SELECT ollama_url FROM profile WHERE id = 1"
            ).fetchone()
            base_url = prof["ollama_url"] if prof else "http://127.0.0.1:11434"
        res = ollama.pull_model(base_url, model)
        with get_connection(resolved_db) as conn:
            conn.execute(
                "UPDATE profile SET ollama_model = ? WHERE id = 1", (model,)
            )
        return jsonify(res)

    @app.get("/api/startup")
    def api_get_startup():
        return jsonify(startup_win.get_startup_status(root))

    @app.post("/api/startup")
    def api_post_startup():
        body = _json_body()
        enabled = bool(body.get("enabled", True))
        return jsonify(startup_win.set_startup_enabled(enabled, root))

    @app.get("/")
    def serve_index():
        return send_from_directory(resolved_frontend, "index.html")

    @app.get("/<path:asset_path>")
    def serve_asset(asset_path: str):
        target = (resolved_frontend / asset_path).resolve()
        if not target.is_relative_to(resolved_frontend.resolve()) or not target.is_file():
            return send_from_directory(resolved_frontend, "index.html")
        return send_from_directory(resolved_frontend, asset_path)

    return app
