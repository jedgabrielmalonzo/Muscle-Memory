# Muscle Memory

A private, local-only Smart Gym HUD powered by **Ollama**, **Python (Flask + SQLite)**, and an interactive **Front & Back Muscle Anatomy** UI.

## Features
- **Split-Screen Gym HUD:** Interactive front & back muscle anatomy on the left (targeted, charged/completed, 48h recovering, click-to-inspect + AI bonus exercises) paired with daily calories/macros, steps, water, workout split, food intake, and Smart Reco on the right.
- **Hybrid Logging:** Instant `+` controls for water, steps, and workout sets (with optional weight & reps), plus plain-English meal calorie/macro estimation via Ollama.
- **Sleek + Gamified:** Per-muscle XP & levels, overall Athlete Level, daily mini-quests, rolling split rotation with Rest Days, and selectable AI Coach vibes (`Supportive`, `Hypeman`, `Drill Sergeant`).
- **Windows Auto-Launch:** Runs silently in a frameless Edge `--app` window and can auto-start on Windows login via Settings (no admin rights required).

## Quick Start (Windows)
1. Double-click `Launch MuscleMemory.bat` (or run `python run_server.py --open`).
2. *(Optional for AI features)* Pull a lightweight Ollama model:
   ```powershell
   ollama pull llama3.2:3b
   ```
   Or pull it directly inside **Settings** in the app. Core tracking and starter splits work offline even with no model pulled.
3. To auto-launch when your computer starts, open **Settings -> Enable Auto-Launch**.

## Running Tests
```powershell
python -m unittest discover -s tests -v
node --test tests/frontend.test.mjs
```
