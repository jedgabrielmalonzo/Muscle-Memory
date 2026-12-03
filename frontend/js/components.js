import { MUSCLE_LABELS, renderAnatomySvg } from './anatomy.js';
import {
  buildLinePath,
  computeCalendarDays,
  computeCalorieProgress,
  escapeHtml,
  formatWeight,
} from './state.js';

export function renderTopBar(state, ui) {
  const athlete = state.athlete || { level: 1, xp_in_level: 0, xp_for_next: 100, current_streak: 0 };
  const ollamaOk = state.ollama?.reachable;
  const modelsCount = state.ollama?.models?.length || 0;
  const activeModel = state.profile?.ollama_model || '';
  const persona = state.profile?.coach_persona || 'supportive';

  const aiBadge = !ollamaOk
    ? '<span class="pill pill-ai-off">Ollama Offline</span>'
    : activeModel
      ? `<span class="pill pill-ai-on">AI · ${escapeHtml(activeModel)}</span>`
      : `<span class="pill pill-ai-off">AI · ${modelsCount} models</span>`;

  const tabs = [
    ['today', 'Today'],
    ['split', 'Weekly Split'],
    ['history', 'History'],
    ['settings', 'Settings'],
  ];

  return `
    <header class="topbar">
      <div class="brand-group">
        <div class="brand-mark">MM</div>
        <div>
          <div class="brand-title">Muscle Memory</div>
          <div class="brand-sub">${escapeHtml(state.date)} ${state.profile?.nickname ? `· ${escapeHtml(state.profile.nickname)}` : ''}</div>
        </div>
      </div>

      <nav class="nav-tabs" aria-label="Main navigation">
        ${tabs
          .map(
            ([id, label]) =>
              `<button class="nav-btn ${ui.tab === id ? 'active' : ''}" data-action="switch-tab" data-tab="${id}">${label}</button>`,
          )
          .join('')}
      </nav>

      <div class="hud-pills">
        <span class="pill pill-streak" title="Longest streak: ${athlete.longest_streak || 0} days">🔥 ${athlete.current_streak || 0}d Streak</span>
        <span class="pill pill-xp">⚡ Lv.${athlete.level} (${athlete.xp_in_level}/${athlete.xp_for_next} XP)</span>
        ${aiBadge}
        <select class="input" style="padding:4px 8px;font-size:12px" data-action="change-persona" aria-label="Coach personality">
          <option value="supportive" ${persona === 'supportive' ? 'selected' : ''}>Coach: Supportive</option>
          <option value="hypeman" ${persona === 'hypeman' ? 'selected' : ''}>Coach: Hypeman</option>
          <option value="drill" ${persona === 'drill' ? 'selected' : ''}>Coach: Drill Sgt</option>
        </select>
      </div>
    </header>
  `;
}

