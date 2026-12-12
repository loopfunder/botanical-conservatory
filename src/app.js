// Application controller for Glasshouse: The Botanical Conservatory.
// Zero innerHTML usage: all text rendered safely via textContent.
import { createConservatoryViewer } from './viewer3d.js';
import { claimUrl, relativeTime, slotLabel, watchActivity } from './activity.js';
import { createPresenceController } from './presence.js';
import { makeReplay, replayFrame } from './replay.js';
import { WINGS } from './conservatory-layout.js';

const stageEl = document.getElementById('stage');
const plateLayer = document.getElementById('plate-layer');
const hudEl = document.getElementById('conservatory-hud');
const inspectorEl = document.getElementById('inspector');
const listEl = document.getElementById('bay-list');
const creditsEl = document.getElementById('credits-list');
const statsEl = document.getElementById('conservatory-stats');
const filterEl = document.getElementById('bay-filter');
const modeWalkBtn = document.getElementById('mode-walk');
const strollToggleBtn = document.getElementById('stroll-toggle');
const modeOrbitBtn = document.getElementById('mode-orbit');
const modeDomeBtn = document.getElementById('mode-dome');
const modeOverviewBtn = document.getElementById('mode-overview');
const moodToggleBtn = document.getElementById('mood-toggle');
const walkControlsEl = document.getElementById('walk-controls');
const liveToggle = document.getElementById('live-toggle');
const liveStatusEl = document.getElementById('live-status');
const presenceToggle = document.getElementById('presence-toggle');
const replayBarEl = document.getElementById('replay-bar');
const replayRangeEl = document.getElementById('replay-range');
const replayPlayBtn = document.getElementById('replay-play');
const replayCaptionEl = document.getElementById('replay-caption');

let indexData = null;
let liveMap = new Map();
let replayData = null;
let replayPlaying = false;
let replayTimer = null;

function contributorHref(handle, projectSlug = 'botanical-conservatory') {
  const h = String(handle || '').trim();
  if (h.startsWith('@') && h.length > 1) return `https://github.com/${encodeURIComponent(h.slice(1))}`;
  if (h) return `https://loopfunder.com/help-build/${projectSlug}/by/${encodeURIComponent(h)}`;
  return `https://loopfunder.com/help-build/${projectSlug}`;
}

function makeLink(href, text, className = '', external = true) {
  const a = document.createElement('a');
  if (className) a.className = className;
  a.href = href;
  a.textContent = text;
  if (external) {
    a.target = '_blank';
    a.rel = 'noopener noreferrer';
  }
  return a;
}

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function syncModeButtons(activeMode) {
  modeWalkBtn.classList.toggle('is-active', activeMode === 'walk');
  modeOrbitBtn.classList.toggle('is-active', activeMode === 'orbit');
  modeDomeBtn.classList.toggle('is-active', activeMode === 'dome');
  modeOverviewBtn.classList.toggle('is-active', activeMode === 'overview');
  walkControlsEl.hidden = activeMode !== 'walk';
}

function syncStrollButton(strolling) {
  strollToggleBtn.textContent = strolling ? 'Pause Stroll' : 'Auto-Stroll';
  strollToggleBtn.setAttribute('aria-pressed', String(strolling));
  strollToggleBtn.classList.toggle('is-active', strolling);
}

function syncMoodButton(mood) {
  moodToggleBtn.textContent = mood === 'sun' ? 'Golden Sun' : 'Mist & Dusk';
  moodToggleBtn.setAttribute('aria-pressed', String(mood === 'dusk'));
}

function updateHud(zoneText, selectedItem = null) {
  if (selectedItem) {
    const title = selectedItem.part?.title ?? selectedItem.title;
    hudEl.textContent = `${selectedItem.id.toUpperCase()} · ${title}`;
    return;
  }
  hudEl.textContent = `${zoneText.toUpperCase()} · GLASSHOUSE PROMENADE`;
}

