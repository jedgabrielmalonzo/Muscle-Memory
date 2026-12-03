# Muscle Memory — Local AI Fitness & Workout HUD Design

**Date:** 2026-12-03
**Location:** `C:\projects\Muscle-Memory`
**Repository:** `https://github.com/jedgabrielmalonzo/Muscle-Memory`
**Status:** Ready for user approval

---

## 1. Intent & Why

Build a private, local-only **Muscle Memory** application that lives on the user's Windows PC, launches automatically when the user starts their computer, and turns daily calorie, habit, and workout tracking into a **fun, motivating daily experience** powered by local AI (Ollama).

Instead of feeling like a tedious spreadsheet or paying for cloud fitness apps, the user gets an instant-loading personal gym command center where all meals, workouts, streaks, and AI coaching stay 100% private on their own drive.

---

## 2. Goals, Non-Goals, and Anti-Goals

### Goals
- **Split-screen daily command center:**
  - **Left side:** Interactive front-and-back human **muscle anatomy** showing which muscle groups are targeted in today's workout split, lighting up as exercises/sets are completed, showing recent muscle recovery/fatigue, and allowing clicks on any muscle to inspect or ask Ollama for exercises/swaps.
  - **Right side:** Daily **calorie budget** (consumed / target / remaining + macro summary), **steps** tracker, **water intake** tracker, **today's workout split** with interactive exercise/set check-offs, **food intake log**, and an AI **Smart Reco** card.
- **Hybrid interaction model:** Instant one-click/form controls for high-frequency actions (water `+`, steps `+`, workout set checkboxes, manual meal edits), paired with on-demand Ollama AI for natural-language meal calorie/macro estimation, personalized workout split generation, exercise swaps, and contextual recommendations.
- **Both sleek and gamified:** A clean dark gym-HUD visual aesthetic on the surface (fast to scan, uncluttered) combined with motivating gamification underneath: per-muscle XP & levels, overall Athlete XP & Level, daily streaks, 3 daily mini-quests, and a selectable AI coach personality (`Supportive`, `Hypeman`, `Drill Sergeant`).
- **Auto-launch on Windows startup:** Opens automatically when the user logs into Windows via a silent background server + standalone app-mode window (`msedge --app`), toggleable from inside Settings without administrator privileges.
- **Graceful fallback when Ollama has no model or is offline:** Core tracking, built-in starter splits, and manual logging work immediately; the UI shows Ollama status and guides pulling/selecting a local model.

### Non-Goals
- Cloud sync, multi-user accounts, authentication, or mobile companion apps.
- Smartwatch/health-app Bluetooth or external API syncing (steps are logged via quick increments or manual entry).
- Barcode scanning, photo food recognition, or medical/clinical dietary prescriptions.

### Anti-Goals
- Slow PC startup caused by loading an LLM during Windows login.
- Making simple taps (`+250ml water`, `+1,000 steps`, checking off a set) wait on LLM inference.
- Heavy desktop runtimes (e.g., Electron) or native Windows C++ build dependencies (e.g., `better-sqlite3`).

---

## 3. Environment & Constraints

- **Operating System:** Windows (user-level setup; no admin rights assumed).
- **Verified Installed Runtimes:**
  - `Python 3.13.5` (includes standard-library `sqlite3`, plus installed `Flask 2.3.3`, `Werkzeug 3.1.3`, `httpx 0.28.1`, `pywin32 311`)
  - `Node v22.14.0` (used for frontend unit tests via `node --test`)
  - `Ollama 0.40.19` (installed and reachable locally; `ollama list` currently shows **0 models pulled**).
- **Zero-Install Local Execution:** Uses already-installed Python (`Flask` + `httpx` + `sqlite3`) and a zero-build modular ES-module + SVG frontend so the project runs immediately offline with zero `pip install` or `npm install` step required.
- **Storage:** All app data persists locally in a single SQLite database inside the project folder (`data/muscle_memory.db`, gitignored) so the entire project and history live self-contained on the user's computer.
- **Model Availability:** Because no Ollama model is pulled yet, the app must detect installed models via Ollama's local HTTP API (`http://127.0.0.1:11434/api/tags`), let the user choose any installed model, and support triggering/guiding a default pull (e.g., `llama3.2:3b`) without blocking basic tracker functionality.

---

## 4. Approaches Considered