export function renderOnboarding(ollama) {
  const models = ollama?.models || [];
  return `
    <div class="card center-panel">
      <div class="card-header">
        <div>
          <h1 style="margin:0 0 4px;font-size:24px;">Welcome to Muscle Memory</h1>
          <div class="sub-number">Your private, local-only Smart Gym HUD. Set your baseline once—you can adjust targets anytime.</div>
        </div>
      </div>

      <form id="onboarding-form">
        <div class="form-grid">
          <label class="field">
            Nickname (optional)
            <input class="input" name="nickname" placeholder="e.g. Jed" />
          </label>
          <label class="field">
            Primary Goal
            <select class="input" name="goal">
              <option value="cut">Cut (Fat Loss)</option>
              <option value="maintain" selected>Maintain / Recomp</option>
              <option value="bulk">Lean Bulk (Muscle Gain)</option>
            </select>
          </label>
          <label class="field">
            Age
            <input class="input" type="number" name="age" value="25" min="13" max="95" required />
          </label>
          <label class="field">
            Sex (for BMR baseline)
            <select class="input" name="sex">
              <option value="male" selected>Male</option>
              <option value="female">Female</option>
            </select>
          </label>
          <label class="field">
            Height (cm)
            <input class="input" type="number" name="height_cm" value="175" min="120" max="240" required />
          </label>
          <label class="field">
            Current Weight (kg)
            <input class="input" type="number" step="0.1" name="weight_kg" value="75" min="35" max="250" required />
          </label>
          <label class="field">
            Equipment
            <select class="input" name="equipment">
              <option value="bodyweight">Bodyweight Only</option>
              <option value="dumbbells" selected>Dumbbells / Home Gym</option>
              <option value="full_gym">Full Commercial Gym</option>
            </select>
          </label>
          <label class="field">
            Workouts Per Week
            <select class="input" name="workouts_per_week">
              <option value="3">3 Days / Week</option>
              <option value="4" selected>4 Days / Week</option>
              <option value="5">5 Days / Week</option>
              <option value="6">6 Days / Week</option>
            </select>
          </label>
          <label class="field">
            Weight Unit
            <select class="input" name="unit">
              <option value="kg" selected>kg</option>
              <option value="lbs">lbs</option>
            </select>
          </label>
          <label class="field">
            AI Coach Vibe
            <select class="input" name="coach_persona">
              <option value="supportive" selected>Supportive Coach</option>
              <option value="hypeman">Hypeman</option>
              <option value="drill">Drill Sergeant</option>
            </select>
          </label>
        </div>

        <div style="margin-top:14px;padding:12px;border-radius:10px;background:var(--bg-elev);border:1px solid var(--border);">
          <div style="font-size:13px;font-weight:600;margin-bottom:6px;">Local AI (Ollama)</div>
          ${
            models.length > 0
              ? `<label class="field">Installed Ollama Model
                  <select class="input" name="ollama_model">
                    ${models.map((m) => `<option value="${escapeHtml(m)}">${escapeHtml(m)}</option>`).join('')}
                  </select>
                </label>`
              : `<div class="sub-number">No Ollama model pulled yet—that's totally fine! We'll load a built-in starter split immediately, and you can pull a model in Settings anytime.</div>`
          }
        </div>

        <div class="btn-row" style="margin-top:16px;justify-content:flex-end;">
          <button type="submit" class="btn btn-primary" style="padding:10px 20px;font-size:14px;">Launch My Smart Gym</button>
        </div>
      </form>
    </div>
  `;
}

function renderMuscleInspector(state, ui) {
  const muscle = ui.selectedMuscle || Object.values(state.anatomy || {}).find((m) => m.status === 'targeted' || m.status === 'completed')?.muscle || 'chest';
  const info = state.anatomy?.[muscle] || { muscle, status: 'resting', level: 1, xp_in_level: 0, xp_for_next: 100, target_sets: 0, completed_sets: 0 };
  const pct = Math.round((info.xp_in_level / Math.max(1, info.xp_for_next)) * 100);
  const matchingExercises = (state.exercises || []).filter((e) => e.muscle === muscle);

  return `
    <div class="muscle-inspector">
      <div class="card-header" style="margin-bottom:6px;">
        <div>
          <strong style="font-size:15px;">${escapeHtml(MUSCLE_LABELS[muscle] || muscle)}</strong>
          <span class="muscle-tag" style="margin-left:6px;">Lv.${info.level} · ${escapeHtml(info.status)}</span>
        </div>
        <button class="btn btn-sm btn-primary" data-action="ai-muscle-exercise" data-muscle="${escapeHtml(muscle)}" ${ui.busy.muscleAi ? 'disabled' : ''}>
          ${ui.busy.muscleAi ? 'Thinking...' : '+ AI Bonus Exercise'}
        </button>
      </div>
      <div class="progress-track" style="height:6px;margin:4px 0 6px;">
        <div class="progress-fill" style="width:${pct}%"></div>
      </div>
      <div class="sub-number" style="font-size:12px;">
        Muscle XP: ${info.xp_in_level}/${info.xp_for_next} · Today: ${info.completed_sets}/${info.target_sets} sets
        ${info.last_worked_date ? ` · Last worked: ${escapeHtml(info.last_worked_date)}` : ''}
      </div>
      ${
        matchingExercises.length
          ? `<div style="margin-top:6px;font-size:12px;color:#cbd5e1;">Today: ${matchingExercises.map((e) => escapeHtml(e.name)).join(', ')}</div>`
          : ''
      }
    </div>
  `;
}

