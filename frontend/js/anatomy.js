export const MUSCLE_LABELS = {
  chest: 'Chest',
  shoulders: 'Shoulders',
  biceps: 'Biceps',
  triceps: 'Triceps',
  forearms: 'Forearms',
  core: 'Core',
  back: 'Back',
  glutes: 'Glutes',
  quads: 'Quads',
  hamstrings: 'Hamstrings',
  calves: 'Calves',
};

export function getMuscleVisualClass(info) {
  const status = info?.status || 'resting';
  if (status === 'completed') return 'muscle-completed';
  if (status === 'targeted') return 'muscle-targeted';
  if (status === 'recovering') return 'muscle-recovering';
  return 'muscle-resting';
}

export function getMuscleOpacity(info) {
  if (!info) return 1;
  if (info.status === 'targeted') {
    return (0.45 + 0.55 * (info.progress || 0)).toFixed(2);
  }
  return '1';
}

function groupAttrs(muscle, anatomyMap, selectedMuscle) {
  const info = anatomyMap?.[muscle] || { status: 'resting', progress: 0, level: 1, target_sets: 0, completed_sets: 0 };
  const cls = getMuscleVisualClass(info);
  const selected = selectedMuscle === muscle ? ' is-selected' : '';
  const opacity = getMuscleOpacity(info);
  return `class="muscle-group ${cls}${selected}" data-muscle="${muscle}" style="--muscle-opacity:${opacity}" tabindex="0" role="button" aria-label="${MUSCLE_LABELS[muscle] || muscle}"`;
}

function muscleTitle(muscle, anatomyMap) {
  const info = anatomyMap?.[muscle] || { status: 'resting', level: 1, target_sets: 0, completed_sets: 0 };
  const label = MUSCLE_LABELS[muscle] || muscle;
  return `<title>${label} · Lv.${info.level || 1} (${info.status || 'resting'}, ${info.completed_sets || 0}/${info.target_sets || 0} sets)</title>`;
}

