// Deterministic Victorian glasshouse architectural bay blueprint SVG generator
// for Glasshouse: The Botanical Conservatory (6m x 6m, H <= 8.5m).
import { existsSync, mkdirSync, readdirSync, readFileSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { isMainModule } from './desk-check/lib/common.mjs';

const ROOT = fileURLToPath(new URL('..', import.meta.url));

const TIER_COLORS = {
  starter: { stroke: '#1f5a44', fill: '#e1efe7', accent: '#9e6b2b', badge: '#1f5a44' },
  standard: { stroke: '#2c5b63', fill: '#e2eef0', accent: '#a86724', badge: '#2c5b63' },
  showcase: { stroke: '#6c4220', fill: '#f3eadb', accent: '#1f5a44', badge: '#7c4c24' },
};

function esc(s) {
  return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}

function botanicalMotif(item, pal) {
  const fam = item.spec?.family ?? '';
  const st = pal.stroke;
  const ac = pal.accent;

  if (fam === 'tropical-palm') {
    return `
      <path d="M120,142 C120,118 119,104 120,88" fill="none" stroke="${ac}" stroke-width="2.1"/>
      <path d="M120,90 C108,74 90,74 79,86" fill="none" stroke="${st}" stroke-width="1.5"/>
      <path d="M120,90 C132,74 150,74 161,86" fill="none" stroke="${st}" stroke-width="1.5"/>
      <path d="M120,88 C105,66 94,60 88,68" fill="none" stroke="${st}" stroke-width="1.25"/>
      <path d="M120,88 C135,66 146,60 152,68" fill="none" stroke="${st}" stroke-width="1.25"/>
      <path d="M120,88 C116,66 124,66 120,58" fill="none" stroke="${st}" stroke-width="1.2"/>
      <path d="M105,142 L109,124 H131 L135,142 Z" fill="${pal.fill}" stroke="${st}" stroke-width="1.2"/>`;
  }

  if (fam === 'fern-alcove' || fam === 'tree-fern-grotto') {
    return `
      <path d="M120,142 Q120,114 120,104" fill="none" stroke="${ac}" stroke-width="2"/>
      <path d="M120,108 Q96,92 84,114" fill="none" stroke="${st}" stroke-width="1.35"/>
      <path d="M120,108 Q144,92 156,114" fill="none" stroke="${st}" stroke-width="1.35"/>
      <path d="M120,106 Q102,80 90,88" fill="none" stroke="${st}" stroke-width="1.2"/>
      <path d="M120,106 Q138,80 150,88" fill="none" stroke="${st}" stroke-width="1.2"/>
      <path d="M98,142 Q108,128 120,132 Q132,128 142,142 Z" fill="${st}" fill-opacity="0.22" stroke="${st}" stroke-width="1"/>`;
  }

  if (fam === 'wardian-terrarium') {
    return `
      <rect x="94" y="122" width="52" height="20" fill="${pal.fill}" stroke="${ac}" stroke-width="1.2"/>
      <path d="M96,122 V92 L120,74 L144,92 V122 Z" fill="#fffdf8" fill-opacity="0.72" stroke="${st}" stroke-width="1.3"/>
      <line x1="120" y1="74" x2="120" y2="122" stroke="${st}" stroke-width="0.9" opacity="0.7"/>
      <path d="M120,120 C114,106 106,100 104,94" fill="none" stroke="${st}" stroke-width="1.2"/>
      <path d="M120,120 C128,104 134,98 136,92" fill="none" stroke="${st}" stroke-width="1.2"/>
      <circle cx="105" cy="94" r="2.8" fill="${ac}"/>
      <circle cx="135" cy="92" r="2.8" fill="${ac}"/>`;
  }

  if (fam === 'water-basin') {
    return `
      <rect x="86" y="122" width="68" height="20" rx="2" fill="${pal.fill}" stroke="${st}" stroke-width="1.3"/>
      <ellipse cx="120" cy="122" rx="32" ry="6" fill="#cde0dc" stroke="${st}" stroke-width="1.1"/>
      <ellipse cx="106" cy="122" rx="10" ry="3" fill="${st}" fill-opacity="0.32" stroke="${st}" stroke-width="0.9"/>
      <ellipse cx="134" cy="122" rx="10" ry="3" fill="${st}" fill-opacity="0.32" stroke="${st}" stroke-width="0.9"/>
      <path d="M120,120 C115,110 117,104 120,101 C123,104 125,110 120,120 Z" fill="${ac}" fill-opacity="0.75"/>`;
  }

  if (fam === 'desert-rockery' || fam === 'mediterranean-court') {
    return `
      <path d="M84,142 L96,126 L112,132 L128,122 L146,130 L156,142 Z" fill="${pal.fill}" stroke="${st}" stroke-width="1.15"/>
      <path d="M116,128 V82 A4,4 0 0 1 124,82 V128" fill="${st}" fill-opacity="0.22" stroke="${st}" stroke-width="1.2"/>
      <path d="M116,104 H107 V92 A3,3 0 0 1 113,92 V100" fill="none" stroke="${st}" stroke-width="1.2"/>
      <path d="M124,98 H133 V87 A3,3 0 0 0 127,87 V94" fill="none" stroke="${st}" stroke-width="1.2"/>
      <path d="M98,132 L90,118 M98,132 L96,115 M98,132 L105,119" stroke="${ac}" stroke-width="1.2"/>`;
  }

  if (fam === 'bonsai-basin') {
    return `
      <rect x="108" y="126" width="24" height="16" fill="${pal.fill}" stroke="${st}" stroke-width="1.2"/>
      <path d="M94,126 H146 L142,118 H98 Z" fill="${ac}" fill-opacity="0.24" stroke="${ac}" stroke-width="1.2"/>
      <path d="M118,118 C116,104 128,100 124,86 C121,79 110,80 104,84" fill="none" stroke="${ac}" stroke-width="2.1"/>
      <ellipse cx="104" cy="83" rx="14" ry="5.5" fill="${st}" fill-opacity="0.34" stroke="${st}" stroke-width="1.1"/>
      <ellipse cx="131" cy="91" rx="12" ry="5" fill="${st}" fill-opacity="0.34" stroke="${st}" stroke-width="1.1"/>
      <ellipse cx="122" cy="75" rx="11" ry="4.5" fill="${st}" fill-opacity="0.34" stroke="${st}" stroke-width="1.1"/>`;
  }

  // Hanging arbour / trellis arch default
  return `
    <path d="M90,142 V92 A30,26 0 0 1 150,92 V142" fill="none" stroke="${st}" stroke-width="1.5"/>
    <path d="M96,142 V94 A24,20 0 0 1 144,94 V142" fill="none" stroke="${ac}" stroke-width="1" stroke-dasharray="2.5 2"/>
    <line x1="108" y1="78" x2="108" y2="96" stroke="${ac}" stroke-width="1"/>
    <line x1="120" y1="74" x2="120" y2="94" stroke="${ac}" stroke-width="1"/>
    <line x1="132" y1="78" x2="132" y2="96" stroke="${ac}" stroke-width="1"/>
    <path d="M104,96 Q108,108 112,96 Z" fill="${st}" fill-opacity="0.35" stroke="${st}" stroke-width="1"/>
    <path d="M116,94 Q120,108 124,94 Z" fill="${st}" fill-opacity="0.35" stroke="${st}" stroke-width="1"/>
    <path d="M128,96 Q132,108 136,96 Z" fill="${st}" fill-opacity="0.35" stroke="${st}" stroke-width="1"/>`;
}

function renderSvg(item, built = false) {
  const tier = item.spec?.tier ?? 'starter';
  const wing = item.spec?.wing ?? item.detail?.wing ?? 'Conservatory';
  const pal = TIER_COLORS[tier] ?? TIER_COLORS.starter;
  const shortTitle = item.title.length > 23 ? `${item.title.slice(0, 22)}…` : item.title;
  const motif = botanicalMotif(item, pal);
  const baseY = 144;

  return `<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 240 180" width="240" height="180">
  <defs>
    <clipPath id="hdr"><rect x="10" y="6" width="162" height="22"/></clipPath>
    <pattern id="grid" width="12" height="12" patternUnits="userSpaceOnUse">
      <path d="M 12 0 L 0 0 0 12" fill="none" stroke="#e2dccb" stroke-width="0.6"/>
    </pattern>
  </defs>
  <rect width="240" height="180" rx="8" fill="#f6f3ea" stroke="#d5cebd" stroke-width="1"/>
  <rect x="12" y="34" width="216" height="118" rx="4" fill="url(#grid)"/>

  <g clip-path="url(#hdr)">
    <text x="12" y="21" font-family="ui-sans-serif,system-ui,sans-serif" font-size="8.6" font-weight="600" fill="#1e241f">${esc(item.item_id.toUpperCase())} ${esc(shortTitle)}</text>
  </g>
  <rect x="176" y="9" width="54" height="16" rx="8" fill="${pal.badge}"/>
  <text x="203" y="20" text-anchor="middle" font-family="ui-sans-serif,system-ui,sans-serif" font-size="7.5" font-weight="600" fill="#ffffff">${esc(tier.toUpperCase())}</text>
  <line x1="12" y1="30" x2="228" y2="30" stroke="#ddd6c4" stroke-width="1"/>

  <!-- Victorian iron-and-glass arched conservatory bay envelope (6m x 6m, H <= 8.5m) -->
  <path d="M62,${baseY} V82 A58,36 0 0 1 178,82 V${baseY} Z" fill="${pal.fill}" fill-opacity="0.46" stroke="${pal.stroke}" stroke-width="1.35"/>
  <path d="M74,${baseY} V84 A46,28 0 0 1 166,84 V${baseY}" fill="none" stroke="${pal.stroke}" stroke-opacity="0.45" stroke-width="0.9" stroke-dasharray="3 2"/>

  <!-- Glasshouse iron glazing mullions -->
  <g stroke="${pal.stroke}" stroke-opacity="0.28" stroke-width="0.8">
    <line x1="120" y1="46" x2="120" y2="${baseY}"/>
    <line x1="90" y1="56" x2="90" y2="${baseY}"/>
    <line x1="150" y1="56" x2="150" y2="${baseY}"/>
    <line x1="62" y1="84" x2="178" y2="84"/>
  </g>

  <!-- Botanical specimen silhouette -->
  ${motif}

  <!-- Cast-iron planting curb & datum floor -->
  <rect x="66" y="${baseY - 4}" width="108" height="4" fill="${pal.stroke}" fill-opacity="0.7"/>
  <line x1="18" y1="${baseY}" x2="222" y2="${baseY}" stroke="#6c695d" stroke-width="1.4"/>
  <text x="56" y="54" text-anchor="end" font-family="ui-monospace,monospace" font-size="6.8" fill="#52564d">H≤8.5m</text>
  <text x="56" y="142" text-anchor="end" font-family="ui-monospace,monospace" font-size="6.8" fill="#52564d">Z=0.0m</text>
  <text x="220" y="45" text-anchor="end" font-family="ui-monospace,monospace" font-size="6.8" fill="#52564d">6m × 6m</text>

  <!-- Footer -->
  <text x="12" y="168" font-family="ui-monospace,monospace" font-size="7.4" fill="#4f544a">${esc(wing.toUpperCase())} · 6m × 6m</text>
  <text x="228" y="168" text-anchor="end" font-family="ui-monospace,monospace" font-size="7.5" font-weight="600" fill="${pal.badge}">${built ? 'BUILT' : 'OPEN'}</text>
</svg>
`;
}

function detectBuiltSet(root) {
  const built = new Set();
  const partsDir = join(root, 'parts');
  if (!existsSync(partsDir)) return built;
  for (const name of readdirSync(partsDir)) {
    if (/^b\d{3}$/.test(name) && existsSync(join(partsDir, name, 'part.gltf'))) {
      built.add(name);
    }
  }
  return built;
}

export function generateAllThumbs(root = ROOT, builtSet = null) {
  const resolvedBuilt = builtSet instanceof Set ? builtSet : detectBuiltSet(root);
  const itemsDir = join(root, 'desk/items');
  const thumbsDir = join(root, 'thumbs');
  mkdirSync(thumbsDir, { recursive: true });
  const files = readdirSync(itemsDir).filter((f) => /^b\d{3}\.json$/.test(f)).sort();
  for (const file of files) {
    const item = JSON.parse(readFileSync(join(itemsDir, file), 'utf8'));
    const isBuilt = resolvedBuilt.has(item.item_id);
    const svg = renderSvg(item, isBuilt);
    writeFileSync(join(thumbsDir, `slot-${item.item_id}.svg`), svg, 'utf8');
    if (isBuilt) {
      writeFileSync(join(thumbsDir, `${item.item_id}.svg`), svg, 'utf8');
    }
  }
  return files.length;
}

if (isMainModule(import.meta)) {
  const n = generateAllThumbs(ROOT);
  console.log(`Generated ${n} botanical conservatory bay SVG thumbnails in thumbs/`);
}
