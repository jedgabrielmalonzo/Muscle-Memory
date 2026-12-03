export function formatWeight(kg, unit = 'kg') {
  const num = Number(kg || 0);
  if (unit === 'lbs') {
    return `${(num * 2.20462).toFixed(1)} lbs`;
  }
  return `${num.toFixed(1)} kg`;
}

export function computeCalorieProgress(consumed, target) {
  const safeTarget = Math.max(1, Number(target || 2000));
  const c = Math.max(0, Number(consumed || 0));
  const rawPct = Math.round((c / safeTarget) * 100);
  return {
    consumed: c,
    target: safeTarget,
    percent: Math.min(100, rawPct),
    remaining: safeTarget - c,
    over: c > safeTarget,
  };
}

export function computeCalendarDays(yearMonth, daySummaries = []) {
  const [yStr, mStr] = (yearMonth || '2026-12').split('-');
  const year = Number(yStr);
  const monthIdx = Number(mStr) - 1;
  const first = new Date(Date.UTC(year, monthIdx, 1));
  const daysInMonth = new Date(Date.UTC(year, monthIdx + 1, 0)).getUTCDate();
  const startWeekday = first.getUTCDay();

  const summaryMap = new Map();
  for (const item of daySummaries) {
    summaryMap.set(item.date, item);
  }

  const monthNames = [
    'January', 'February', 'March', 'April', 'May', 'June',
    'July', 'August', 'September', 'October', 'November', 'December',
  ];
  const cells = [];
  for (let i = 0; i < startWeekday; i++) {
    cells.push({ empty: true });
  }
  for (let d = 1; d <= daysInMonth; d++) {
    const iso = `${yStr}-${mStr}-${String(d).padStart(2, '0')}`;
    cells.push({
      empty: false,
      day: d,
      date: iso,
      summary: summaryMap.get(iso) || null,
    });
  }
  return {
    monthLabel: `${monthNames[monthIdx] || yearMonth} ${year}`,
    cells,
  };
}

export function buildLinePath(values, width = 300, height = 100, pad = 10) {
  const nums = (values || []).map((v) => Number(v)).filter((v) => Number.isFinite(v));
  if (nums.length === 0) return '';
  if (nums.length === 1) {
    const y = (height / 2).toFixed(1);
    return `M ${pad} ${y} L ${(width - pad).toFixed(1)} ${y}`;
  }
  const minVal = Math.min(...nums);
  const maxVal = Math.max(...nums);
  const span = maxVal - minVal || 1;
  const innerW = width - pad * 2;
  const innerH = height - pad * 2;

  return nums
    .map((val, idx) => {
      const x = pad + (idx / (nums.length - 1)) * innerW;
      const y = pad + (1 - (val - minVal) / span) * innerH;
      return `${idx === 0 ? 'M' : 'L'} ${x.toFixed(1)} ${y.toFixed(1)}`;
    })
    .join(' ');
}

export function escapeHtml(str) {
  return String(str ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

export function mergeAppState(prev, next) {
  if (!next) return prev;
  if (next.ollama) return next;
  return {
    ...next,
    ollama: prev?.ollama || { reachable: false, models: [] },
  };
}