export function renderTodayHud(state, ui) {
  const p = state.profile;
  const d = state.daily_log;
  const totals = state.nutrition_totals;
  const cal = computeCalorieProgress(totals.calories, p.calorie_target);
  const waterPct = Math.min(100, Math.round((d.water_ml / Math.max(1, p.water_target_ml)) * 100));
  const stepsPct = Math.min(100, Math.round((d.steps / Math.max(1, p.step_target)) * 100));

  return `
    <div class="hud-grid">
      <!-- LEFT: ANATOMY -->
      <section class="card anatomy-panel">
        <div class="card-header">
          <h2 class="card-title">Today's Muscle Target</h2>
          <span class="sub-number">${d.is_rest_day ? 'Recovery Focus' : escapeHtml(state.active_split_day?.name || 'Custom Day')}</span>
        </div>
        <div class="anatomy-wrap">
          ${renderAnatomySvg(state.anatomy, ui.selectedMuscle)}
        </div>
        <div class="legend-row">
          <span class="legend-item"><span class="dot dot-cyan"></span> Targeted</span>
          <span class="legend-item"><span class="dot dot-emerald"></span> Charged / Done</span>
          <span class="legend-item"><span class="dot dot-amber"></span> Recovering (48h)</span>
          <span class="legend-item"><span class="dot dot-slate"></span> Resting</span>
        </div>
        ${renderMuscleInspector(state, ui)}
      </section>

      <!-- RIGHT: DAILY METRICS, WORKOUT, MEALS, SMART RECO -->
      <section class="right-stack">
        <!-- Calories & Weight -->
        <div class="card">
          <div class="card-header">
            <h2 class="card-title">Daily Calories & Macros</h2>
            <div class="btn-row">
              <span class="sub-number">Weight: <strong>${formatWeight(p.weight_kg, p.unit)}</strong></span>
              <button class="btn btn-sm" data-action="toggle-weight-form">Log Weight</button>
            </div>
          </div>

          <div style="display:flex;justify-content:space-between;align-items:baseline;flex-wrap:wrap;gap:8px;">
            <div>
              <span class="big-number">${cal.consumed.toLocaleString()}</span>
              <span class="sub-number"> / ${cal.target.toLocaleString()} kcal</span>
            </div>
            <span class="sub-number" style="color:${cal.over ? 'var(--rose)' : 'var(--emerald)'};font-weight:700;">
              ${cal.over ? `${Math.abs(cal.remaining)} kcal over` : `${cal.remaining} kcal left`}
            </span>
          </div>
          <div class="progress-track">
            <div class="progress-fill ${cal.over ? 'over' : ''}" style="width:${cal.percent}%"></div>
          </div>
          <div class="macro-row">
            <span class="macro-chip">Protein: <strong>${totals.protein_g}g</strong> / ${p.protein_target}g</span>
            <span class="macro-chip">Carbs: <strong>${totals.carbs_g}g</strong> / ${p.carbs_target}g</span>
            <span class="macro-chip">Fat: <strong>${totals.fat_g}g</strong> / ${p.fat_target}g</span>
          </div>

          ${
            ui.showWeightForm
              ? `<form id="weight-form" class="btn-row" style="margin-top:10px;">
                  <input class="input" type="number" step="0.1" name="weight" value="${p.unit === 'lbs' ? (p.weight_kg * 2.20462).toFixed(1) : p.weight_kg}" style="width:110px" required />
                  <span class="sub-number">${escapeHtml(p.unit)}</span>
                  <button type="submit" class="btn btn-sm btn-primary">Save</button>
                </form>`
              : ''
          }
        </div>

        <!-- Steps & Water -->
        <div class="metrics-row">
          <div class="card">
            <div class="card-header">
              <h2 class="card-title">Steps</h2>
              <span class="sub-number">${stepsPct}%</span>
            </div>
            <div>
              <span class="big-number">${d.steps.toLocaleString()}</span>
              <span class="sub-number"> / ${p.step_target.toLocaleString()}</span>
            </div>
            <div class="progress-track"><div class="progress-fill" style="width:${stepsPct}%"></div></div>
            <div class="btn-row">
              <button class="btn btn-sm" data-action="add-steps" data-delta="500">+500</button>
              <button class="btn btn-sm" data-action="add-steps" data-delta="1000">+1,000</button>
              <button class="btn btn-sm" data-action="add-steps" data-delta="2500">+2,500</button>
            </div>
          </div>

          <div class="card">
            <div class="card-header">
              <h2 class="card-title">Water Intake</h2>
              <span class="sub-number">${waterPct}%</span>
            </div>
            <div>
              <span class="big-number">${d.water_ml.toLocaleString()}</span>
              <span class="sub-number"> / ${p.water_target_ml.toLocaleString()} ml</span>
            </div>
            <div class="progress-track"><div class="progress-fill" style="width:${waterPct}%"></div></div>
            <div class="btn-row">
              <button class="btn btn-sm" data-action="add-water" data-delta="250">+250ml</button>
              <button class="btn btn-sm" data-action="add-water" data-delta="500">+500ml</button>
              <button class="btn btn-sm" data-action="add-water" data-delta="1000">+1L</button>
            </div>
          </div>
        </div>

        <!-- Today's Workout Split -->
        <div class="card">
          <div class="card-header">
            <div>
              <h2 class="card-title">Workout Split</h2>
              <div class="sub-number">${d.is_rest_day ? 'Rest & Recovery Day' : escapeHtml(state.active_split_day?.name || 'Custom Session')}</div>
            </div>
            <div class="btn-row">
              <button class="btn btn-sm" data-action="toggle-rest" data-rest="${d.is_rest_day ? '0' : '1'}">
                ${d.is_rest_day ? 'Resume Workout' : 'Mark Rest Day'}
              </button>
              <button class="btn btn-sm" data-action="advance-split">Next Split Day</button>
              <button class="btn btn-sm" data-action="toggle-add-exercise">+ Add Exercise</button>
            </div>
          </div>

          ${
            ui.showAddExercise
              ? `<form id="add-exercise-form" class="btn-row" style="margin-bottom:10px;padding:8px;background:var(--bg-elev);border-radius:10px;">
                  <input class="input" name="name" placeholder="Exercise name" required style="flex:1;min-width:140px;" />
                  <select class="input" name="muscle">
                    ${Object.entries(MUSCLE_LABELS).map(([k, v]) => `<option value="${k}">${v}</option>`).join('')}
                  </select>
                  <input class="input" type="number" name="sets" value="3" min="1" max="8" style="width:65px" />
                  <input class="input" name="reps" value="10" style="width:72px" />
                  <button type="submit" class="btn btn-sm btn-primary">Add</button>
                </form>`
              : ''
          }

          ${
            d.is_rest_day
              ? `<div class="reco-box">
                  <strong>Rest Day Active</strong>
                  <div class="sub-number" style="margin-top:4px;">Your rolling split stays paused so you won't skip your next muscle day. Walk, hydrate, and recover—2 daily habits still keep your streak alive!</div>
                </div>`
              : `<div class="exercise-list">
                  ${(state.exercises || [])
                    .map((ex) => {
                      const allDone = ex.sets_completed.length && ex.sets_completed.every(Boolean);
                      return `
                        <div class="exercise-item">
                          <div class="exercise-top">
                            <div>
                              <strong>${escapeHtml(ex.name)}</strong>
                              <span class="muscle-tag" style="margin-left:6px;">${escapeHtml(MUSCLE_LABELS[ex.muscle] || ex.muscle)}</span>
                              <span class="sub-number" style="margin-left:6px;">${ex.target_sets} × ${escapeHtml(ex.target_reps)}</span>
                            </div>
                            <div class="btn-row">
                              <button class="btn btn-sm ${allDone ? 'btn-primary' : ''}" data-action="complete-all-sets" data-id="${ex.id}" data-done="${allDone ? '0' : '1'}">
                                ${allDone ? '✓ Done' : 'Complete All'}
                              </button>
                              <button class="btn btn-sm btn-ghost btn-danger" data-action="delete-exercise" data-id="${ex.id}" title="Remove from today">✕</button>
                            </div>
                          </div>
                          <div class="sets-row">
                            ${ex.sets_completed
                              .map((done, idx) => {
                                const w = ex.set_weights?.[idx] ?? '';
                                const r = ex.set_reps?.[idx] ?? '';
                                return `
                                  <div class="set-chip ${done ? 'done' : ''}">
                                    <button class="set-toggle" data-action="toggle-set" data-id="${ex.id}" data-set="${idx}" data-done="${done ? '0' : '1'}">
                                      ${done ? '✓' : idx + 1}
                                    </button>
                                    <input class="mini-input" type="number" step="0.5" min="0" placeholder="${escapeHtml(p.unit)}" value="${w}" data-action="set-metric" data-field="weight" data-id="${ex.id}" data-set="${idx}" aria-label="Weight set ${idx + 1}" />
                                    <input class="mini-input" type="number" min="0" placeholder="${escapeHtml(ex.target_reps)}" value="${r}" data-action="set-metric" data-field="reps" data-id="${ex.id}" data-set="${idx}" aria-label="Reps set ${idx + 1}" />
                                  </div>
                                `;
                              })
                              .join('')}
                          </div>
                        </div>
                      `;
                    })
                    .join('')}
                </div>`
          }
        </div>

        <!-- Food Intake -->
        <div class="card">
          <div class="card-header">
            <h2 class="card-title">Food Intake</h2>
            <button class="btn btn-sm" data-action="toggle-manual-meal">${ui.showManualMeal ? 'Hide Manual Form' : '+ Manual Entry'}</button>
          </div>

          <form id="ai-meal-form" class="btn-row">
            <input class="input" name="text" placeholder="Type meal in plain English (e.g. 2 eggs, 1 cup rice, iced coffee)" style="flex:1;min-width:220px;" required />
            <button type="submit" class="btn btn-primary" ${ui.busy.mealAi ? 'disabled' : ''}>
              ${ui.busy.mealAi ? 'Estimating...' : 'AI Estimate & Log'}
            </button>
          </form>

          ${
            ui.mealDraft
              ? `<form id="confirm-meal-form" style="margin-top:10px;padding:10px;border-radius:10px;background:var(--bg-elev);border:1px solid rgba(34,211,238,0.4);">
                  <div style="font-size:12px;color:var(--cyan);font-weight:700;margin-bottom:6px;">AI Estimate — Confirm or Tweak</div>
                  <div class="btn-row">
                    <input class="input" name="name" value="${escapeHtml(ui.mealDraft.name)}" style="flex:1;min-width:140px;" required />
                    <input class="input" type="number" name="calories" value="${ui.mealDraft.calories}" style="width:82px;" required />
                    <input class="input" type="number" step="0.1" name="protein_g" value="${ui.mealDraft.protein_g}" style="width:70px;" title="Protein (g)" />
                    <input class="input" type="number" step="0.1" name="carbs_g" value="${ui.mealDraft.carbs_g}" style="width:70px;" title="Carbs (g)" />
                    <input class="input" type="number" step="0.1" name="fat_g" value="${ui.mealDraft.fat_g}" style="width:70px;" title="Fat (g)" />
                    <button type="submit" class="btn btn-sm btn-primary">Save Meal</button>
                    <button type="button" class="btn btn-sm" data-action="discard-meal-draft">Cancel</button>
                  </div>
                </form>`
              : ''
          }

          ${
            ui.showManualMeal
              ? `<form id="manual-meal-form" class="btn-row" style="margin-top:10px;padding:8px;background:var(--bg-elev);border-radius:10px;">
                  <input class="input" name="name" placeholder="Meal name" style="flex:1;min-width:140px;" required />
                  <input class="input" type="number" name="calories" placeholder="kcal" style="width:82px;" required />
                  <input class="input" type="number" step="0.1" name="protein_g" placeholder="P(g)" style="width:68px;" />
                  <input class="input" type="number" step="0.1" name="carbs_g" placeholder="C(g)" style="width:68px;" />
                  <input class="input" type="number" step="0.1" name="fat_g" placeholder="F(g)" style="width:68px;" />
                  <button type="submit" class="btn btn-sm btn-primary">Add</button>
                </form>`
              : ''
          }

          <div class="meal-list">
            ${
              state.meals.length === 0
                ? '<div class="sub-number">No meals logged yet today.</div>'
                : state.meals
                    .map(
                      (m) => `
                        <div class="meal-row">
                          <div>
                            <strong>${escapeHtml(m.name)}</strong>
                            <span class="sub-number" style="margin-left:8px;">${m.calories} kcal · P ${m.protein_g}g · C ${m.carbs_g}g · F ${m.fat_g}g</span>
                          </div>
                          <button class="btn btn-sm btn-ghost btn-danger" data-action="delete-meal" data-id="${m.id}">✕</button>
                        </div>
                      `,
                    )
                    .join('')
            }
          </div>
        </div>

        <!-- Daily Mini-Quests & Smart Reco -->
        <div class="card">
          <div class="card-header">
            <h2 class="card-title">Daily Mini-Quests & Smart Reco</h2>
            <button class="btn btn-sm btn-primary" data-action="refresh-reco" ${ui.busy.reco ? 'disabled' : ''}>
              ${ui.busy.reco ? 'Coaching...' : 'Refresh Smart Reco'}
            </button>
          </div>
          <div class="quest-list">
            ${(state.quests || [])
              .map(
                (q) => `
                  <div class="quest-card ${q.completed ? 'done' : ''}">
                    <div style="font-weight:700;margin-bottom:3px;">${q.completed ? '✓ ' : ''}${escapeHtml(q.title)}</div>
                    <div class="sub-number" style="font-size:11.5px;">+${q.xp_reward} XP</div>
                  </div>
                `,
              )
              .join('')}
          </div>
          <div class="reco-box">
            <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:4px;">
              <strong style="font-size:12.5px;color:var(--cyan);">SMART RECO (${escapeHtml(p.coach_persona.toUpperCase())})</strong>
              ${state.reco?.tip_type ? `<span class="muscle-tag">${escapeHtml(state.reco.tip_type)}</span>` : ''}
            </div>
            <div style="font-size:13.5px;line-height:1.45;">
              ${escapeHtml(state.reco?.summary || 'Click "Refresh Smart Reco" anytime for tailored coaching based on your remaining calories, steps, water, and workout.')}
            </div>
          </div>
        </div>
      </section>
    </div>
  `;
}

