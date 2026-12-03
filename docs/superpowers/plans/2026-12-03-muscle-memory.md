# Muscle Memory Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the complete **Muscle Memory** local-first Smart Gym application (Flask + SQLite + Ollama HTTP + modular ES/SVG Gym-HUD + Windows silent auto-launcher) in `C:\projects\Muscle-Memory`.

**Architecture:** A single-process Flask backend (`127.0.0.1:8765`) manages local SQLite persistence (`data/muscle_memory.db`), fitness domain logic (TDEE, rolling split rotation, 48h muscle recovery, dual XP/streaks/quests), on-demand Ollama integration via `httpx`, and Windows startup shortcut management, while serving a zero-build modular ES-module + interactive front/back SVG frontend.

**Tech Stack:** Python 3.13.5, Flask 2.3.3, Werkzeug 3.1.3, httpx 0.28.1, SQLite (`sqlite3`), unittest, Node v22.14.0 (`node --test`), HTML5/CSS3/ES Modules + inline SVG, Windows VBScript/PowerShell Startup helper + Edge `--app`.

**Spec:** `docs/superpowers/specs/2026-12-03-muscle-memory-design.md`

## Global Constraints

- Zero external `pip install` or `npm install` steps: use only Python 3.13 stdlib + installed `Flask`, `Werkzeug`, `httpx`, `pywin32`, and browser-native ES modules + CSS + SVG.
- Local-only storage in `data/muscle_memory.db` (gitignored); no cloud APIs or external accounts.
- Ollama (`http://127.0.0.1:11434`) is strictly on-demand—never called at startup or blocking initial dashboard render; full tracker functionality works when Ollama is offline or has 0 models pulled.
- Windows startup integration must work at user level (`%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\MuscleMemory.lnk`) without admin privileges.
- All user-entered text and AI responses rendered safely in DOM (never unescaped `innerHTML` injection).

## Review Focus

- **Ollama returns malformed JSON, markdown-wrapped JSON, empty response, or connection refused:** `ollama_client` safely extracts/validates JSON and raises a typed `OllamaError` so API routes return a helpful 502/503 JSON message without crashing or corrupting DB state.
- **Zero models pulled or Ollama stopped at first-run onboarding:** Onboarding completes immediately using built-in starter splits for the user's chosen equipment (`bodyweight`/`dumbbells`/`full_gym`) and `workouts_per_week` (`3`–`6`).
- **Rest Day vs. Active Workout on Rolling Rotation:** Toggling Rest Day hides/replaces active workout targets with recovery view on anatomy without advancing `rotation_index`, and streak stays alive if >= 2 daily habits (water/steps/meal) are met.
- **Duplicate/rapid taps and negative/invalid numbers on steps, water, weight, sets:** Negative deltas/weights or out-of-range set indices return clean `400` validation errors; toggling a set on twice does not double-award XP.
- **Single-instance launch on Windows:** Starting launcher when `127.0.0.1:8765/api/health` already responds opens the window cleanly without starting a duplicate crashing server.

---

### Task 1: SQLite Database Layer (`app/db.py`) & Fitness Domain Logic (`app/fitness.py`)
**Files:**
- Create: `app/__init__.py`, `app/db.py`, `app/fitness.py`
- Test: `tests/test_fitness.py`

**Interfaces:**
- `app.db.init_db(db_path: str | Path) -> None`
- `app.db.get_connection(db_path: str | Path) -> sqlite3.Connection`
- `app.fitness`: `CANONICAL_MUSCLES`, `calculate_targets(...)`, `build_fallback_split(equipment, days)`, `xp_to_level(xp)`, `evaluate_quests(...)`, `evaluate_streak(...)`, `compute_anatomy_states(...)`

- [ ] Write failing unit tests in `tests/test_fitness.py` covering TDEE/macro calculation, fallback splits for all equipment × 3–6 days, XP-to-level progression, 48h recovery + today's targeted/completed anatomy states, quest completion, and rest-day streak preservation.
- [ ] Run `python -m unittest tests.test_fitness -v` and verify it fails before implementation.
- [ ] Implement `app/__init__.py`, `app/db.py`, and `app/fitness.py`.
- [ ] Run `python -m unittest tests.test_fitness -v` and verify PASS.
- [ ] Commit Task 1.

### Task 2: Ollama Client (`app/ollama_client.py`) & Windows Startup Helper (`app/startup_win.py`)
**Files:**
- Create: `app/ollama_client.py`, `app/startup_win.py`
- Test: `tests/test_ollama_client.py`

**Interfaces:**
- `app.ollama_client.OllamaClient(timeout: float = 45.0, transport: httpx.BaseTransport | None = None)` with `health_and_models(base_url)`, `estimate_meal(base_url, model, text)`, `generate_split(base_url, model, profile_dict)`, `suggest_muscle_exercise(base_url, model, muscle, equipment, persona, existing_names)`, `generate_reco(base_url, model, context, persona)`, `pull_model(base_url, model)`
- `app.startup_win`: `get_startup_status()`, `set_startup_enabled(enabled: bool, target_path: Path)`, `find_app_browser()`

