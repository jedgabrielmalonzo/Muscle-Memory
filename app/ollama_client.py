"""Local Ollama HTTP client with strict JSON extraction and muscle normalization."""

from __future__ import annotations

import json
import re
from typing import Any

import httpx

from app.fitness import CANONICAL_MUSCLES, COACH_PERSONAS

MUSCLE_ALIASES: dict[str, str] = {
    "pecs": "chest",
    "pectorals": "chest",
    "upper chest": "chest",
    "delts": "shoulders",
    "deltoids": "shoulders",
    "shoulder": "shoulders",
    "lats": "back",
    "latissimus": "back",
    "upper back": "back",
    "lower back": "back",
    "traps": "back",
    "bicep": "biceps",
    "arms": "biceps",
    "tricep": "triceps",
    "forearm": "forearms",
    "abs": "core",
    "abdominals": "core",
    "obliques": "core",
    "glute": "glutes",
    "quad": "quads",
    "quadriceps": "quads",
    "legs": "quads",
    "hamstring": "hamstrings",
    "calf": "calves",
}


class OllamaError(RuntimeError):
    """Raised when Ollama is unreachable, unconfigured, or returns unusable JSON."""


def normalize_muscle(name: str) -> str:
    """Normalize a muscle string to one of CANONICAL_MUSCLES."""
    key = (name or "").strip().lower()
    if key in CANONICAL_MUSCLES:
        return key
    if key in MUSCLE_ALIASES:
        return MUSCLE_ALIASES[key]
    for canonical in CANONICAL_MUSCLES:
        if canonical in key:
            return canonical
    return "core"


def _parse_sets_value(raw: Any) -> int:
    """Parse an integer set count from Ollama output, raising OllamaError if unusable."""
    if raw is None or isinstance(raw, bool):
        raise OllamaError("Ollama exercise entry had invalid 'sets' value.")
    try:
        val = int(round(float(raw)))
    except (TypeError, ValueError) as exc:
        raise OllamaError(f"Ollama exercise entry had non-numeric 'sets': {raw!r}") from exc
    return max(1, min(6, val))


def extract_json_object(raw_text: str) -> dict[str, Any]:
    """Parse JSON from raw LLM text, stripping markdown code fences if present."""
    cleaned = (raw_text or "").strip()
    if not cleaned:
        raise OllamaError("Ollama returned an empty response.")
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
        if not match:
            raise OllamaError("Ollama response did not contain valid JSON.")
        try:
            parsed = json.loads(match.group(0))
        except json.JSONDecodeError as exc:
            raise OllamaError(f"Invalid JSON from Ollama: {exc}") from exc
    if not isinstance(parsed, dict):
        raise OllamaError("Ollama JSON response must be an object.")
    return parsed


