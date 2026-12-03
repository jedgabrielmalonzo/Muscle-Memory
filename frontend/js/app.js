import {
  renderHistoryView,
  renderOnboarding,
  renderSettingsView,
  renderTodayHud,
  renderTopBar,
  renderWeeklySplitView,
} from './components.js';
import { escapeHtml } from './state.js';

const ui = {
  tab: 'today',
  selectedMuscle: null,
  showWeightForm: false,
  showAddExercise: false,
  showManualMeal: false,
  mealDraft: null,
  draftSplitDays: null,
  historyData: null,
  historyDayDetail: null,
  startupStatus: null,
  busy: {
    mealAi: false,
    reco: false,
    muscleAi: false,
    splitAi: false,
    pull: false,
  },
};

let appState = null;

function localDateIso() {
  const d = new Date();
  const tzOffset = d.getTimezoneOffset() * 60000;
  return new Date(d.getTime() - tzOffset).toISOString().slice(0, 10);
}

function toast(message, isError = false) {
  const root = document.getElementById('toast-root');
  if (!root) return;
  const el = document.createElement('div');
  el.className = `toast ${isError ? 'error' : ''}`;
  el.textContent = message;
  root.appendChild(el);
  setTimeout(() => el.remove(), 3500);
}

async function api(url, options = {}) {
  const res = await fetch(url, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.error || `Request failed (${res.status})`);
  }
  return data;
}

function render() {
  const root = document.getElementById('app');
  if (!root || !appState) return;

  if (!appState.onboarded) {
    root.innerHTML = renderOnboarding(appState.ollama);
    return;
  }

  let body = '';
  if (ui.tab === 'today') body = renderTodayHud(appState, ui);
  else if (ui.tab === 'split') body = renderWeeklySplitView(appState, ui);
  else if (ui.tab === 'history') body = renderHistoryView(appState, ui);
  else if (ui.tab === 'settings') body = renderSettingsView(appState, ui);

  root.innerHTML = `${renderTopBar(appState, ui)}<main>${body}</main>`;
}

async function loadState() {
  const today = localDateIso();
  appState = await api(`/api/state?date=${today}`);
  render();
}

async function loadHistory(month) {
  const m = month || (appState?.date || localDateIso()).slice(0, 7);
  ui.historyData = await api(`/api/history?month=${encodeURIComponent(m)}`);
  render();
}

async function loadStartupStatus() {
  ui.startupStatus = await api('/api/startup');
  render();
}