const viewer = createConservatoryViewer({
  container: stageEl,
  plateLayer,
  onSelect: (id) => selectBay(id, { frame: true, push: true }),
  onModeChange: syncModeButtons,
  onStrollChange: syncStrollButton,
  onMoodChange: syncMoodButton,
  onZoneChange: (zone, item) => {
    const mode = viewer.getMode();
    if (mode === 'overview') hudEl.textContent = 'GLASSHOUSE · FIVE WINGS';
    else if (mode === 'dome') hudEl.textContent = 'PALM DOME · OCULUS';
    else updateHud(zone, item);
  },
});

function selectBay(id, { frame = false, push = false, reveal = false } = {}) {
  const item = indexData?.items.find((it) => it.id === id);
  if (!item) return false;
  const hash = `#${id}`;
  if (push && window.location.hash !== hash) window.history.pushState(null, '', hash);
  showPublished(item);
  if (frame) viewer.focusBay(id);
  else viewer.selectItem(id);
  if (frame) updateHud(item.wing, item);
  renderInspector(item);
  if (reveal) revealStage();
  return true;
}

function selectDefaultBay() {
  const first = indexData.items.find((item) => item.built) ?? indexData.items[0];
  if (first) selectBay(first.id);
}

function restoreBayFromHash() {
  const id = window.location.hash.slice(1).toLowerCase();
  if (!id) return false;
  return selectBay(id, { frame: true, reveal: true });
}

window.addEventListener('hashchange', () => {
  if (!indexData) return;
  if (window.location.hash) {
    restoreBayFromHash();
  } else {
    viewer.focusPreset('walk');
    selectDefaultBay();
  }
});

function renderInspector(item) {
  inspectorEl.replaceChildren();
  const title = item.part?.title ?? item.title;

  const head = el('div', 'insp-head');
  head.append(
    el('span', 'insp-id', `${item.id.toUpperCase()} · ${item.wing.toUpperCase()}`),
    el('span', `badge badge-${item.tier}`, item.tier),
  );
  inspectorEl.appendChild(head);
  inspectorEl.appendChild(el('h3', 'insp-title', title));

  if (item.preview) {
    const img = document.createElement('img');
    img.className = 'insp-preview';
    img.src = item.preview;
    img.alt = `${title} botanical bay blueprint`;
    inspectorEl.appendChild(img);
  }

  inspectorEl.appendChild(el('p', 'insp-summary', item.part?.note ?? item.detail.summary));

  const meta = el('dl', 'insp-meta');
  const addRow = (k, v) => meta.append(el('dt', '', k), el('dd', '', v));
  addRow('Wing', item.wing);
  addRow('Footprint', '6 m × 6 m · H ≤ 8.5 m (Z = 0.0 m)');
  addRow('Height band', `${item.height_band.min_m} to ${item.height_band.max_m} m`);
  addRow('Effort', `${item.detail.effort.label} (~${item.detail.effort.minutes} min)`);

  if (item.built && item.geometry) {
    const maker = item.builder || 'contributor';
    const makerDd = el('dd', '');
    makerDd.appendChild(makeLink(contributorHref(maker), maker, 'credit-link'));
    meta.append(el('dt', '', 'Botanist / Maker'), makerDd);
    addRow('Specimen height', `${item.geometry.height_m} m`);
    addRow('Geometry', `${item.geometry.triangles.toLocaleString()} tris · ${item.geometry.materials} PBR mats`);
    addRow('Baked textures', `${item.geometry.textures ?? 0} embedded PBR maps`);
    addRow('Bundle size', `${(item.part.total_bytes / 1024).toFixed(1)} KB (${item.part.licence})`);
  } else {
    const liveRow = liveMap.get(item.id);
    if (liveRow) addRow('Desk status', slotLabel(liveRow));
    addRow('Verification', 'Node 22 sandbox + Modal L4 Cycles visual jury');
  }
  inspectorEl.appendChild(meta);

  const actions = el('div', 'insp-actions');
  const walkToBtn = el('button', 'btn btn-secondary', 'Walk to bay');
  walkToBtn.type = 'button';
  walkToBtn.addEventListener('click', () => {
    showPublished(item);
    viewer.focusBay(item.id, 'walk');
    revealStage();
  });
  actions.appendChild(walkToBtn);

  const orbitBtn = el('button', 'btn btn-secondary', 'Orbit bay');
  orbitBtn.type = 'button';
  orbitBtn.addEventListener('click', () => {
    selectBay(item.id, { frame: true, push: true, reveal: true });
  });
  actions.appendChild(orbitBtn);

  if (!item.built) {
    const claim = document.createElement('a');
    claim.className = 'btn btn-primary';
    claim.href = claimUrl(item.id);
    claim.target = '_blank';
    claim.rel = 'noopener noreferrer';
    claim.textContent = 'Claim bay on Desk';
    actions.appendChild(claim);
  }
  inspectorEl.appendChild(actions);

  const needsHead = el('h4', 'insp-sub', 'Rung 3 bay brief');
  const ul = el('ul', 'insp-needs');
  for (const n of item.detail.needs) {
    ul.appendChild(el('li', '', n));
  }
  inspectorEl.append(needsHead, ul);
}