export function renderWeeklySplitView(state, ui) {
  const days = ui.draftSplitDays || state.split_days || [];
  return `
    <div class="card">
      <div class="card-header">
        <div>
          <h2 class="card-title">Weekly Rolling Split (${days.length} Days)</h2>
          <div class="sub-number">Current rotation cursor: Day ${(state.athlete?.rotation_index || 0) % Math.max(1, days.length) + 1}</div>
        </div>
        <div class="btn-row">
          <button class="btn" data-action="ai-regenerate-split" ${ui.busy.splitAi ? 'disabled' : ''}>
            ${ui.busy.splitAi ? 'Generating...' : 'Regenerate with Ollama'}
          </button>
          <button class="btn btn-primary" data-action="save-split-days">Save Split Changes</button>
        </div>
      </div>

      <div class="form-grid">
        ${days
          .map(
            (day, dIdx) => `
              <div class="exercise-item">
                <div class="exercise-top">
                  <input class="input" value="${escapeHtml(day.name)}" data-action="edit-day-name" data-day="${dIdx}" style="font-weight:700;flex:1;" />
                </div>
                <div class="exercise-list">
                  ${day.exercises
                    .map(
                      (ex, eIdx) => `
                        <div class="btn-row" style="justify-content:space-between;">
                          <span style="font-size:13px;">
                            <strong>${escapeHtml(ex.name)}</strong>
                            <span class="muscle-tag" style="margin-left:5px;">${escapeHtml(ex.muscle)}</span>
                            <span class="sub-number" style="margin-left:5px;">${ex.sets}×${escapeHtml(ex.reps)}</span>
                          </span>
                          <button class="btn btn-sm btn-danger" data-action="remove-split-ex" data-day="${dIdx}" data-ex="${eIdx}">✕</button>
                        </div>
                      `,
                    )
                    .join('')}
                </div>
                <form class="btn-row add-split-ex-form" data-day="${dIdx}" style="margin-top:8px;">
                  <input class="input" name="name" placeholder="Add exercise" required style="flex:1;min-width:120px;" />
                  <select class="input" name="muscle">
                    ${Object.entries(MUSCLE_LABELS).map(([k, v]) => `<option value="${k}">${v}</option>`).join('')}
                  </select>
                  <input class="input" type="number" name="sets" value="3" min="1" max="8" style="width:58px;" />
                  <input class="input" name="reps" value="10" style="width:62px;" />
                  <button type="submit" class="btn btn-sm">+</button>
                </form>
              </div>
            `,
          )
          .join('')}
      </div>
    </div>
  `;
}

