import test from 'node:test';
import assert from 'node:assert/strict';

import {
  MUSCLE_LABELS,
  getMuscleVisualClass,
  renderAnatomySvg,
} from '../frontend/js/anatomy.js';
import {
  buildLinePath,
  computeCalorieProgress,
  computeCalendarDays,
  formatWeight,
  mergeAppState,
} from '../frontend/js/state.js';

test('getMuscleVisualClass maps statuses accurately', () => {
  assert.equal(getMuscleVisualClass({ status: 'completed' }), 'muscle-completed');
  assert.equal(getMuscleVisualClass({ status: 'targeted' }), 'muscle-targeted');
  assert.equal(getMuscleVisualClass({ status: 'recovering' }), 'muscle-recovering');
  assert.equal(getMuscleVisualClass({ status: 'resting' }), 'muscle-resting');
});

test('renderAnatomySvg renders all 11 canonical muscle groups across front and back', () => {
  const anatomy = {};
  for (const muscle of Object.keys(MUSCLE_LABELS)) {
    anatomy[muscle] = {
      muscle,
      status: muscle === 'chest' ? 'completed' : muscle === 'back' ? 'targeted' : 'resting',
      progress: muscle === 'chest' ? 1 : 0,
      level: 2,
      xp: 120,
    };
  }
  const svg = renderAnatomySvg(anatomy, 'chest');
  for (const muscle of Object.keys(MUSCLE_LABELS)) {
    assert.ok(svg.includes(`data-muscle="${muscle}"`), `Missing muscle group: ${muscle}`);
  }
  assert.ok(svg.includes('muscle-completed'));
  assert.ok(svg.includes('muscle-targeted'));
  assert.ok(svg.includes('is-selected'));
});

test('computeCalorieProgress handles normal and over-target intake', () => {
  const normal = computeCalorieProgress(1500, 2000);
  assert.equal(normal.percent, 75);
  assert.equal(normal.remaining, 500);
  assert.equal(normal.over, false);

  const over = computeCalorieProgress(2350, 2000);
  assert.equal(over.percent, 100);
  assert.equal(over.remaining, -350);
  assert.equal(over.over, true);
});

test('formatWeight converts kg to lbs cleanly', () => {
  assert.equal(formatWeight(75, 'kg'), '75.0 kg');
  assert.equal(formatWeight(75, 'lbs'), '165.3 lbs');
});

test('computeCalendarDays builds full month grid with summaries', () => {
  const grid = computeCalendarDays('2026-12', [
    { date: '2026-12-03', calories: 1900, workout_completed: true, streak_qualified: true },
  ]);
  assert.equal(grid.monthLabel, 'December 2026');
  const dec3 = grid.cells.find((c) => c.date === '2026-12-03');
  assert.ok(dec3);
  assert.equal(dec3.summary.calories, 1900);
  assert.equal(dec3.summary.workout_completed, true);
});

test('buildLinePath generates valid SVG path for series points', () => {
  const path = buildLinePath([75, 74.5, 74], 300, 100);
  assert.ok(path.startsWith('M '));
  assert.ok(path.includes(' L '));
});

test('mergeAppState preserves existing ollama status when omitted by mutations', () => {
  const prev = { onboarded: true, ollama: { reachable: true, models: ['llama3.2:3b'] } };
  const next = mergeAppState(prev, { onboarded: true, daily_log: { water_ml: 250 } });
  assert.deepEqual(next.ollama, { reachable: true, models: ['llama3.2:3b'] });
});