function bindEvents() {
  const root = document.getElementById('app');

  root.addEventListener('click', async (event) => {
    const muscleGroup = event.target.closest('[data-muscle]');
    if (muscleGroup) {
      ui.selectedMuscle = muscleGroup.getAttribute('data-muscle');
      render();
      return;
    }

    const btn = event.target.closest('[data-action]');
    if (!btn) return;
    const action = btn.getAttribute('data-action');
    const today = appState?.date || localDateIso();

    try {
      if (action === 'switch-tab') {
        ui.tab = btn.getAttribute('data-tab');
        if (ui.tab === 'split') {
          ui.draftSplitDays = structuredClone(appState.split_days || []);
        } else if (ui.tab === 'history') {
          await loadHistory();
          return;
        } else if (ui.tab === 'settings') {
          await loadStartupStatus();
          return;
        }
        render();
      } else if (action === 'add-steps') {
        const delta = Number(btn.getAttribute('data-delta'));
        appState = await api(`/api/daily/steps?date=${today}`, {
          method: 'POST',
          body: JSON.stringify({ delta }),
        });
        render();
      } else if (action === 'add-water') {
        const delta_ml = Number(btn.getAttribute('data-delta'));
        appState = await api(`/api/daily/water?date=${today}`, {
          method: 'POST',
          body: JSON.stringify({ delta_ml }),
        });
        render();
      } else if (action === 'toggle-weight-form') {
        ui.showWeightForm = !ui.showWeightForm;
        render();
      } else if (action === 'toggle-add-exercise') {
        ui.showAddExercise = !ui.showAddExercise;
        render();
      } else if (action === 'toggle-manual-meal') {
        ui.showManualMeal = !ui.showManualMeal;
        render();
      } else if (action === 'discard-meal-draft') {
        ui.mealDraft = null;
        render();
      } else if (action === 'toggle-rest') {
        const is_rest_day = btn.getAttribute('data-rest') === '1';
        appState = await api(`/api/daily/rest?date=${today}`, {
          method: 'POST',
          body: JSON.stringify({ is_rest_day }),
        });
        render();
      } else if (action === 'advance-split') {
        appState = await api(`/api/daily/advance-split?date=${today}`, {
          method: 'POST',
          body: JSON.stringify({}),
        });
        toast(`Loaded ${appState.active_split_day?.name || 'next split day'}`);
        render();
      } else if (action === 'toggle-set') {
        const id = Number(btn.getAttribute('data-id'));
        const set_index = Number(btn.getAttribute('data-set'));
        const completed = btn.getAttribute('data-done') === '1';
        appState = await api(`/api/workout/exercise/${id}`, {
          method: 'PATCH',
          body: JSON.stringify({ set_index, completed }),
        });
        render();
      } else if (action === 'complete-all-sets') {
        const id = Number(btn.getAttribute('data-id'));
        const complete_all = btn.getAttribute('data-done') === '1';
        appState = await api(`/api/workout/exercise/${id}`, {
          method: 'PATCH',
          body: JSON.stringify({ complete_all }),
        });
        render();
      } else if (action === 'delete-exercise') {
        const id = Number(btn.getAttribute('data-id'));
        appState = await api(`/api/workout/exercise/${id}`, { method: 'DELETE' });
        render();
      } else if (action === 'delete-meal') {
        const id = Number(btn.getAttribute('data-id'));
        appState = await api(`/api/meals/${id}`, { method: 'DELETE' });
        render();
      } else if (action === 'refresh-reco') {
        ui.busy.reco = true;
        render();
        appState = await api(`/api/ai/reco?date=${today}`, { method: 'POST', body: '{}' });
        ui.busy.reco = false;
        render();
      } else if (action === 'ai-muscle-exercise') {
        const muscle = btn.getAttribute('data-muscle');
        ui.busy.muscleAi = true;
        render();
        const res = await api(`/api/ai/muscle-exercise?date=${today}`, {
          method: 'POST',
          body: JSON.stringify({ muscle, add_to_today: true }),
        });
        ui.busy.muscleAi = false;
        appState = res.state;
        toast(`Added ${res.suggestion.name}!`);
        render();
      } else if (action === 'remove-split-ex') {
        const d = Number(btn.getAttribute('data-day'));
        const e = Number(btn.getAttribute('data-ex'));
        ui.draftSplitDays[d].exercises.splice(e, 1);
        render();
      } else if (action === 'save-split-days') {
        appState = await api(`/api/splits?date=${today}`, {
          method: 'PUT',
          body: JSON.stringify({ days: ui.draftSplitDays }),
        });
        ui.draftSplitDays = structuredClone(appState.split_days);
        toast('Weekly split saved');
        render();
      } else if (action === 'ai-regenerate-split') {
        ui.busy.splitAi = true;
        render();
        appState = await api(`/api/splits/generate?date=${today}`, { method: 'POST', body: '{}' });
        ui.busy.splitAi = false;
        ui.draftSplitDays = structuredClone(appState.split_days);
        toast('Generated new split!');
        render();
      } else if (action === 'select-history-day') {
        const dateStr = btn.getAttribute('data-date');
        ui.historyDayDetail = await api(`/api/history/day/${dateStr}`);
        render();
      } else if (action === 'pull-default-model') {
        ui.busy.pull = true;
        render();
        await api('/api/ollama/pull', {
          method: 'POST',
          body: JSON.stringify({ model: 'llama3.2:3b' }),
        });
        ui.busy.pull = false;
        toast('Pulled llama3.2:3b successfully!');
        await loadState();
      } else if (action === 'toggle-startup') {
        const enabled = btn.getAttribute('data-enable') === '1';
        ui.startupStatus = await api('/api/startup', {
          method: 'POST',
          body: JSON.stringify({ enabled }),
        });
        toast(enabled ? 'Windows auto-launch enabled' : 'Windows auto-launch disabled');
        render();
      }
    } catch (err) {
      ui.busy = { mealAi: false, reco: false, muscleAi: false, splitAi: false, pull: false };
      toast(err.message, true);
      render();
    }
  });

  root.addEventListener('change', async (event) => {
    const el = event.target;
    const action = el.getAttribute('data-action');
    if (!action) return;
    const today = appState?.date || localDateIso();
    try {
      if (action === 'change-persona') {
        appState = await api('/api/profile', {
          method: 'PUT',
          body: JSON.stringify({ coach_persona: el.value, date: today }),
        });
        toast(`Coach switched to ${el.value}`);
        render();
      } else if (action === 'set-metric') {
        const id = Number(el.getAttribute('data-id'));
        const set_index = Number(el.getAttribute('data-set'));
        const field = el.getAttribute('data-field');
        const val = el.value === '' ? null : Number(el.value);
        appState = await api(`/api/workout/exercise/${id}`, {
          method: 'PATCH',
          body: JSON.stringify({ set_index, [field]: val }),
        });
      } else if (action === 'edit-day-name') {
        const d = Number(el.getAttribute('data-day'));
        ui.draftSplitDays[d].name = el.value;
      } else if (action === 'change-history-month') {
        await loadHistory(el.value);
      }
    } catch (err) {
      toast(err.message, true);
    }
  });

  root.addEventListener('submit', async (event) => {
    event.preventDefault();
    const form = event.target;
    const fd = new FormData(form);
    const today = appState?.date || localDateIso();

    try {
      if (form.id === 'onboarding-form') {
        const payload = Object.fromEntries(fd.entries());
        appState = await api(`/api/onboarding?date=${today}`, {
          method: 'POST',
          body: JSON.stringify(payload),
        });
        toast('Muscle Memory ready!');
        render();
      } else if (form.id === 'weight-form') {
        appState = await api(`/api/daily/weight?date=${today}`, {
          method: 'POST',
          body: JSON.stringify({ weight: Number(fd.get('weight')), unit: appState.profile.unit }),
        });
        ui.showWeightForm = false;
        toast('Weight logged');
        render();
      } else if (form.id === 'add-exercise-form') {
        appState = await api(`/api/workout/exercise?date=${today}`, {
          method: 'POST',
          body: JSON.stringify({
            name: fd.get('name'),
            muscle: fd.get('muscle'),
            sets: Number(fd.get('sets')),
            reps: fd.get('reps'),
          }),
        });
        ui.showAddExercise = false;
        render();
      } else if (form.id === 'ai-meal-form') {
        const text = String(fd.get('text') || '').trim();
        ui.busy.mealAi = true;
        render();
        const est = await api('/api/meals/estimate', {
          method: 'POST',
          body: JSON.stringify({ text }),
        });
        ui.busy.mealAi = false;
        ui.mealDraft = { ...est, raw_input: text };
        render();
      } else if (form.id === 'confirm-meal-form') {
        appState = await api(`/api/meals?date=${today}`, {
          method: 'POST',
          body: JSON.stringify({
            name: fd.get('name'),
            calories: Number(fd.get('calories')),
            protein_g: Number(fd.get('protein_g') || 0),
            carbs_g: Number(fd.get('carbs_g') || 0),
            fat_g: Number(fd.get('fat_g') || 0),
            source: 'ai',
            raw_input: ui.mealDraft?.raw_input || '',
          }),
        });
        ui.mealDraft = null;
        render();
      } else if (form.id === 'manual-meal-form') {
        appState = await api(`/api/meals?date=${today}`, {
          method: 'POST',
          body: JSON.stringify({
            name: fd.get('name'),
            calories: Number(fd.get('calories')),
            protein_g: Number(fd.get('protein_g') || 0),
            carbs_g: Number(fd.get('carbs_g') || 0),
            fat_g: Number(fd.get('fat_g') || 0),
            source: 'manual',
          }),
        });
        ui.showManualMeal = false;
        render();
      } else if (form.id === 'settings-form') {
        const payload = Object.fromEntries(fd.entries());
        payload.date = today;
        appState = await api('/api/profile', {
          method: 'PUT',
          body: JSON.stringify(payload),
        });
        toast('Settings saved');
        render();
      } else if (form.classList.contains('add-split-ex-form')) {
        const d = Number(form.getAttribute('data-day'));
        ui.draftSplitDays[d].exercises.push({
          name: String(fd.get('name')),
          muscle: String(fd.get('muscle')),
          sets: Number(fd.get('sets')),
          reps: String(fd.get('reps')),
          notes: '',
        });
        render();
      }
    } catch (err) {
      ui.busy = { mealAi: false, reco: false, muscleAi: false, splitAi: false, pull: false };
      toast(err.message || escapeHtml('Something went wrong'), true);
      render();
    }
  });
}

bindEvents();
loadState().catch((err) => {
  const root = document.getElementById('app');
  if (root) {
    root.innerHTML = `<div class="card center-panel"><h2>Could not load Muscle Memory</h2><p class="sub-number">${escapeHtml(err.message)}</p></div>`;
  }
});