export function renderHistoryView(state, ui) {
  const hist = ui.historyData || { month: state.date.slice(0, 7), days: [], weights: [], muscles: [] };
  const calGrid = computeCalendarDays(hist.month, hist.days);
  const weightValues = (hist.weights || []).map((w) => w.weight_kg);
  const weightPath = buildLinePath(weightValues, 300, 90);
  const calorieValues = (hist.days || []).map((d) => d.calories);
  const caloriePath = buildLinePath(calorieValues, 300, 90);
  const detail = ui.historyDayDetail;

  return `
    <div class="hud-grid">
      <div class="card">
        <div class="card-header">
          <h2 class="card-title">${escapeHtml(calGrid.monthLabel)}</h2>
          <input class="input" type="month" value="${escapeHtml(hist.month)}" data-action="change-history-month" />
        </div>
        <div class="calendar-grid">
          ${['Sun', 'Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat'].map((d) => `<div class="cal-head">${d}</div>`).join('')}
          ${calGrid.cells
            .map((cell) => {
              if (cell.empty) return '<div class="cal-cell empty"></div>';
              const s = cell.summary;
              const isSelected = detail?.date === cell.date;
              return `
                <div class="cal-cell ${s?.streak_qualified ? 'streak' : ''} ${isSelected ? 'active' : ''}" data-action="select-history-day" data-date="${cell.date}">
                  <strong>${cell.day}</strong>
                  <div class="sub-number" style="font-size:11px;">
                    ${s ? `${s.calories} kcal${s.workout_completed ? ' · ✓' : ''}` : '—'}
                  </div>
                </div>
              `;
            })
            .join('')}
        </div>

        ${
          detail
            ? `<div class="muscle-inspector" style="margin-top:12px;">
                <strong>${escapeHtml(detail.date)}</strong>
                <div class="sub-number" style="margin:4px 0;">
                  Calories: ${detail.nutrition_totals.calories} kcal · Steps: ${detail.daily_log?.steps || 0} · Water: ${detail.daily_log?.water_ml || 0} ml
                </div>
                <div class="sub-number">
                  Meals (${detail.meals.length}): ${detail.meals.map((m) => escapeHtml(m.name)).join(', ') || 'None'}
                </div>
                <div class="sub-number">
                  Exercises (${detail.exercises.length}): ${detail.exercises.map((e) => `${escapeHtml(e.name)} (${e.sets_completed.filter(Boolean).length}/${e.target_sets})`).join(', ') || 'None'}
                </div>
              </div>`
            : '<div class="sub-number" style="margin-top:10px;">Click any date to inspect that day’s read-only log.</div>'
        }
      </div>

      <div class="right-stack">
        <div class="card">
          <div class="card-header"><h2 class="card-title">Body Weight Trend</h2></div>
          ${
            weightValues.length
              ? `<svg viewBox="0 0 300 90" style="width:100%;height:110px;background:var(--bg-elev);border-radius:10px;">
                  <path d="${weightPath}" fill="none" stroke="var(--cyan)" stroke-width="2.5" />
                </svg>
                <div class="sub-number" style="margin-top:6px;">Latest: ${formatWeight(weightValues[weightValues.length - 1], state.profile.unit)} (${weightValues.length} check-ins)</div>`
              : '<div class="sub-number">Log weight check-ins to see your trend curve.</div>'
          }
        </div>

        <div class="card">
          <div class="card-header"><h2 class="card-title">Daily Calories Logged (${escapeHtml(hist.month)})</h2></div>
          ${
            calorieValues.length
              ? `<svg viewBox="0 0 300 90" style="width:100%;height:110px;background:var(--bg-elev);border-radius:10px;">
                  <path d="${caloriePath}" fill="none" stroke="var(--emerald)" stroke-width="2.5" />
                </svg>`
              : '<div class="sub-number">No logged calorie entries for this month yet.</div>'
          }
        </div>

        <div class="card">
          <div class="card-header"><h2 class="card-title">Muscle XP Leaderboard</h2></div>
          <div class="macro-row">
            ${(hist.muscles || []).length ? hist.muscles.map((m) => `<span class="macro-chip">${escapeHtml(MUSCLE_LABELS[m.muscle] || m.muscle)}: Lv.${m.level} (${m.xp} XP)</span>`).join('') : '<span class="sub-number">Complete sets to earn Muscle XP!</span>'}
          </div>
        </div>
      </div>
    </div>
  `;
}