class OllamaClient:
    """Thin synchronous client around Ollama's local HTTP API."""

    def __init__(
        self,
        timeout: float = 45.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.timeout = timeout
        self.transport = transport

    def _client(self, timeout: float | None = None) -> httpx.Client:
        kwargs: dict[str, Any] = {"timeout": timeout or self.timeout}
        if self.transport is not None:
            kwargs["transport"] = self.transport
        return httpx.Client(**kwargs)

    def health_and_models(self, base_url: str) -> dict[str, Any]:
        """Check whether Ollama is reachable and return installed model names."""
        url = base_url.rstrip("/") + "/api/tags"
        try:
            with self._client(timeout=2.5) as client:
                resp = client.get(url)
                resp.raise_for_status()
                data = resp.json()
            models = [m["name"] for m in data.get("models", []) if m.get("name")]
            return {"reachable": True, "models": models}
        except Exception as exc:
            return {"reachable": False, "models": [], "error": str(exc)}

    def _generate_json(self, base_url: str, model: str, prompt: str) -> dict[str, Any]:
        if not model:
            raise OllamaError("No Ollama model selected. Choose or pull a model in Settings.")
        url = base_url.rstrip("/") + "/api/generate"
        payload = {
            "model": model,
            "prompt": prompt,
            "stream": False,
            "format": "json",
            "options": {"temperature": 0.3},
        }
        try:
            with self._client() as client:
                resp = client.post(url, json=payload)
                resp.raise_for_status()
                body = resp.json()
        except httpx.HTTPError as exc:
            raise OllamaError(f"Could not reach Ollama at {base_url}: {exc}") from exc
        return extract_json_object(body.get("response", ""))

    def estimate_meal(self, base_url: str, model: str, text: str) -> dict[str, Any]:
        """Estimate meal name, calories, and macros from a natural-language food entry."""
        prompt = (
            "You are a nutrition estimator. Estimate realistic nutrition for this meal description:\n"
            f'"{text}"\n\n'
            "Return ONLY a JSON object with exact keys:\n"
            '{"meal_name": string, "calories": integer, "protein_g": number, '
            '"carbs_g": number, "fat_g": number, "notes": string}'
        )
        data = self._generate_json(base_url, model, prompt)
        try:
            calories = max(0, int(round(float(data["calories"]))))
            protein = max(0.0, round(float(data.get("protein_g", 0)), 1))
            carbs = max(0.0, round(float(data.get("carbs_g", 0)), 1))
            fat = max(0.0, round(float(data.get("fat_g", 0)), 1))
        except (KeyError, TypeError, ValueError) as exc:
            raise OllamaError("Ollama meal estimate missed numeric calorie fields.") from exc
        name = str(data.get("meal_name") or text).strip()[:120]
        return {
            "name": name,
            "calories": calories,
            "protein_g": protein,
            "carbs_g": carbs,
            "fat_g": fat,
            "notes": str(data.get("notes") or "").strip(),
        }

    def generate_split(
        self, base_url: str, model: str, profile: dict[str, Any]
    ) -> list[dict[str, Any]]:
        """Generate a N-day workout split tailored to profile goal & equipment."""
        days_count = int(profile.get("workouts_per_week", 4))
        days_count = max(3, min(6, days_count))
        equipment = profile.get("equipment", "dumbbells")
        goal = profile.get("goal", "maintain")
        muscles_list = ", ".join(CANONICAL_MUSCLES)
        prompt = (
            f"Build a {days_count}-day workout split for goal='{goal}' using equipment='{equipment}'.\n"
            f"Allowed muscle values ONLY: [{muscles_list}].\n"
            "Return ONLY a JSON object with key 'days' as an array of length "
            f"{days_count}. Each day has 'name' (e.g. 'Day 1 · Push') and 'exercises' "
            "(array of 4-5 items with keys 'name', 'muscle', 'sets' integer 2-5, 'reps' string)."
        )
        data = self._generate_json(base_url, model, prompt)
        raw_days = data.get("days")
        if not isinstance(raw_days, list) or len(raw_days) == 0:
            raise OllamaError("Ollama workout split did not include a valid 'days' array.")

        normalized_days: list[dict[str, Any]] = []
        for idx, day in enumerate(raw_days[:days_count]):
            raw_exercises = day.get("exercises") if isinstance(day, dict) else None
            if not isinstance(raw_exercises, list) or not raw_exercises:
                raise OllamaError(f"Split day {idx + 1} had no exercises.")
            exercises = []
            for ex in raw_exercises[:8]:
                if not isinstance(ex, dict) or not ex.get("name"):
                    continue
                muscle = normalize_muscle(str(ex.get("muscle", "core")))
                sets = _parse_sets_value(ex.get("sets", 3) if "sets" in ex else 3)
                reps = str(ex.get("reps", "10"))[:24]
                exercises.append(
                    {
                        "name": str(ex["name"]).strip()[:80],
                        "muscle": muscle,
                        "sets": sets,
                        "reps": reps,
                        "notes": str(ex.get("notes", "")).strip()[:120],
                    }
                )
            if not exercises:
                raise OllamaError(f"Split day {idx + 1} produced zero valid exercises.")
            day_name = str(day.get("name") or f"Day {idx + 1}").strip()[:60]
            if not day_name.lower().startswith("day"):
                day_name = f"Day {idx + 1} · {day_name}"
            normalized_days.append(
                {
                    "day_index": idx,
                    "name": day_name,
                    "target_muscles": sorted({ex["muscle"] for ex in exercises}),
                    "exercises": exercises,
                }
            )
        return normalized_days

    def suggest_muscle_exercise(
        self,
        base_url: str,
        model: str,
        *,
        muscle: str,
        equipment: str,
        persona: str,
        existing_names: list[str],
    ) -> dict[str, Any]:
        """Suggest one fresh exercise targeting the clicked muscle."""
        persona_desc = COACH_PERSONAS.get(persona, COACH_PERSONAS["supportive"])
        avoid = ", ".join(existing_names[:10]) or "none"
        prompt = (
            f"Coach voice: {persona_desc}\n"
            f"Suggest 1 effective exercise for muscle='{muscle}' using equipment='{equipment}'. "
            f"Avoid repeating: [{avoid}].\n"
            "Return ONLY JSON: "
            '{"name": string, "muscle": string, "sets": integer, "reps": string, "coach_note": string}'
        )
        data = self._generate_json(base_url, model, prompt)
        if not data.get("name"):
            raise OllamaError("Ollama did not return an exercise name.")
        return {
            "name": str(data["name"]).strip()[:80],
            "muscle": normalize_muscle(str(data.get("muscle") or muscle)),
            "sets": _parse_sets_value(data.get("sets", 3) if "sets" in data else 3),
            "reps": str(data.get("reps", "10-12"))[:24],
            "coach_note": str(data.get("coach_note", "")).strip()[:200],
        }

    def generate_reco(
        self,
        base_url: str,
        model: str,
        context: dict[str, Any],
        persona: str,
    ) -> dict[str, str]:
        """Generate a concise contextual Smart Reco card in the selected coach persona."""
        persona_desc = COACH_PERSONAS.get(persona, COACH_PERSONAS["supportive"])
        prompt = (
            f"Coach persona: {persona_desc}\n"
            f"User today metrics JSON: {json.dumps(context)}\n"
            "Give 1 short, specific, actionable recommendation (2 sentences max) reacting to "
            "remaining calories/protein, water, steps, or workout status.\n"
            'Return ONLY JSON: {"summary": string, "tip_type": "nutrition"|"workout"|"hydration"|"steps"|"general"}'
        )
        data = self._generate_json(base_url, model, prompt)
        summary = str(data.get("summary") or "").strip()
        if not summary:
            raise OllamaError("Ollama returned an empty Smart Reco.")
        tip_type = str(data.get("tip_type") or "general").lower()
        if tip_type not in {"nutrition", "workout", "hydration", "steps", "general"}:
            tip_type = "general"
        return {"summary": summary[:400], "tip_type": tip_type}

    def pull_model(self, base_url: str, model: str) -> dict[str, Any]:
        """Trigger a synchronous model pull via Ollama's /api/pull endpoint."""
        model = model.strip()
        if not model:
            raise OllamaError("Model name is required.")
        url = base_url.rstrip("/") + "/api/pull"
        try:
            with self._client(timeout=600.0) as client:
                resp = client.post(url, json={"name": model, "stream": False})
                resp.raise_for_status()
                body = resp.json()
            return {"status": body.get("status", "success"), "model": model}
        except httpx.HTTPError as exc:
            raise OllamaError(f"Failed to pull '{model}': {exc}") from exc