// A ticket can be many screens below the canvas. Return keyboard focus with the view.
function revealStage() {
  if (document.activeElement !== document.body) {
    stageEl.tabIndex = -1;
    stageEl.focus({ preventScroll: true });
  }
  stageEl.scrollIntoView({ block: 'center', inline: 'nearest' });
}

function showPublished(item) {
  if (!item.built || !replayData || replayRangeEl.value === replayRangeEl.max) return;
  if (replayFrame(replayData, Number(replayRangeEl.value)).ids.has(item.id)) return;
  replayPlaying = false;
  clearInterval(replayTimer);
  replayPlayBtn.textContent = 'Play planting';
  replayRangeEl.value = replayRangeEl.max;
  applyReplayStep(replayData.events.length);
}

function renderList() {
  if (!indexData) return;
  const filter = filterEl.value;
  listEl.replaceChildren();
  for (const item of indexData.items) {
    if (filter === 'built' && !item.built) continue;
    if (filter === 'open' && item.built) continue;
    if (['starter', 'standard', 'showcase'].includes(filter) && item.tier !== filter) continue;
    if (WINGS.includes(filter) && item.wing !== filter) continue;

    const card = el('button', `plot-card ${item.built ? 'is-built' : 'is-open'}`);
    card.type = 'button';
    const top = el('div', 'card-top');
    top.append(
      el('span', 'card-id', `${item.id.toUpperCase()} · ${item.wing}`),
      el('span', `badge badge-${item.tier}`, item.tier),
    );
    card.appendChild(top);
    card.appendChild(el('div', 'card-title', item.part?.title ?? item.title));
    const subText = item.built
      ? `${item.builder} · ${item.geometry?.height_m ?? 0} m · ${(item.geometry?.triangles ?? 0).toLocaleString()} tris`
      : `6m × 6m · ${item.detail.effort.label} · ${item.height_band.min_m}–${item.height_band.max_m} m`;
    card.appendChild(el('div', 'card-sub', subText));
    const liveRow = liveMap.get(item.id);
    if (!item.built && liveRow) {
      card.appendChild(el('div', 'card-live', slotLabel(liveRow)));
    }
    card.addEventListener('click', () => {
      selectBay(item.id, { frame: true, push: true, reveal: true });
    });
    listEl.appendChild(card);
  }
}

function renderCredits() {
  creditsEl.replaceChildren();
  const entries = indexData.credits ?? [];
  if (!entries.length) {
    creditsEl.appendChild(el('li', 'credit-row', 'All 30 botanical specimen bays are open for planting — claim the first bay on Loopfunder Desk.'));
    return;
  }
  for (const entry of entries) {
    const li = el('li', 'credit-row');
    const strong = el('strong', '');
    strong.appendChild(makeLink(contributorHref(entry.handle), entry.handle, 'credit-link'));
    li.append(strong, el('span', '', ' — '));
    const builtList = entry.bays ?? [];
    builtList.forEach((b, idx) => {
      if (idx > 0) li.appendChild(el('span', '', ', '));
      const a = makeLink(`#${encodeURIComponent(b.id)}`, `${b.id.toUpperCase()} ${b.title}`, 'credit-piece-link', false);
      a.addEventListener('click', (e) => {
        e.preventDefault();
        selectBay(b.id, { frame: true, push: true, reveal: true });
      });
      li.appendChild(a);
    });
    creditsEl.appendChild(li);
  }
}