1. **Local Web App + App-Mode Window (Flask + SQLite + Modular ES/SVG Frontend + Edge `--app`) — *Selected***
   - Python Flask serves both the REST/Ollama API and the modular ES-module + interactive SVG frontend on a single local port (`127.0.0.1:8765`).
   - Windows Startup runs a silent launcher that ensures the Flask server is running and opens Microsoft Edge in `--app=http://127.0.0.1:8765` mode (frameless app window, no tabs/URL bar; falls back to Chrome `--app` or default browser if Edge is absent).
   - **Why selected:** Sub-second load time, full SVG/CSS flexibility for interactive front+back muscle anatomy and animations, zero C++ build friction on Windows thanks to Python's built-in `sqlite3`, zero extra install steps on this machine, and a single lightweight background process.

2. **Full Electron Desktop App (Node + Chromium) — *Rejected***
   - Native system tray and self-contained Chromium, but adds ~150–250 MB runtime weight, slower startup, and frequent Windows native build-tool issues for SQLite bindings.

3. **Pure Python Desktop GUI (Tkinter / PySide) — *Rejected***
   - Zero browser dependency, but building a sleek, responsive, animated front/back muscle anatomy HUD is substantially more rigid and visually dated.

---

## 5. Product & Architecture Decisions

### 5.1 Screen Layout (Split-Screen Gym HUD)
- **Top Bar (compact):** App title (**Muscle Memory**), **Daily Streak** flame + overall **Athlete Level / XP** pill, current date, quick view switch (`Today`, `Weekly Split`, `History`, `Settings`), Ollama connection badge, and Coach Personality selector.
- **Left Column — Interactive Muscle Anatomy (~40–45% width on desktop, stacked on narrow viewports):**
  - Front & Back human silhouette SVG divided into canonical muscle groups (`chest`, `shoulders`, `biceps`, `triceps`, `forearms`, `core`, `back`, `glutes`, `quads`, `hamstrings`, `calves`).
  - **Visual States:**
    - *Targeted today (pending):* distinct accent highlight/pulse.
    - *Completed today:* bright "charged/lit" glow proportional to sets completed today.
    - *Recovering (worked in last 48h, not targeted today):* subtle amber/warm tint (and main view on Rest Days).
    - *Resting:* neutral dark slate.
  - **Interactions:** Hovering shows muscle name, today's sets remaining, recovery status, and Muscle Level/XP. Clicking a muscle opens a compact muscle detail popover showing exercises targeting it, XP bar, and an **"Ask AI for swap/bonus exercise"** button.