export function renderAnatomySvg(anatomyMap, selectedMuscle = null) {
  return `
  <svg viewBox="0 0 560 440" class="anatomy-svg" xmlns="http://www.w3.org/2000/svg">
    <defs>
      <filter id="glow-emerald" x="-30%" y="-30%" width="160%" height="160%">
        <feGaussianBlur stdDeviation="4" result="blur" />
        <feMerge>
          <feMergeNode in="blur" />
          <feMergeNode in="SourceGraphic" />
        </feMerge>
      </filter>
      <filter id="glow-cyan" x="-25%" y="-25%" width="150%" height="150%">
        <feGaussianBlur stdDeviation="3" result="blur" />
        <feMerge>
          <feMergeNode in="blur" />
          <feMergeNode in="SourceGraphic" />
        </feMerge>
      </filter>
    </defs>

    <!-- View Titles -->
    <text x="140" y="24" text-anchor="middle" class="anatomy-view-label">FRONT</text>
    <text x="420" y="24" text-anchor="middle" class="anatomy-view-label">BACK</text>

    <!-- FRONT SILHOUETTE BASE -->
    <g class="body-silhouette" transform="translate(0, 12)">
      <circle cx="140" cy="40" r="19" />
      <path d="M130 58 L150 58 L155 72 L125 72 Z" />
      <path d="M98 76 Q140 66 182 76 L192 140 L172 195 L168 232 L112 232 L108 195 L88 140 Z" />
      <!-- Hands/Feet subtle anchors -->
      <ellipse cx="64" cy="212" rx="7" ry="11" />
      <ellipse cx="216" cy="212" rx="7" ry="11" />
      <ellipse cx="114" cy="404" rx="11" ry="7" />
      <ellipse cx="166" cy="404" rx="11" ry="7" />

      <!-- SHOULDERS (Front Delts) -->
      <g ${groupAttrs('shoulders', anatomyMap, selectedMuscle)}>
        ${muscleTitle('shoulders', anatomyMap)}
        <path d="M97 74 C82 78, 76 92, 80 107 L98 103 L103 82 Z" />
        <path d="M183 74 C198 78, 204 92, 200 107 L182 103 L177 82 Z" />
      </g>

      <!-- CHEST (Pecs) -->
      <g ${groupAttrs('chest', anatomyMap, selectedMuscle)}>
        ${muscleTitle('chest', anatomyMap)}
        <path d="M104 82 C118 79, 134 83, 138 92 L138 118 C122 122, 106 116, 100 104 Z" />
        <path d="M176 82 C162 79, 146 83, 142 92 L142 118 C158 122, 174 116, 180 104 Z" />
      </g>

      <!-- BICEPS -->
      <g ${groupAttrs('biceps', anatomyMap, selectedMuscle)}>
        ${muscleTitle('biceps', anatomyMap)}
        <path d="M80 109 L97 107 L93 150 L75 147 C73 134, 75 120, 80 109 Z" />
        <path d="M200 109 L183 107 L187 150 L205 147 C207 134, 205 120, 200 109 Z" />
      </g>

      <!-- FOREARMS (Front) -->
      <g ${groupAttrs('forearms', anatomyMap, selectedMuscle)}>
        ${muscleTitle('forearms', anatomyMap)}
        <path d="M74 152 L92 154 L76 202 L62 199 Z" />
        <path d="M206 152 L188 154 L204 202 L218 199 Z" />
      </g>

      <!-- CORE (Abs + Obliques) -->
      <g ${groupAttrs('core', anatomyMap, selectedMuscle)}>
        ${muscleTitle('core', anatomyMap)}
        <rect x="122" y="124" width="16" height="17" rx="4" />
        <rect x="142" y="124" width="16" height="17" rx="4" />
        <rect x="122" y="144" width="16" height="17" rx="4" />
        <rect x="142" y="144" width="16" height="17" rx="4" />
        <rect x="123" y="164" width="15" height="17" rx="4" />
        <rect x="142" y="164" width="15" height="17" rx="4" />
        <path d="M124 185 L156 185 L150 208 L130 208 Z" />
        <path d="M107 134 L118 134 L118 188 L108 180 Z" />
        <path d="M173 134 L162 134 L162 188 L172 180 Z" />
      </g>

      <!-- QUADS -->
      <g ${groupAttrs('quads', anatomyMap, selectedMuscle)}>
        ${muscleTitle('quads', anatomyMap)}
        <path d="M106 218 L136 226 L133 306 L104 302 C100 274, 100 245, 106 218 Z" />
        <path d="M174 218 L144 226 L147 306 L176 302 C180 274, 180 245, 174 218 Z" />
      </g>

      <!-- CALVES (Front outer) -->
      <g ${groupAttrs('calves', anatomyMap, selectedMuscle)}>
        ${muscleTitle('calves', anatomyMap)}
        <path d="M105 320 L127 320 L122 392 L106 390 C100 366, 100 342, 105 320 Z" />
        <path d="M175 320 L153 320 L158 392 L174 390 C180 366, 180 342, 175 320 Z" />
      </g>
    </g>

    <!-- BACK SILHOUETTE BASE -->
    <g class="body-silhouette" transform="translate(280, 12)">
      <circle cx="140" cy="40" r="19" />
      <path d="M130 58 L150 58 L155 72 L125 72 Z" />
      <path d="M98 76 Q140 66 182 76 L192 140 L172 195 L168 232 L112 232 L108 195 L88 140 Z" />
      <ellipse cx="64" cy="212" rx="7" ry="11" />
      <ellipse cx="216" cy="212" rx="7" ry="11" />
      <ellipse cx="114" cy="404" rx="11" ry="7" />
      <ellipse cx="166" cy="404" rx="11" ry="7" />

      <!-- SHOULDERS (Rear Delts) -->
      <g ${groupAttrs('shoulders', anatomyMap, selectedMuscle)}>
        ${muscleTitle('shoulders', anatomyMap)}
        <path d="M97 74 C82 78, 76 92, 80 107 L98 103 L103 82 Z" />
        <path d="M183 74 C198 78, 204 92, 200 107 L182 103 L177 82 Z" />
      </g>

      <!-- BACK (Traps + Lats + Mid-Back) -->
      <g ${groupAttrs('back', anatomyMap, selectedMuscle)}>
        ${muscleTitle('back', anatomyMap)}
        <path d="M126 66 L154 66 L170 86 L140 120 L110 86 Z" />
        <path d="M102 88 L137 122 L137 178 L113 176 L98 124 Z" />
        <path d="M178 88 L143 122 L143 178 L167 176 L182 124 Z" />
      </g>

      <!-- TRICEPS -->
      <g ${groupAttrs('triceps', anatomyMap, selectedMuscle)}>
        ${muscleTitle('triceps', anatomyMap)}
        <path d="M79 109 L96 107 L92 150 L74 147 C72 134, 74 120, 79 109 Z" />
        <path d="M201 109 L184 107 L188 150 L206 147 C208 134, 206 120, 201 109 Z" />
      </g>

      <!-- FOREARMS (Back) -->
      <g ${groupAttrs('forearms', anatomyMap, selectedMuscle)}>
        ${muscleTitle('forearms', anatomyMap)}
        <path d="M74 152 L92 154 L76 202 L62 199 Z" />
        <path d="M206 152 L188 154 L204 202 L218 199 Z" />
      </g>

      <!-- GLUTES -->
      <g ${groupAttrs('glutes', anatomyMap, selectedMuscle)}>
        ${muscleTitle('glutes', anatomyMap)}
        <path d="M109 186 L138 186 L138 232 C121 235, 106 226, 106 208 Z" />
        <path d="M171 186 L142 186 L142 232 C159 235, 174 226, 174 208 Z" />
      </g>

      <!-- HAMSTRINGS -->
      <g ${groupAttrs('hamstrings', anatomyMap, selectedMuscle)}>
        ${muscleTitle('hamstrings', anatomyMap)}
        <path d="M107 236 L136 236 L132 308 L106 304 C101 282, 102 256, 107 236 Z" />
        <path d="M173 236 L144 236 L148 308 L174 304 C179 282, 178 256, 173 236 Z" />
      </g>

      <!-- CALVES (Gastrocnemius) -->
      <g ${groupAttrs('calves', anatomyMap, selectedMuscle)}>
        ${muscleTitle('calves', anatomyMap)}
        <path d="M105 318 C115 314, 126 318, 129 336 L122 392 L106 390 C99 365, 100 338, 105 318 Z" />
        <path d="M175 318 C165 314, 154 318, 151 336 L158 392 L174 390 C181 365, 180 338, 175 318 Z" />
      </g>
    </g>
  </svg>
  `;
}