export function renderSettingsView(state, ui) {
  const p = state.profile;
  const models = [...(state.ollama?.models || [])];
  if (p.ollama_model && !models.includes(p.ollama_model)) {
    models.unshift(p.ollama_model);
  }
  const startup = ui.startupStatus || { enabled: false, supported: true };

  return `
    <div class="card center-panel">
      <div class="card-header">
        <h2 class="card-title">Settings & Local Setup</h2>
      </div>
      <form id="settings-form">
        <div class="form-grid">
          <label class="field">
            Nickname
            <input class="input" name="nickname" value="${escapeHtml(p.nickname)}" />
          </label>
          <label class="field">
            Weight Unit
            <select class="input" name="unit">
              <option value="kg" ${p.unit === 'kg' ? 'selected' : ''}>kg</option>
              <option value="lbs" ${p.unit === 'lbs' ? 'selected' : ''}>lbs</option>
            </select>
          </label>
          <label class="field">
            Daily Calorie Target (kcal)
            <input class="input" type="number" name="calorie_target" value="${p.calorie_target}" required />
          </label>
          <label class="field">
            Protein Target (g)
            <input class="input" type="number" name="protein_target" value="${p.protein_target}" required />
          </label>
          <label class="field">
            Step Target
            <input class="input" type="number" name="step_target" value="${p.step_target}" required />
          </label>
          <label class="field">
            Water Target (ml)
            <input class="input" type="number" name="water_target_ml" value="${p.water_target_ml}" required />
          </label>
          <label class="field">
            Equipment
            <select class="input" name="equipment">
              <option value="bodyweight" ${p.equipment === 'bodyweight' ? 'selected' : ''}>Bodyweight</option>
              <option value="dumbbells" ${p.equipment === 'dumbbells' ? 'selected' : ''}>Dumbbells</option>
              <option value="full_gym" ${p.equipment === 'full_gym' ? 'selected' : ''}>Full Gym</option>
            </select>
          </label>
          <label class="field">
            Ollama URL
            <input class="input" name="ollama_url" value="${escapeHtml(p.ollama_url)}" />
          </label>
          <label class="field">
            Ollama Model
            <select class="input" name="ollama_model">
              <option value="">None (Offline Mode)</option>
              ${models.map((m) => `<option value="${escapeHtml(m)}" ${p.ollama_model === m ? 'selected' : ''}>${escapeHtml(m)}</option>`).join('')}
            </select>
          </label>
        </div>

        <div class="btn-row" style="margin-top:14px;justify-content:space-between;">
          <button type="submit" class="btn btn-primary">Save Settings</button>
          <div class="btn-row">
            <button type="button" class="btn" data-action="pull-default-model" ${ui.busy.pull ? 'disabled' : ''}>
              ${ui.busy.pull ? 'Pulling llama3.2:3b...' : 'Pull llama3.2:3b via Ollama'}
            </button>
          </div>
        </div>
      </form>

      <div style="margin-top:18px;padding-top:14px;border-top:1px solid var(--border);display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px;">
        <div>
          <strong>Open automatically when Windows starts</strong>
          <div class="sub-number">${startup.enabled ? 'Enabled in Windows Startup folder' : 'Disabled (launch manually with Launch MuscleMemory.bat)'}</div>
        </div>
        <button class="btn ${startup.enabled ? 'btn-danger' : 'btn-primary'}" data-action="toggle-startup" data-enable="${startup.enabled ? '0' : '1'}">
          ${startup.enabled ? 'Disable Auto-Launch' : 'Enable Auto-Launch'}
        </button>
      </div>
    </div>
  `;
}