function applyReplayStep(step) {
  if (!replayData) return;
  const frame = replayFrame(replayData, step);
  viewer.setVisibleIds(frame.ids);
  if (frame.end) {
    replayCaptionEl.textContent = `All ${frame.ids.size} planted bays on view`;
    return;
  }
  replayCaptionEl.textContent = frame.event
    ? `${step} / ${replayData.events.length} · ${frame.event.id.toUpperCase()} ${frame.event.title}`
    : `0 / ${replayData.events.length} · Empty glasshouse`;
}

function setupReplay() {
  replayData = makeReplay(indexData.items);
  if (!replayData.events.length) return;
  replayBarEl.hidden = false;
  replayRangeEl.max = String(replayData.events.length);
  replayRangeEl.value = String(replayData.events.length);
  applyReplayStep(replayData.events.length);

  replayRangeEl.addEventListener('input', () => {
    replayPlaying = false;
    clearInterval(replayTimer);
    replayPlayBtn.textContent = 'Play planting';
    applyReplayStep(Number(replayRangeEl.value));
  });

  replayPlayBtn.addEventListener('click', () => {
    if (replayPlaying) {
      replayPlaying = false;
      clearInterval(replayTimer);
      replayPlayBtn.textContent = 'Play planting';
      return;
    }
    replayPlaying = true;
    replayPlayBtn.textContent = 'Pause';
    let cur = 0;
    replayRangeEl.value = '0';
    applyReplayStep(0);
    replayTimer = setInterval(() => {
      cur += 1;
      if (cur > replayData.events.length) {
        replayPlaying = false;
        clearInterval(replayTimer);
        replayPlayBtn.textContent = 'Play planting';
        return;
      }
      replayRangeEl.value = String(cur);
      applyReplayStep(cur);
    }, 850);
  });
}

// Toolbar bindings
modeWalkBtn.addEventListener('click', () => viewer.focusPreset('walk'));
strollToggleBtn.addEventListener('click', () => viewer.toggleStroll());
modeOrbitBtn.addEventListener('click', () => viewer.focusPreset('orbit'));
modeDomeBtn.addEventListener('click', () => viewer.focusPreset('dome'));
modeOverviewBtn.addEventListener('click', () => viewer.focusPreset('overview'));
moodToggleBtn.addEventListener('click', () => viewer.toggleMood());

for (const btn of document.querySelectorAll('[data-step]')) {
  btn.addEventListener('click', () => {
    const [f, s] = btn.dataset.step.split(',').map(Number);
    viewer.stepWalk(f, s);
  });
}

filterEl.addEventListener('change', renderList);

const activity = watchActivity({
  onUpdate(state) {
    liveMap = state.live;
    viewer.setLiveConstruction(liveMap);
    const latest = state.recent[0];
    liveStatusEl.textContent = latest
      ? `Live · ${latest.item_id.toUpperCase()} ${latest.kind} (${relativeTime(latest.at)})`
      : 'Live · connected to Loopfunder Desk';
    renderList();
  },
  onOffline() {
    liveStatusEl.textContent = 'Live feed unavailable offline';
  },
});

liveToggle.addEventListener('change', () => {
  activity.setLive(liveToggle.checked);
  if (!liveToggle.checked) liveStatusEl.textContent = 'Live activity off';
});

const presence = createPresenceController({
  onChange(_peers, count) {
    liveStatusEl.textContent = count > 0 ? `${count} strolling now` : 'Presence active';
  },
});
presenceToggle.addEventListener('change', () => presence.enable(presenceToggle.checked));

async function init() {
  const res = await fetch('./parts/index.json');
  indexData = await res.json();
  statsEl.textContent = `${indexData.counts.built} planted specimen bays · ${indexData.counts.open} open bays · 5 Victorian glasshouse wings`;
  renderList();
  renderCredits();
  setupReplay();
  const loading = viewer.loadIndex(indexData);
  if (!restoreBayFromHash()) selectDefaultBay();
  await loading;
  syncModeButtons(viewer.getMode());
  syncStrollButton(viewer.isStrolling());
  syncMoodButton(viewer.getMood());
  liveToggle.checked = true;
  activity.setLive(true);
}

init().catch((err) => {
  statsEl.textContent = `Could not load conservatory index: ${err.message}`;
});