- **Right Column — Daily Metrics & AI Coach (~55–60% width):**
  - **Calories & Macros Card:** Consumed vs. Daily Target progress bar/ring, remaining kcal, plus quick Protein / Carbs / Fat totals (and a compact quick body-weight check-in button).
  - **Steps & Water Row (2 compact side-by-side cards):**
    - *Steps:* current / goal + instant `+500`, `+1,000`, `+2,500` buttons and custom input.
    - *Water:* current ml / goal ml + instant `+250ml`, `+500ml` buttons.
  - **Today's Workout Split Card:**
    - Displays today's active rotation day (e.g., `Day 1 · Push`) or **Rest Day** state (active recovery / mobility card).
    - Each exercise shows **one-tap set checkboxes** (plus a quick `"Complete All Sets"` toggle) and **optional inline weight (`kg`/`lbs`) & reps fields** pre-filled from target reps / last logged load so logging can be either 1-click fast or progressive-overload detailed.
    - Includes `"Mark Rest Day"`, `"+ Add Exercise"`, and `"Regenerate Split with AI"`.
    - *(Our call)* Edits and AI exercise swaps made on `Today` apply to **today's session instance only** by default (with an optional `"Save to Weekly Split"` action), keeping the reusable base split intact.
  - **Food Intake Card:**
    - Natural-language AI input bar (e.g., *"2 scrambled eggs, 1 cup rice, iced black coffee"*) -> calls Ollama to estimate food items, calories, and protein/carbs/fat, letting the user confirm or auto-add with one click (and edit if needed).
    - Also includes a quick manual `"Add Custom Meal"` form so logging never fails if Ollama is unavailable.
    - Scrollable list of today's logged meals with delete/edit.
  - **Smart Reco + Daily Mini-Quests Card:**
    - Displays 3 compact daily mini-quests (hit water goal, hit step goal, complete today's workout or rest-day habit) with XP rewards.
    - Displays Ollama's contextual **Smart Reco** (e.g., meal/protein suggestion for remaining calories, finisher exercise, or hydration nudge) written in the chosen coach personality, with a `"Refresh Reco"` button (never auto-blocking UI render; refreshes asynchronously on demand with caching).

### 5.2 Split Rotation, Gamification & History
- **Rolling Workout Rotation:**
  - The weekly split stores `N` training days (`3–6` days from onboarding, e.g. Push / Pull / Legs).
  - `Today` displays the current rotation day and advances to `Day (i+1) mod N` once today's workout is completed (or when the user clicks `"Skip / Advance"`). Missing a day keeps your next muscle day waiting instead of skipping it.
  - Clicking `"Mark Rest Day"` puts Today into a Rest Day view without advancing/skipping the rotation day.
  - The **`Weekly Split`** view displays all split days as an interactive editor where the user can reorder, add, remove, or regenerate exercises in the base template.
- **Dual XP & Streak Rules *(Our call)*:**
  - **Per-muscle XP (`muscle_xp`):** Awarded when sets/exercises targeting that muscle are checked off.
  - **Overall Athlete XP / Level:** Awarded for *both* completed workout sets and non-workout daily mini-quests (water, steps, calorie adherence).
  - **Daily Streak:** Kept alive on any calendar day where the user either completes at least 1 scheduled workout exercise **or** hits at least 2 daily habit checks (water goal, step goal, or logging meals)—so rest days keep streaks alive without forcing daily lifting.
- **`History` View:**
  - Interactive past-days **calendar** (read-only day detail drawer showing meals, calories, steps, water, and workout sets logged on any selected date—keeping streaks and 48h recovery honest).
  - Clean **trends dashboard** showing daily calorie adherence, workouts completed per week, muscle XP breakdown, and an optional **body-weight check-in** trend chart (`weight_logs`).

### 5.3 First-Run Onboarding & Profile
- When no user profile exists in SQLite, show a quick 1-screen onboarding setup inside the app:
  - Name/nickname (optional), age/height/weight/sex or direct daily targets, preferred weight unit (`kg` or `lbs`), primary goal (`Cut`, `Maintain`, `Lean Bulk`), equipment (`Bodyweight`, `Dumbbells`, `Full Gym`), workouts per week (`3–6`), and coach personality.
  - Calculates sensible default calorie, protein, step (`8,000`), and water (`2,500ml`) targets immediately.
  - Generates an initial weekly workout split via Ollama if a model is ready—or loads a clean built-in starter split for the selected equipment/days so the dashboard is usable right away.

### 5.4 Ollama Integration Design
- **Base URL:** Configurable in Settings (default `http://127.0.0.1:11434`).
- **On-Demand Only:** Never called during OS boot or initial dashboard page paint.
- **Structured JSON Outputs:** Meal estimation, workout split generation, and exercise swap prompts request strict JSON (via Ollama's `format: "json"` / JSON schema mode) with schema/type validation and graceful fallback error messages if a small local model returns malformed output.
- **Model Selection:** Settings lists available models from Ollama and remembers the selected model; includes a simple helper panel to pull a recommended lightweight model (`llama3.2:3b` or `qwen2.5:3b`) via Ollama's `/api/pull` stream if `ollama list` is empty.

### 5.5 Windows Auto-Launch & Single-Instance Behavior
- **Single-instance server:** Flask runs via `Werkzeug` threaded WSGI server on `127.0.0.1:8765` (configurable). The Windows launcher checks if `127.0.0.1:8765/api/health` is already responding; if not, it starts the backend detached with no visible terminal window (`pythonw.exe` or `VBScript`/`PowerShell` hidden process) and polls `/api/health` briefly before launching the app window.
- **App Window:** Launches `msedge.exe --app=http://127.0.0.1:8765` (falls back to `chrome.exe --app=...`, then default browser).
- **Startup Toggle:** In Settings, `"Open automatically when Windows starts"` creates or removes a shortcut (`MuscleMemory.lnk`) in `%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\` pointing to the silent launcher. Also provides a desktop shortcut option or manual launch script (`Launch MuscleMemory.bat` / `launch.vbs`).

---

## 6. Left to the Builder

- Exact SQLite schema (`profile`, `daily_logs`, `weight_logs`, `meals`, `split_days`, `session_exercises`, `muscle_xp`, `athlete_progress`, `daily_quests`, `reco_cache`) and migration/init logic on server startup.
- Flask route structure, schema validation, Ollama HTTP client (`httpx`), and unit/integration tests (`unittest`, mocking Ollama HTTP calls for deterministic local tests).
- Zero-build modular ES-module + CSS + interactive front+back SVG anatomy frontend served directly by Flask, with frontend unit tests via `node --test`.
- Exact TDEE/macro formula and built-in fallback workout splits (Bodyweight / Dumbbells / Full Gym × 3–6 days) for instant offline usability.
- Windows silent launcher script & Startup folder shortcut helper (verified without requiring admin elevation).