- [ ] Write failing tests in `tests/test_ollama_client.py` using `httpx.MockTransport` covering unreachable Ollama, empty model list, fenced JSON extraction, invalid JSON / missing fields raising `OllamaError`, meal estimation validation, split canonical muscle validation, and coach personality prompt handling.
- [ ] Run `python -m unittest tests.test_ollama_client -v` and verify it fails.
- [ ] Implement `app/ollama_client.py` and `app/startup_win.py`.
- [ ] Run `python -m unittest tests.test_ollama_client -v` and verify PASS.
- [ ] Commit Task 2.

### Task 3: Flask Backend Service & REST API (`app/server.py`, `app/service.py`)
**Files:**
- Create: `app/service.py`, `app/server.py`
- Test: `tests/test_api.py`

**Interfaces:**
- `app.server.create_app(db_path: str | Path, ollama_client: OllamaClient | None = None, frontend_dir: Path | None = None) -> Flask`
- Full API endpoints: `/api/health`, `/api/state`, `/api/onboarding`, `/api/profile`, `/api/daily/steps`, `/api/daily/water`, `/api/daily/weight`, `/api/daily/rest`, `/api/daily/advance-split`, `/api/workout/exercise`, `/api/workout/exercise/<id>`, `/api/splits`, `/api/splits/generate`, `/api/meals/estimate`, `/api/meals`, `/api/meals/<id>`, `/api/ai/reco`, `/api/ai/muscle-exercise`, `/api/history`, `/api/history/day/<date>`, `/api/ollama/status`, `/api/ollama/pull`, `/api/startup`

- [ ] Write failing integration tests in `tests/test_api.py` using Flask's `test_client()` covering onboarding, daily state, instant water/steps/weight updates, workout set toggling + idempotent XP + weight/reps persistence, rest-day toggle + rolling split advance, hybrid AI + manual meal logging, history calendar + trends, startup endpoint, and error codes (`400`/`404`/`503`).
- [ ] Run `python -m unittest tests.test_api -v` and verify it fails.
- [ ] Implement `app/service.py` and `app/server.py`.
- [ ] Run `python -m unittest tests.test_api -v` and verify PASS.
- [ ] Commit Task 3.

### Task 4: Frontend Pure Modules (`frontend/js/anatomy.js`, `frontend/js/state.js`) & Unit Tests
**Files:**
- Create: `frontend/js/anatomy.js`, `frontend/js/state.js`
- Test: `tests/frontend.test.mjs`

**Interfaces:**
- `anatomy.js`: `MUSCLE_LABELS`, `MUSCLE_EXERCISES_HINT`, `getMuscleVisualClass(info)`, `renderAnatomySvg(anatomyMap, selectedMuscle)`
- `state.js`: `formatWeight(kg, unit)`, `computeCalorieProgress(consumed, target)`, `computeCalendarDays(yearMonth, daySummaries)`, `buildLinePath(points, width, height)`

- [ ] Write failing Node tests in `tests/frontend.test.mjs` testing anatomy visual state classes, SVG generation containing all 11 canonical muscle groups (front + back), calorie progress math (including over-target cap/flag), calendar grid generation, and SVG trend line coordinates.
- [ ] Run `node --test tests/frontend.test.mjs` and verify it fails.
- [ ] Implement `frontend/js/anatomy.js` and `frontend/js/state.js`.
- [ ] Run `node --test tests/frontend.test.mjs` and verify PASS.
- [ ] Commit Task 4.

### Task 5: Gym-HUD Frontend UI (`frontend/index.html`, `frontend/css/styles.css`, `frontend/js/components.js`, `frontend/js/app.js`)
**Files:**
- Create: `frontend/index.html`, `frontend/css/styles.css`, `frontend/js/components.js`, `frontend/js/app.js`

- [ ] Build `frontend/index.html` and `frontend/css/styles.css` with sleek dark gym-HUD palette, split-screen layout (left anatomy + right metrics/workouts/food/smart reco), glowing muscle states, responsive layout, and safe DOM rendering.
- [ ] Build `frontend/js/components.js` and `frontend/js/app.js` implementing Onboarding, `Today` HUD (including muscle click popover + AI swap, set checkboxes + optional weight/reps, hybrid AI meal parser + manual entry, instant water/steps, weight check-in, mini-quests + Smart Reco), `Weekly Split` editor, `History` calendar + SVG trend charts, and `Settings` (targets, Ollama model picker/pull, coach personality, Windows startup toggle).
- [ ] Verify end-to-end serving via Flask test client (`GET /` returns HTML, JS assets return 200).
- [ ] Commit Task 5.

### Task 6: Windows Silent Launchers (`run_server.py`, `launch.vbs`, `Launch MuscleMemory.bat`, `README.md`) & Full Verification
**Files:**
- Create: `run_server.py`, `launch.vbs`, `Launch MuscleMemory.bat`, `README.md`

- [ ] Implement `run_server.py` (single-instance check, `Werkzeug` threaded server on `127.0.0.1:8765`, `--open` browser launch option), `launch.vbs` (hidden background launch + health wait + Edge/Chrome `--app` launch), `Launch MuscleMemory.bat`, and concise `README.md`.
- [ ] Run full Python test suite (`python -m unittest discover -s tests -v`), Node test suite (`node --test tests/frontend.test.mjs`), and live HTTP smoke test against `run_server.py`.
- [ ] Dispatch final whole-branch code review subagent (`research`) and resolve any findings.
- [ ] Commit final verified state.
