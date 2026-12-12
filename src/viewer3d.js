// Bespoke walkable Victorian iron-and-glass Crystal Palace conservatory viewer in Three.js.
// Features arched wrought-iron nave ribs, translucent glazed skylight vaults, central Octagonal Palm
// Rotunda dome with reflecting fountain, herringbone limestone promenade, 30 symmetrical 6m x 6m
// botanical specimen bays, Golden Sun / Mist & Dusk atmospheres, and WASD + Auto-Stroll walking.
import { buildScenery } from './scenery.js';
import * as THREE from '../vendor/three.mjs';
import {
  detectTextureBudget,
  disposeObject3D,
  estimateObjectMemoryBytes,
  loadPartModel,
} from './gltf-loader.js';
import { bayPlacement, CONSERVATORY, frameBay, wingAtZ } from './conservatory-layout.js';

export const VIEWER_BUDGETS = Object.freeze({
  MOBILE_MAX_PIXEL_RATIO: 1.5,
  DESKTOP_MAX_PIXEL_RATIO: 2,
  MOBILE_MAX_ANISOTROPY: 2,
  DESKTOP_MAX_ANISOTROPY: 8,
  MOBILE_SHADOW_MAP_SIZE: 1024,
  DESKTOP_SHADOW_MAP_SIZE: 2048,
  MOBILE_MAX_LOADED_BAYS: 8,
  DESKTOP_MAX_LOADED_BAYS: 30,
  MOBILE_MAX_MEMORY_BYTES: 128 * 1024 * 1024,
  DESKTOP_MAX_MEMORY_BYTES: 512 * 1024 * 1024,
  DEFAULT_BAY_ESTIMATE_BYTES: 12 * 1024 * 1024,
});

export function getViewerBudget(env = globalThis, hardwareMaxAnisotropy = 4) {
  const texBudget = detectTextureBudget(env);
  const hwAniso = Number.isFinite(hardwareMaxAnisotropy) && hardwareMaxAnisotropy >= 1
    ? hardwareMaxAnisotropy
    : 1;
  return {
    isMobile: texBudget.isMobile,
    isLowEndMobile: texBudget.isLowEndMobile,
    maxPixelRatio: texBudget.isMobile
      ? VIEWER_BUDGETS.MOBILE_MAX_PIXEL_RATIO
      : VIEWER_BUDGETS.DESKTOP_MAX_PIXEL_RATIO,
    maxAnisotropy: texBudget.isMobile
      ? Math.min(VIEWER_BUDGETS.MOBILE_MAX_ANISOTROPY, hwAniso)
      : Math.min(VIEWER_BUDGETS.DESKTOP_MAX_ANISOTROPY, hwAniso),
    shadowMapSize: texBudget.isMobile
      ? VIEWER_BUDGETS.MOBILE_SHADOW_MAP_SIZE
      : VIEWER_BUDGETS.DESKTOP_SHADOW_MAP_SIZE,
    maxTextureSize: texBudget.maxTextureSize,
    maxLoadedBays: texBudget.isMobile
      ? VIEWER_BUDGETS.MOBILE_MAX_LOADED_BAYS
      : VIEWER_BUDGETS.DESKTOP_MAX_LOADED_BAYS,
    maxMemoryBytes: texBudget.isMobile
      ? VIEWER_BUDGETS.MOBILE_MAX_MEMORY_BYTES
      : VIEWER_BUDGETS.DESKTOP_MAX_MEMORY_BYTES,
  };
}

export function selectNearestBaysWithinBudget({
  candidates,
  cameraPos = { x: 0, z: 56 },
  selectedId = null,
  visibleIds = null,
  loadedBytesMap = null,
  maxLoadedBays = VIEWER_BUDGETS.MOBILE_MAX_LOADED_BAYS,
  maxMemoryBytes = VIEWER_BUDGETS.MOBILE_MAX_MEMORY_BYTES,
  defaultBayBytes = VIEWER_BUDGETS.DEFAULT_BAY_ESTIMATE_BYTES,
}) {
  const filtered = [];
  for (const c of candidates) {
    if (visibleIds && !visibleIds.has(c.id)) continue;
    const dx = c.x - cameraPos.x;
    const dz = c.z - cameraPos.z;
    const distSq = dx * dx + dz * dz;
    const bytes = loadedBytesMap?.get(c.id) ?? c.estimatedBytes ?? defaultBayBytes;
    filtered.push({ id: c.id, distSq, bytes, isSelected: c.id === selectedId });
  }

  filtered.sort((a, b) => {
    if (a.isSelected !== b.isSelected) return a.isSelected ? -1 : 1;
    return a.distSq - b.distSq;
  });

  const keepIds = new Set();
  const orderedIds = [];
  let estimatedTotalBytes = 0;

  for (const entry of filtered) {
    if (keepIds.size >= maxLoadedBays) break;
    if (estimatedTotalBytes + entry.bytes > maxMemoryBytes) continue;
    keepIds.add(entry.id);
    orderedIds.push(entry.id);
    estimatedTotalBytes += entry.bytes;
  }

  return { keepIds, orderedIds, estimatedTotalBytes };
}

export { disposeObject3D };

const TIER_COLORS = {
  starter: 0x2c7a5b,
  standard: 0x3b7b86,
  showcase: 0xb07634,
};

function createHerringboneFloorTexture() {
  const size = 512;
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d');
  ctx.fillStyle = '#cfc7b6';
  ctx.fillRect(0, 0, size, size);

  const brickW = 64;
  const brickH = 32;
  const palette = ['#ddd5c4', '#d5ccb8', '#e2dbc9', '#cbc2ae', '#d9d1be'];

  for (let row = -2; row < 20; row++) {
    for (let col = -2; col < 20; col++) {
      const x = col * brickH;
      const y = row * brickH;
      const horiz = (row + col) % 2 === 0;
      const idx = Math.abs(row * 7 + col * 13) % palette.length;
      ctx.fillStyle = palette[idx];
      ctx.strokeStyle = '#9c9484';
      ctx.lineWidth = 2;
      if (horiz) {
        ctx.fillRect(x + 1, y + 1, brickW - 2, brickH - 2);
        ctx.strokeRect(x + 1, y + 1, brickW - 2, brickH - 2);
      } else {
        ctx.fillRect(x + 1, y + 1, brickH - 2, brickW - 2);
        ctx.strokeRect(x + 1, y + 1, brickH - 2, brickW - 2);
      }
    }
  }

  // Subtle mineral speckles for limestone realism
  for (let i = 0; i < 1600; i++) {
    const sx = (i * 97) % size;
    const sy = (i * 193) % size;
    ctx.fillStyle = i % 3 === 0 ? 'rgba(92,84,70,0.09)' : 'rgba(255,252,244,0.12)';
    ctx.fillRect(sx, sy, 2, 2);
  }

  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(9, 28);
  return tex;
}

function createGlazingTexture() {
  const size = 256;
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d');

  const grad = ctx.createLinearGradient(0, 0, size, size);
  grad.addColorStop(0, 'rgba(230, 244, 240, 0.36)');
  grad.addColorStop(0.5, 'rgba(246, 252, 248, 0.18)');
  grad.addColorStop(1, 'rgba(216, 236, 232, 0.32)');
  ctx.fillStyle = grad;
  ctx.fillRect(0, 0, size, size);

  // Fine Victorian glazing muntin bars
  ctx.strokeStyle = 'rgba(30, 46, 40, 0.58)';
  ctx.lineWidth = 3;
  for (let x = 0; x <= size; x += 64) {
    ctx.beginPath();
    ctx.moveTo(x, 0);
    ctx.lineTo(x, size);
    ctx.stroke();
  }
  ctx.lineWidth = 2;
  for (let y = 0; y <= size; y += 64) {
    ctx.beginPath();
    ctx.moveTo(0, y);
    ctx.lineTo(size, y);
    ctx.stroke();
  }

  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(6, 10);
  return tex;
}

function createSoilTexture() {
  const size = 256;
  const canvas = document.createElement('canvas');
  canvas.width = size;
  canvas.height = size;
  const ctx = canvas.getContext('2d');
  ctx.fillStyle = '#33291f';
  ctx.fillRect(0, 0, size, size);
  for (let i = 0; i < 2400; i++) {
    const x = (i * 73) % size;
    const y = (i * 151) % size;
    const r = 1 + (i % 3);
    ctx.fillStyle = i % 5 === 0 ? '#273524' : i % 2 === 0 ? '#423528' : '#241c15';
    ctx.fillRect(x, y, r, r);
  }
  const tex = new THREE.CanvasTexture(canvas);
  tex.colorSpace = THREE.SRGBColorSpace;
  tex.wrapS = THREE.RepeatWrapping;
  tex.wrapT = THREE.RepeatWrapping;
  tex.repeat.set(2, 2);
  return tex;
}

// The view up into the opaque lantern cap ends in a backlit botanical rose window.
function lanternGlazing() {
  const c = document.createElement('canvas');
  c.width = c.height = 512;
  const ctx = c.getContext('2d');
  ctx.translate(256, 256);
  ctx.strokeStyle = '#213938';
  ctx.lineWidth = 5;
  function disk(r, color) {
    ctx.beginPath();
    ctx.arc(0, 0, r, 0, Math.PI * 2);
    ctx.fillStyle = color;
    ctx.fill();
    ctx.stroke();
  }
  disk(256, '#c9994d');
  disk(237, '#77bbb9');
  for (let i = 0; i < 16; i++) {
    ctx.rotate(Math.PI / 8);
    ctx.beginPath();
    ctx.moveTo(51, 0);
    ctx.bezierCurveTo(115, -18, 149, -58, 235, 0);
    ctx.bezierCurveTo(149, 58, 115, 18, 51, 0);
    ctx.fillStyle = i % 2 ? '#f1c672' : '#fff2c1';
    ctx.fill();
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(50, 0);
    ctx.lineTo(179, 0);
    ctx.stroke();
    ctx.beginPath();
    ctx.arc(201, 0, 9, 0, Math.PI * 2);
    ctx.fillStyle = '#9d452a';
    ctx.fill();
    ctx.stroke();
  }
  disk(61, '#d3a653');
  disk(42, '#22585b');
  disk(23, '#fff5d4');
  const map = new THREE.CanvasTexture(c);
  map.colorSpace = THREE.SRGBColorSpace;
  return new THREE.MeshBasicMaterial({ map, toneMapped: false });
}

function createConservatoryEnvironment(renderer, mood) {
  const pmrem = new THREE.PMREMGenerator(renderer);
  pmrem.compileEquirectangularShader();

  const envScene = new THREE.Scene();
  const isSun = mood === 'sun';
  envScene.background = new THREE.Color(isSun ? 0xcce0d8 : 0x111c26);

  // Sky zenith
  const skyDome = new THREE.Mesh(
    new THREE.SphereGeometry(48, 24, 16),
    new THREE.MeshBasicMaterial({ color: isSun ? 0xd8ece4 : 0x162432, side: THREE.BackSide }),
  );
  envScene.add(skyDome);

  // Warm sun patch or twilight moon patch overhead
  const sunPatch = new THREE.Mesh(
    new THREE.SphereGeometry(7, 16, 12),
    new THREE.MeshBasicMaterial({ color: isSun ? 0xfff4d6 : 0x6c94c2 }),
  );
  sunPatch.position.set(isSun ? 22 : -18, 28, isSun ? 14 : -20);
  envScene.add(sunPatch);

  // Botanical foliage & stone bounce below horizon
  const floorBounce = new THREE.Mesh(
    new THREE.PlaneGeometry(80, 80),
    new THREE.MeshBasicMaterial({ color: isSun ? 0x4c5844 : 0x1d251f }),
  );
  floorBounce.position.set(0, -14, 0);
  floorBounce.rotation.x = -Math.PI / 2;
  envScene.add(floorBounce);

  // Warm lantern glow strip for dusk reflections
  if (!isSun) {
    const glowMat = new THREE.MeshBasicMaterial({ color: 0xffb35c });
    for (const sx of [-18, 18]) {
      const strip = new THREE.Mesh(new THREE.PlaneGeometry(60, 2.2), glowMat);
      strip.position.set(sx, 2, 0);
      strip.rotation.y = sx < 0 ? Math.PI / 2 : -Math.PI / 2;
      envScene.add(strip);
    }
  }

  const rt = pmrem.fromScene(envScene, 0.04);
  pmrem.dispose();
  envScene.traverse((obj) => {
    if (obj.isMesh) {
      obj.geometry?.dispose();
      obj.material?.dispose();
    }
  });
  return rt;
}

function buildArchedNaveRib(halfW, wallH, crownH, ironMat) {
  const group = new THREE.Group();
  const archH = crownH - wallH;

  // Vertical side pilasters
  const colGeo = new THREE.BoxGeometry(0.24, wallH, 0.28);
  for (const sx of [-1, 1]) {
    const col = new THREE.Mesh(colGeo, ironMat);
    col.position.set(sx * halfW, wallH * 0.5, 0);
    col.castShadow = true;
    col.receiveShadow = true;
    group.add(col);

    // Decorative cast-iron knee bracket spandrel
    const brace = new THREE.Mesh(new THREE.BoxGeometry(0.14, 1.8, 0.16), ironMat);
    brace.position.set(sx * (halfW - 0.65), wallH - 0.65, 0);
    brace.rotation.z = sx * 0.72;
    group.add(brace);
  }

  // Sweeping arched iron roof rib (elliptical torus segment)
  const archGeo = new THREE.TorusGeometry(halfW, 0.14, 8, 32, Math.PI);
  const arch = new THREE.Mesh(archGeo, ironMat);
  arch.position.set(0, wallH, 0);
  arch.scale.set(1, archH / halfW, 1);
  arch.castShadow = true;
  group.add(arch);

  // Inner slender chord rib for Victorian truss elegance
  const innerArch = new THREE.Mesh(new THREE.TorusGeometry(halfW - 0.45, 0.07, 6, 28, Math.PI), ironMat);
  innerArch.position.set(0, wallH, 0);
  innerArch.scale.set(1, (archH - 0.4) / (halfW - 0.45), 1);
  group.add(innerArch);

  return group;
}

function buildEndFacade(zPos, halfW, wallH, crownH, ironMat, glassMat) {
  const group = new THREE.Group();
  const archH = crownH - wallH;

  // Framing arch rib
  group.add(buildArchedNaveRib(halfW, wallH, crownH, ironMat));

  // Vertical mullions flanking central doorway
  const mullionXs = [-8.6, -6.0, -3.4, 3.4, 6.0, 8.6];
  for (const mx of mullionXs) {
    const ratio = Math.min(0.99, Math.abs(mx) / halfW);
    const topY = wallH + archH * Math.sqrt(Math.max(0, 1 - ratio * ratio));
    const m = new THREE.Mesh(new THREE.BoxGeometry(0.14, topY, 0.16), ironMat);
    m.position.set(mx, topY * 0.5, 0);
    group.add(m);
  }

  // Grand arched entry transom at Y = 5.4 m
  const transom = new THREE.Mesh(new THREE.BoxGeometry(halfW * 2, 0.22, 0.24), ironMat);
  transom.position.set(0, 5.4, 0);
  group.add(transom);

  // Rose-window fanlight spokes above entry
  const spokeMat = ironMat;
  for (let i = 1; i <= 7; i++) {
    const a = (i / 8) * Math.PI;
    const len = 5.2;
    const spoke = new THREE.Mesh(new THREE.BoxGeometry(0.08, len, 0.1), spokeMat);
    spoke.position.set(Math.cos(a) * len * 0.5, wallH + Math.sin(a) * len * 0.36, 0);
    spoke.rotation.z = a - Math.PI / 2;
    group.add(spoke);
  }

  // Semi-transparent glass fanlight wall
  const glassWall = new THREE.Mesh(new THREE.PlaneGeometry(halfW * 2, wallH + archH * 0.72), glassMat);
  glassWall.position.set(0, (wallH + archH * 0.72) * 0.5, 0);
  group.add(glassWall);

  group.position.set(0, 0, zPos);
  return group;
}

function buildConservatoryShell(scene, materials) {
  const { ironMat, stoneMat, darkStoneMat, floorMat, glassMat, waterMat, brassMat, lampGlassMat } = materials;
  const shell = new THREE.Group();
  shell.name = 'victorian-conservatory-shell';
  shell.add(buildScenery());

  const halfW = CONSERVATORY.naveHalfWidth;
  const wallH = CONSERVATORY.naveWallHeight;
  const crownH = CONSERVATORY.naveVaultCrown;
  const halfLen = CONSERVATORY.naveHalfLength;
  const rotR = CONSERVATORY.rotundaRadius;
  const drumH = CONSERVATORY.rotundaDrumHeight;
  const domeCrown = CONSERVATORY.rotundaDomeCrown;

  // 1. Main herringbone travertine floor slab
  const naveFloor = new THREE.Mesh(new THREE.BoxGeometry(halfW * 2 + 1.2, 0.32, halfLen * 2 + 2), floorMat);
  naveFloor.position.set(0, -0.16, 0);
  naveFloor.receiveShadow = true;
  shell.add(naveFloor);

  // Octagonal Rotunda limestone floor platform
  const rotFloor = new THREE.Mesh(new THREE.CylinderGeometry(rotR + 0.6, rotR + 0.9, 0.34, 8), floorMat);
  rotFloor.position.set(0, -0.15, 0);
  rotFloor.rotation.y = Math.PI / 8;
  rotFloor.receiveShadow = true;
  shell.add(rotFloor);

  // Decorative dark-iron floor drainage grates lining the central herringbone aisle
  const grateMat = new THREE.MeshStandardMaterial({ color: 0x262d2a, metalness: 0.78, roughness: 0.42 });
  for (const sx of [-3.65, 3.65]) {
    for (const segZ of [39.5, -39.5]) {
      const grate = new THREE.Mesh(new THREE.BoxGeometry(0.32, 0.03, 47.0), grateMat);
      grate.position.set(sx, 0.015, segZ);
      grate.receiveShadow = true;
      shell.add(grate);
    }
  }

  // Low limestone base plinth walls along outer nave perimeter
  for (const sx of [-1, 1]) {
    for (const segZ of [39.8, -39.8]) {
      const curb = new THREE.Mesh(new THREE.BoxGeometry(0.5, 0.95, 48.4), stoneMat);
      curb.position.set(sx * halfW, 0.475, segZ);
      curb.castShadow = true;
      curb.receiveShadow = true;
      shell.add(curb);
    }
  }

  // 2. South & North Nave Structural Arched Iron Ribs (every 3.8 m)
  const ribZCoords = [];
  for (let z = 16.4; z <= halfLen - 0.5; z += 3.8) {
    ribZCoords.push(z, -z);
  }
  for (const rz of ribZCoords) {
    const rib = buildArchedNaveRib(halfW, wallH, crownH, ironMat);
    rib.position.z = rz;
    shell.add(rib);
  }

  // Longitudinal iron purlins & ridge ventilator running down both naves
  const archH = crownH - wallH;
  const purlinAngles = [0.22, 0.45, 0.72, 1.0, 1.28, 1.57, 1.86, 2.14, 2.42, 2.69, 2.92];
  const naveSegLen = halfLen - 15.8;
  for (const segSign of [1, -1]) {
    const segCenterZ = segSign * (15.8 + naveSegLen * 0.5);
    for (const a of purlinAngles) {
      const px = Math.cos(a) * halfW;
      const py = wallH + Math.sin(a) * archH;
      const purlin = new THREE.Mesh(new THREE.BoxGeometry(0.11, 0.12, naveSegLen), ironMat);
      purlin.position.set(px, py, segCenterZ);
      shell.add(purlin);
    }
    // Side wall transoms
    for (const sx of [-1, 1]) {
      for (const ty of [3.4, 6.2, wallH]) {
        const bar = new THREE.Mesh(new THREE.BoxGeometry(0.16, 0.16, naveSegLen), ironMat);
        bar.position.set(sx * halfW, ty, segCenterZ);
        shell.add(bar);
      }
      // Side glazing wall
      const sideGlass = new THREE.Mesh(new THREE.PlaneGeometry(naveSegLen, wallH - 0.9), glassMat);
      sideGlass.position.set(sx * (halfW + 0.04), 0.9 + (wallH - 0.9) * 0.5, segCenterZ);
      sideGlass.rotation.y = sx > 0 ? -Math.PI / 2 : Math.PI / 2;
      shell.add(sideGlass);
    }
    // Barrel vault glazed skylight roof
    const vaultGeo = new THREE.CylinderGeometry(halfW, halfW, naveSegLen, 24, 1, true, -Math.PI * 0.5, Math.PI);
    const vault = new THREE.Mesh(vaultGeo, glassMat);
    vault.position.set(0, wallH, segCenterZ);
    vault.rotation.z = Math.PI / 2;
    vault.rotation.y = Math.PI / 2;
    vault.scale.set(1, 1, archH / halfW);
    shell.add(vault);

    // Raised ridge lantern monitor along the nave crown
    const ridgeBar = new THREE.Mesh(new THREE.BoxGeometry(1.8, 0.16, naveSegLen), ironMat);
    ridgeBar.position.set(0, crownH + 0.85, segCenterZ);
    shell.add(ridgeBar);
  }

  // South Entrance Portico & North Glazed Apse
  shell.add(buildEndFacade(halfLen, halfW, wallH, crownH, ironMat, glassMat));
  shell.add(buildEndFacade(-halfLen, halfW, wallH, crownH, ironMat, glassMat));

  // 3. Central Octagonal Palm Rotunda Dome at (0, 0, 0)
  const rotGroup = new THREE.Group();
  const sides = 8;
  for (let i = 0; i < sides; i++) {
    const a = (i / sides) * Math.PI * 2 + Math.PI / 8;
    const cx = Math.cos(a) * rotR;
    const cz = Math.sin(a) * rotR;

    // Monumental paired iron drum column
    const col = new THREE.Mesh(new THREE.CylinderGeometry(0.24, 0.30, drumH, 10), ironMat);
    col.position.set(cx, drumH * 0.5, cz);
    col.castShadow = true;
    rotGroup.add(col);

    // Fluted limestone column plinth
    const plinth = new THREE.Mesh(new THREE.CylinderGeometry(0.42, 0.48, 1.1, 8), stoneMat);
    plinth.position.set(cx, 0.55, cz);
    rotGroup.add(plinth);
  }

  // Glazed side arcs between the columns. Leave the two entrances open.
  for (const start of [Math.PI / 8, Math.PI * 9 / 8]) {
    const drumGlass = new THREE.Mesh(
      new THREE.CylinderGeometry(rotR, rotR, drumH, 24, 1, true, start, Math.PI * 0.75),
      glassMat,
    );
    drumGlass.position.y = drumH / 2;
    rotGroup.add(drumGlass);
  }

  // Concentric iron drum rings + upper Victorian catwalk gallery at Y = 8.9 m
  for (const ry of [8.9, drumH]) {
    const ring = new THREE.Mesh(new THREE.TorusGeometry(rotR, 0.22, 8, 32), ironMat);
    ring.rotation.x = Math.PI / 2;
    ring.position.y = ry;
    rotGroup.add(ring);
  }
  const galleryRing = new THREE.Mesh(new THREE.RingGeometry(rotR - 1.35, rotR - 0.1, 32), ironMat);
  galleryRing.rotation.x = -Math.PI / 2;
  galleryRing.position.y = 8.88;
  rotGroup.add(galleryRing);
  const galleryRail = new THREE.Mesh(new THREE.TorusGeometry(rotR - 1.25, 0.06, 6, 32), ironMat);
  galleryRail.rotation.x = Math.PI / 2;
  galleryRail.position.y = 9.95;
  rotGroup.add(galleryRail);

  // 16 Sweeping meridian dome ribs curving from drum to lantern oculus
  const domeH = domeCrown - drumH;
  for (let i = 0; i < 16; i++) {
    const theta = (i / 16) * Math.PI * 2;
    const ribArc = new THREE.Mesh(new THREE.TorusGeometry(rotR, 0.14, 7, 24, Math.PI * 0.44), ironMat);
    ribArc.position.y = drumH;
    ribArc.rotation.y = theta;
    ribArc.scale.set(1, domeH / rotR, 1);
    ribArc.castShadow = i % 2 === 0;
    rotGroup.add(ribArc);
  }

  // Concentric dome purlin rings
  for (const frac of [0.28, 0.56, 0.82]) {
    const ang = frac * Math.PI * 0.44;
    const r = Math.cos(ang) * rotR;
    const y = drumH + Math.sin(ang) * domeH;
    const purlin = new THREE.Mesh(new THREE.TorusGeometry(r, 0.09, 6, 32), ironMat);
    purlin.rotation.x = Math.PI / 2;
    purlin.position.y = y;
    rotGroup.add(purlin);
  }

  // Translucent glazed hemisphere dome
  const domeGlass = new THREE.Mesh(
    new THREE.SphereGeometry(rotR - 0.05, 24, 14, 0, Math.PI * 2, 0, Math.PI * 0.46),
    glassMat,
  );
  domeGlass.position.y = drumH;
  domeGlass.scale.set(1, domeH / rotR, 1);
  rotGroup.add(domeGlass);

  // Crowned Victorian Octagonal Cupola Lantern + turned bronze finial
  const cupolaR = 3.4;
  const cupolaH = CONSERVATORY.rotundaCupolaCrown - domeCrown;
  const cupolaRing = new THREE.Mesh(new THREE.TorusGeometry(cupolaR, 0.16, 8, 16), ironMat);
  cupolaRing.rotation.x = Math.PI / 2;
  cupolaRing.position.y = domeCrown - 0.3;
  rotGroup.add(cupolaRing);
  const roseWindow = new THREE.Mesh(new THREE.RingGeometry(0, cupolaR, 64), lanternGlazing());
  roseWindow.rotation.x = Math.PI / 2;
  roseWindow.position.y = domeCrown - 0.32;
  rotGroup.add(roseWindow);

  for (let i = 0; i < 8; i++) {
    const a = (i / 8) * Math.PI * 2;
    const post = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.09, cupolaH * 0.65, 6), ironMat);
    post.position.set(Math.cos(a) * cupolaR, domeCrown + cupolaH * 0.3, Math.sin(a) * cupolaR);
    rotGroup.add(post);
  }
  const cupolaCap = new THREE.Mesh(new THREE.CylinderGeometry(0.25, cupolaR + 0.15, cupolaH * 0.45, 8), ironMat);
  cupolaCap.position.y = domeCrown + cupolaH * 0.82;
  rotGroup.add(cupolaCap);

  const finial = new THREE.Mesh(new THREE.CylinderGeometry(0.03, 0.09, 2.2, 8), brassMat);
  finial.position.y = CONSERVATORY.rotundaCupolaCrown + 0.9;
  rotGroup.add(finial);

  shell.add(rotGroup);

  // 4. Central Octagonal Carved Limestone Reflecting Fountain Basin at (0, 0, 0)
  const fountain = new THREE.Group();
  const outerCurb = new THREE.Mesh(new THREE.CylinderGeometry(4.35, 4.55, 0.62, 8), stoneMat);
  outerCurb.position.y = 0.31;
  outerCurb.castShadow = true;
  outerCurb.receiveShadow = true;
  fountain.add(outerCurb);

  const innerWell = new THREE.Mesh(new THREE.CylinderGeometry(3.82, 3.82, 0.56, 8), darkStoneMat);
  innerWell.position.y = 0.34;
  fountain.add(innerWell);

  const waterSurface = new THREE.Mesh(new THREE.CylinderGeometry(3.78, 3.78, 0.04, 16), waterMat);
  waterSurface.position.y = 0.58;
  waterSurface.receiveShadow = true;
  fountain.add(waterSurface);

  // Tiered Victorian bronze & limestone central fountain pedestal
  const stem = new THREE.Mesh(new THREE.CylinderGeometry(0.32, 0.52, 2.4, 12), stoneMat);
  stem.position.y = 1.25;
  stem.castShadow = true;
  fountain.add(stem);

  const lowerBowl = new THREE.Mesh(new THREE.CylinderGeometry(1.65, 0.55, 0.42, 16), brassMat);
  lowerBowl.position.y = 1.55;
  lowerBowl.castShadow = true;
  fountain.add(lowerBowl);

  const upperBowl = new THREE.Mesh(new THREE.CylinderGeometry(0.95, 0.32, 0.32, 14), brassMat);
  upperBowl.position.y = 2.45;
  upperBowl.castShadow = true;
  fountain.add(upperBowl);

  const spoutFinial = new THREE.Mesh(new THREE.SphereGeometry(0.22, 12, 10), brassMat);
  spoutFinial.position.y = 2.86;
  fountain.add(spoutFinial);

  // Subtle brass fountain water rings
  const rippleRing = new THREE.Mesh(
    new THREE.RingGeometry(1.75, 1.86, 32),
    new THREE.MeshBasicMaterial({ color: 0xdff2ec, transparent: true, opacity: 0.38, side: THREE.DoubleSide }),
  );
  rippleRing.rotation.x = -Math.PI / 2;
  rippleRing.position.y = 0.61;
  fountain.add(rippleRing);

  shell.add(fountain);

  // 5. Victorian Cast-Iron Promenade Lamp Standards
  const lampLights = [];
  const lampZPositions = [53.7, 38.5, 23.3, -23.3, -38.5, -53.7];
  const lampCoords = [];
  for (const lz of lampZPositions) {
    lampCoords.push([-3.85, lz], [3.85, lz]);
  }
  // Face the gaps between displays, leaving a clear sightline down every bay axis.
  for (const sx of [-1, 1]) for (const sz of [-1, 1]) lampCoords.push([sx * 7.6, sz * 3.15]);

  const postGeo = new THREE.CylinderGeometry(0.055, 0.11, 3.35, 8);
  const globeGeo = new THREE.SphereGeometry(0.24, 12, 10);
  const capGeo = new THREE.CylinderGeometry(0.04, 0.28, 0.16, 8);

  lampCoords.forEach(([lx, lz], idx) => {
    const post = new THREE.Mesh(postGeo, ironMat);
    post.position.set(lx, 1.675, lz);
    post.castShadow = false;
    shell.add(post);

    const globe = new THREE.Mesh(globeGeo, lampGlassMat);
    globe.position.set(lx, 3.52, lz);
    shell.add(globe);

    const cap = new THREE.Mesh(capGeo, ironMat);
    cap.position.set(lx, 3.76, lz);
    shell.add(cap);

    // Selective PointLights (balanced for desktop & mobile WebGL performance)
    if (idx % 4 === 0 || Math.abs(lz) < 8) {
      const pt = new THREE.PointLight(0xffb866, 0.0, 22, 1.6);
      pt.position.set(lx, 3.55, lz);
      shell.add(pt);
      lampLights.push(pt);
    }
  });

  // 6. Sunlit floating pollen / mist motes inside the central rotunda shaft (InstancedMesh)
  const moteCount = 80;
  const moteGeo = new THREE.SphereGeometry(0.045, 5, 5);
  const moteMat = new THREE.MeshBasicMaterial({ color: 0xfff5d6, transparent: true, opacity: 0.45 });
  const motes = new THREE.InstancedMesh(moteGeo, moteMat, moteCount);
  const moteSeeds = [];
  const dummy = new THREE.Object3D();
  for (let i = 0; i < moteCount; i++) {
    const a = (i * 2.39996) % (Math.PI * 2);
    const r = 1.5 + ((i * 7.3) % 12.5);
    const y = 2.0 + ((i * 1.9) % 14.0);
    const z = ((i % 3) - 1) * 18 + Math.sin(a) * r;
    const x = Math.cos(a) * Math.min(r, 8.5);
    moteSeeds.push({ x, y, z, phase: i * 0.7 });
    dummy.position.set(x, y, z);
    dummy.updateMatrix();
    motes.setMatrixAt(i, dummy.matrix);
  }
  shell.add(motes);

  scene.add(shell);
  return { shell, rippleRing, lampLights, motes, moteSeeds, moteMat };
}

function buildOpenBaySlot(item, place, materials) {
  const group = new THREE.Group();
  const half = CONSERVATORY.baySize * 0.5;
  const curbH = 0.24;
  const color = TIER_COLORS[item.tier] ?? 0x2c7a5b;

  // Grounded Victorian cast-iron & limestone planting curb (6m x 6m)
  const curbMat = materials.ironMat;
  const borderT = 0.14;
  const northSouthGeo = new THREE.BoxGeometry(CONSERVATORY.baySize + 0.12, curbH, borderT);
  const eastWestGeo = new THREE.BoxGeometry(borderT, curbH, CONSERVATORY.baySize + 0.12);

  for (const s of [-1, 1]) {
    const ns = new THREE.Mesh(northSouthGeo, curbMat);
    ns.position.set(0, curbH * 0.5, s * half);
    ns.receiveShadow = true;
    group.add(ns);

    const ew = new THREE.Mesh(eastWestGeo, curbMat);
    ew.position.set(s * half, curbH * 0.5, 0);
    ew.receiveShadow = true;
    group.add(ew);
  }

  // Dark humus planting soil bed inside the curb
  const soil = new THREE.Mesh(
    new THREE.PlaneGeometry(CONSERVATORY.baySize - 0.14, CONSERVATORY.baySize - 0.14),
    materials.soilMat,
  );
  soil.rotation.x = -Math.PI / 2;
  soil.position.y = 0.04;
  soil.receiveShadow = true;
  group.add(soil);

  // Corner brass finials on the planting curb
  const ballGeo = new THREE.SphereGeometry(0.11, 8, 6);
  for (const sx of [-1, 1]) {
    for (const sz of [-1, 1]) {
      const ball = new THREE.Mesh(ballGeo, materials.brassMat);
      ball.position.set(sx * half, curbH + 0.07, sz * half);
      group.add(ball);
    }
  }

  // Subtle arched canopy guide wireframe (6m x 6m, height preview up to 5.4m / 8.5m)
  const wireMat = new THREE.LineBasicMaterial({ color, transparent: true, opacity: 0.42 });
  const subtleMat = new THREE.LineBasicMaterial({ color, transparent: true, opacity: 0.18 });
  const guideH = item.tier === 'showcase' ? 7.2 : item.tier === 'standard' ? 5.6 : 4.2;

  const basePts = [
    new THREE.Vector3(-half, curbH + 0.03, -half),
    new THREE.Vector3(half, curbH + 0.03, -half),
    new THREE.Vector3(half, curbH + 0.03, half),
    new THREE.Vector3(-half, curbH + 0.03, half),
    new THREE.Vector3(-half, curbH + 0.03, -half),
  ];
  group.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(basePts), wireMat));

  // Two crossed Victorian glasshouse arch wireframe guides inside the open slot
  for (const rotY of [0, Math.PI / 2]) {
    const pts = [];
    const segs = 16;
    const springY = guideH * 0.58;
    const archR = guideH - springY;
    pts.push(new THREE.Vector3(-half * 0.88, curbH + 0.03, 0));
    pts.push(new THREE.Vector3(-half * 0.88, springY, 0));
    for (let i = 1; i <= segs; i++) {
      const a = Math.PI - (i / segs) * Math.PI;
      pts.push(new THREE.Vector3(Math.cos(a) * half * 0.88, springY + Math.sin(a) * archR, 0));
    }
    pts.push(new THREE.Vector3(half * 0.88, curbH + 0.03, 0));
    const line = new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts), subtleMat);
    line.rotation.y = rotY;
    group.add(line);
  }

  // Click hitbox invisible mesh for raycasting
  const hitMesh = new THREE.Mesh(
    new THREE.BoxGeometry(CONSERVATORY.baySize, 4.6, CONSERVATORY.baySize),
    new THREE.MeshBasicMaterial({ visible: false }),
  );
  hitMesh.position.y = 2.3;
  hitMesh.userData = { bayId: item.id };
  group.add(hitMesh);

  group.position.set(place.x, 0, place.z);
  group.rotation.y = place.facing;
  group.userData = { id: item.id, wireMat, subtleMat, hitMesh, tierColor: color };
  return group;
}

export function createConservatoryViewer({ container, plateLayer, onSelect, onModeChange, onStrollChange, onMoodChange, onZoneChange }) {
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0xd5ebdf);
  scene.fog = new THREE.FogExp2(0xd5ebdf, 0.0052);

  const camera = new THREE.PerspectiveCamera(52, 16 / 9, 0.2, 420);
  const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' });
  const budget = getViewerBudget(globalThis, renderer.capabilities?.getMaxAnisotropy?.() ?? 4);
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, budget.maxPixelRatio));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.06;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFShadowMap;
  container.appendChild(renderer.domElement);

  const onContextLost = (e) => {
    e.preventDefault();
  };
  renderer.domElement.addEventListener('webglcontextlost', onContextLost, false);

  // Prebuild Golden Sun & Mist/Dusk PMREM environments
  const sunEnv = createConservatoryEnvironment(renderer, 'sun');
  const duskEnv = createConservatoryEnvironment(renderer, 'dusk');
  scene.environment = sunEnv.texture;

  // Lighting rig
  const hemi = new THREE.HemisphereLight(0xdaf0f8, 0x4d4638, 0.92);
  scene.add(hemi);

  const sunLight = new THREE.DirectionalLight(0xfff1d6, 2.35);
  sunLight.position.set(34, 48, 22);
  sunLight.castShadow = true;
  const shadowSize = budget.shadowMapSize;
  sunLight.shadow.mapSize.set(shadowSize, shadowSize);
  sunLight.shadow.camera.left = -45;
  sunLight.shadow.camera.right = 45;
  sunLight.shadow.camera.top = 72;
  sunLight.shadow.camera.bottom = -72;
  sunLight.shadow.camera.near = 5;
  sunLight.shadow.camera.far = 160;
  sunLight.shadow.bias = -0.0005;
  scene.add(sunLight);

  const fillLight = new THREE.DirectionalLight(0x9bc4b2, 0.65);
  fillLight.position.set(-28, 24, -36);
  scene.add(fillLight);

  // Shared physical Victorian materials
  const floorTex = createHerringboneFloorTexture();
  const glazingTex = createGlazingTexture();
  const soilTex = createSoilTexture();
  floorTex.anisotropy = budget.maxAnisotropy;
  glazingTex.anisotropy = budget.maxAnisotropy;
  soilTex.anisotropy = budget.maxAnisotropy;
  const sharedTextures = new Set([floorTex, glazingTex, soilTex, sunEnv.texture, duskEnv.texture]);

  const materials = {
    ironMat: new THREE.MeshStandardMaterial({ color: 0x1d2b25, metalness: 0.72, roughness: 0.36 }),
    stoneMat: new THREE.MeshStandardMaterial({ color: 0xcfc7b5, metalness: 0.04, roughness: 0.82 }),
    darkStoneMat: new THREE.MeshStandardMaterial({ color: 0x2a2f2d, metalness: 0.08, roughness: 0.78 }),
    floorMat: new THREE.MeshStandardMaterial({ map: floorTex, metalness: 0.05, roughness: 0.72 }),
    glassMat: new THREE.MeshStandardMaterial({
      map: glazingTex,
      color: 0xdff2ec,
      metalness: 0.14,
      roughness: 0.12,
      transparent: true,
      opacity: 0.47,
      side: THREE.DoubleSide,
      depthWrite: false,
    }),
    waterMat: new THREE.MeshStandardMaterial({ color: 0x1c3a39, metalness: 0.86, roughness: 0.08 }),
    brassMat: new THREE.MeshStandardMaterial({ color: 0xb28a46, metalness: 0.84, roughness: 0.30 }),
    lampGlassMat: new THREE.MeshStandardMaterial({
      color: 0xf6ebd2,
      emissive: new THREE.Color(0xffb55a),
      emissiveIntensity: 0.15,
      roughness: 0.25,
    }),
    soilMat: new THREE.MeshStandardMaterial({ map: soilTex, roughness: 0.96, metalness: 0.0 }),
  };
  const sharedMaterials = new Set(Object.values(materials));

  const arch = buildConservatoryShell(scene, materials);

  // Bay state & nearest-first streaming memory budget
  const bayRoot = new THREE.Group();
  scene.add(bayRoot);
  const slotGroups = new Map();
  const builtCatalog = new Map();
  const builtGroups = new Map();
  const loadedBayBytes = new Map();
  const loadingBays = new Set();
  const failedBays = new Set();
  const hitTargets = [];
  const plateNodes = new Map();
  let itemsById = new Map();
  let selectedId = null;
  let liveMap = new Map();
  let activeVisibleIds = null;
  let loadGeneration = 0;
  let disposed = false;
  let rafId = 0;

  // Camera & navigation state
  let mode = 'walk'; // 'walk' | 'orbit' | 'dome' | 'overview'
  let mood = 'sun';  // 'sun' | 'dusk'
  let autoStroll = !window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  let strollTime = 0;

  // Walk state: starts near South Entrance looking north toward the Palm Rotunda
  const walkPos = new THREE.Vector3(0, 1.75, 56.0);
  let walkYaw = 0; // 0 looks along -Z (north down the central promenade)
  let walkPitch = 0.04;
  const keys = new Set();

  // Orbit state
  const orbitTarget = new THREE.Vector3(0, 3.2, 0);
  let orbitTheta = 0.55;
  let orbitPhi = 1.15;
  let orbitRadius = 32;
  let autoFrame = false;

  // Smooth camera transition target
  let lerpAlpha = 1;
  const fromPos = new THREE.Vector3();
  const toPos = new THREE.Vector3();
  const fromLook = new THREE.Vector3();
  const toLook = new THREE.Vector3();
  const currentLook = new THREE.Vector3(0, 2.2, 0);

  let lastZoneLabel = '';

  function mistDensity() {
    return (mood === 'sun' ? 0.0046 : 0.0085) * (mode === 'overview' ? 0.42 : 1);
  }

  function applyMood(nextMood) {
    mood = nextMood === 'dusk' ? 'dusk' : 'sun';
    const isSun = mood === 'sun';
    scene.background.setHex(isSun ? 0xd5ebdf : 0x354664);
    scene.fog.color.setHex(isSun ? 0xd5ebdf : 0x354664);
    scene.fog.density = mistDensity();
    scene.environment = isSun ? sunEnv.texture : duskEnv.texture;

    hemi.color.setHex(isSun ? 0xdaf0f8 : 0xabc1ec);
    hemi.groundColor.setHex(isSun ? 0x4d4638 : 0x76563f);
    hemi.intensity = isSun ? 0.92 : 0.78;

    sunLight.color.setHex(isSun ? 0xfff1d6 : 0xa5cbff);
    sunLight.intensity = isSun ? 2.35 : 1.12;
    sunLight.position.set(isSun ? 34 : -26, isSun ? 48 : 34, isSun ? 22 : -24);

    // Amber cross-light keeps the collection readable against the cool dusk sky.
    fillLight.color.setHex(isSun ? 0x9bc4b2 : 0xffd198);
    fillLight.position.set(isSun ? -28 : 18, isSun ? 24 : 16, isSun ? -36 : 26);
    fillLight.intensity = isSun ? 0.65 : 0.86;
    renderer.toneMappingExposure = isSun ? 1.06 : 1.28;

    materials.lampGlassMat.emissiveIntensity = isSun ? 0.14 : 2.8;
    for (const pt of arch.lampLights) {
      pt.intensity = isSun ? 0.0 : 24.0;
    }
    arch.moteMat.color.setHex(isSun ? 0xfff5d6 : 0x9cc7d8);
    arch.moteMat.opacity = isSun ? 0.45 : 0.25;

    onMoodChange?.(mood);
  }

  function startTransition(targetPos, targetLook) {
    fromPos.copy(camera.position);
    fromLook.copy(currentLook);
    toPos.copy(targetPos);
    toLook.copy(targetLook);
    lerpAlpha = window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 1 : 0;
  }

  function orbitPosition(out = new THREE.Vector3()) {
    return out.set(
      orbitTarget.x + orbitRadius * Math.sin(orbitPhi) * Math.sin(orbitTheta),
      Math.max(1, orbitTarget.y + orbitRadius * Math.cos(orbitPhi)),
      orbitTarget.z + orbitRadius * Math.sin(orbitPhi) * Math.cos(orbitTheta),
    );
  }

  function frameOrbit() {
    if (mode === 'dome') {
      orbitTarget.set(0, CONSERVATORY.rotundaDomeCrown - 0.3, 0);
      orbitTheta = 0.45;
      orbitPhi = 2.8;
      orbitRadius = 20.3;
    } else if (mode === 'overview') {
      const portrait = camera.aspect < 1.25;
      orbitTarget.set(0, 3, portrait ? 14 : 5);
      orbitTheta = portrait ? 0.1 : 1.28;
      orbitPhi = portrait ? 0.72 : 0.94;
      orbitRadius = portrait ? Math.max(158, 107 / camera.aspect) : Math.max(122, 206 / camera.aspect);
    } else if (itemsById.has(selectedId)) {
      const pose = frameBay(itemsById.get(selectedId), camera.aspect, camera.fov);
      orbitTarget.set(...pose.target);
      orbitTheta = pose.theta;
      orbitPhi = pose.phi;
      orbitRadius = pose.radius;
    }
  }

  function setMode(nextMode) {
    mode = nextMode;
    adaptFieldOfView();
    scene.fog.density = mistDensity();
    autoFrame = mode !== 'walk';
    if (autoFrame) {
      autoStroll = false;
      onStrollChange?.(false);
      frameOrbit();
      startTransition(orbitPosition(), orbitTarget);
    } else {
      const lookDir = new THREE.Vector3(
        -Math.sin(walkYaw) * Math.cos(walkPitch), Math.sin(walkPitch), -Math.cos(walkYaw) * Math.cos(walkPitch),
      );
      startTransition(walkPos, walkPos.clone().addScaledVector(lookDir, 10));
    }
    lastZoneLabel = '';
    onModeChange?.(mode);
  }

  function focusBay(id, nextMode = 'orbit') {
    const place = bayPlacement(id);
    if (!place) return;
    selectedId = id;
    updateSlotHighlights();
    if (nextMode === 'walk') {
      autoStroll = false;
      onStrollChange?.(false);
    }

    // Keep Walk ready at eye level directly in front of the selected bay.
    const distance = place.wing === 'Rotunda Alcove' ? 7.65 : 8.4;
    walkPos.set(place.x + distance * Math.sin(place.facing), 1.75, place.z + distance * Math.cos(place.facing));
    walkYaw = place.facing;
    const height = itemsById.get(id)?.geometry?.height_m ?? 4.8;
    walkPitch = Math.atan2(height / 2 - walkPos.y, distance);
    setMode(nextMode);
    reconcileBayBudget();
  }

  function stepWalk(forward, strafe) {
    if (mode !== 'walk') setMode('walk');
    autoStroll = false;
    onStrollChange?.(false);
    const fwdX = -Math.sin(walkYaw);
    const fwdZ = -Math.cos(walkYaw);
    const rightX = Math.cos(walkYaw);
    const rightZ = -Math.sin(walkYaw);
    walkPos.z = THREE.MathUtils.clamp(walkPos.z + fwdZ * forward + rightZ * strafe, -61.5, 61.5);
    const aisle = Math.abs(walkPos.z) < 6 ? 7.5 : CONSERVATORY.aisleHalfWidth - 0.3;
    walkPos.x = THREE.MathUtils.clamp(walkPos.x + fwdX * forward + rightX * strafe, -aisle, aisle);
    const r = Math.hypot(walkPos.x, walkPos.z);
    if (r > 0 && r < 4.8) {
      walkPos.x *= 4.8 / r;
      walkPos.z *= 4.8 / r;
    }
    lerpAlpha = 1;
  }

  function updateSlotHighlights() {
    for (const [id, grp] of slotGroups.entries()) {
      const isSel = id === selectedId;
      const isLive = liveMap.has(id);
      grp.userData.wireMat.opacity = isSel ? 0.95 : isLive ? 0.78 : 0.42;
      grp.userData.subtleMat.opacity = isSel ? 0.56 : isLive ? 0.42 : 0.18;
      grp.userData.wireMat.color.setHex(isLive && !isSel ? 0xd48b2a : grp.userData.tierColor);
    }
    for (const [id, node] of plateNodes.entries()) {
      node.classList.toggle('is-selected', id === selectedId);
    }
  }

  // Pointer drag + wheel + raycast selection
  let dragging = false;
  let pointerDownX = 0;
  let pointerDownY = 0;
  let lastX = 0;
  let lastY = 0;
  const raycaster = new THREE.Raycaster();
  const ndc = new THREE.Vector2();

  renderer.domElement.addEventListener('pointerdown', (e) => {
    dragging = true;
    pointerDownX = lastX = e.clientX;
    pointerDownY = lastY = e.clientY;
    renderer.domElement.setPointerCapture?.(e.pointerId);
  });

  renderer.domElement.addEventListener('pointermove', (e) => {
    if (!dragging) return;
    const dx = e.clientX - lastX;
    const dy = e.clientY - lastY;
    lastX = e.clientX;
    lastY = e.clientY;
    lerpAlpha = 1;

    if (mode === 'walk') {
      autoStroll = false;
      onStrollChange?.(false);
      walkYaw -= dx * 0.0045;
      walkPitch = THREE.MathUtils.clamp(walkPitch - dy * 0.0035, -0.55, 0.85);
    } else {
      autoFrame = false;
      orbitTheta -= dx * 0.0055;
      orbitPhi = THREE.MathUtils.clamp(orbitPhi - dy * 0.005, 0.25, mode === 'dome' ? 3 : 1.54);
    }
  });

  renderer.domElement.addEventListener('pointercancel', () => { dragging = false; });
  renderer.domElement.addEventListener('pointerup', (e) => {
    dragging = false;
    const moved = Math.hypot(e.clientX - pointerDownX, e.clientY - pointerDownY);
    if (moved < 6 && hitTargets.length > 0) {
      const rect = renderer.domElement.getBoundingClientRect();
      ndc.x = ((e.clientX - rect.left) / rect.width) * 2 - 1;
      ndc.y = -((e.clientY - rect.top) / rect.height) * 2 + 1;
      raycaster.setFromCamera(ndc, camera);
      const hits = raycaster.intersectObjects(hitTargets, false);
      if (hits.length > 0 && hits[0].object.userData?.bayId) {
        onSelect?.(hits[0].object.userData.bayId);
      }
    }
  });

  renderer.domElement.addEventListener('wheel', (e) => {
    if (mode === 'walk') {
      e.preventDefault();
      stepWalk(e.deltaY < 0 ? 2.4 : -2.4, 0);
      return;
    }
    e.preventDefault();
    lerpAlpha = 1;
    autoFrame = false;
    orbitRadius = THREE.MathUtils.clamp(orbitRadius + e.deltaY * 0.025, 3.5, 185);
  }, { passive: false });

  const onKeyDown = (e) => {
    if (document.activeElement && ['INPUT', 'SELECT', 'TEXTAREA'].includes(document.activeElement.tagName)) return;
    const k = e.key.toLowerCase();
    if (['w', 'a', 's', 'd', 'arrowup', 'arrowdown', 'arrowleft', 'arrowright'].includes(k)) {
      keys.add(k);
      if (mode === 'walk' && autoStroll) {
        autoStroll = false;
        onStrollChange?.(false);
      }
    }
  };
  const onKeyUp = (e) => keys.delete(e.key.toLowerCase());
  window.addEventListener('keydown', onKeyDown);
  window.addEventListener('keyup', onKeyUp);

  function adaptFieldOfView() {
    camera.fov = mode === 'walk' ? THREE.MathUtils.clamp(54 / camera.aspect, 52, 68) : 52;
    camera.updateProjectionMatrix();
  }

  function resize() {
    const w = container.clientWidth || 800;
    const h = container.clientHeight || 520;
    camera.aspect = w / h;
    adaptFieldOfView();
    renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, budget.maxPixelRatio));
    renderer.setSize(w, h, false);
    if (autoFrame) {
      frameOrbit();
      lerpAlpha = 1;
    }
  }
  resize();
  window.addEventListener('resize', resize);

  // Nearest-first streaming bay budget + clean GPU disposal
  const lastStreamPos = new THREE.Vector3(0, 0, 56);
  let lastStreamCheckMs = 0;

  function activeFocusPoint() {
    if (mode === 'walk') return walkPos;
    return orbitTarget;
  }

  function evictBay(id) {
    const wrapper = builtGroups.get(id);
    if (!wrapper) return;
    bayRoot.remove(wrapper);
    disposeObject3D(wrapper, { skipTextures: sharedTextures });
    builtGroups.delete(id);
    loadedBayBytes.delete(id);
    const slot = slotGroups.get(id);
    if (slot) {
      slot.userData.wireMat.visible = true;
      slot.userData.subtleMat.visible = true;
    }
  }

  function totalLoadedBytes() {
    let sum = 0;
    for (const b of loadedBayBytes.values()) sum += b;
    return sum;
  }

  function enforceLoadedBudget() {
    const focus = activeFocusPoint();
    let total = totalLoadedBytes();
    while (builtGroups.size > budget.maxLoadedBays || total > budget.maxMemoryBytes) {
      let victimId = null;
      let victimDistSq = -1;
      for (const id of builtGroups.keys()) {
        if (id === selectedId && builtGroups.size > 1) continue;
        const entry = builtCatalog.get(id);
        const dx = (entry?.place.x ?? 0) - focus.x;
        const dz = (entry?.place.z ?? 0) - focus.z;
        const distSq = dx * dx + dz * dz;
        if (distSq > victimDistSq) {
          victimDistSq = distSq;
          victimId = id;
        }
      }
      if (!victimId) break;
      const freed = loadedBayBytes.get(victimId) ?? 0;
      evictBay(victimId);
      total = Math.max(0, total - freed);
    }
  }

  function currentBudgetSelection() {
    const focus = activeFocusPoint();
    const candidates = [];
    for (const [id, entry] of builtCatalog.entries()) {
      if (failedBays.has(id)) continue;
      candidates.push({
        id,
        x: entry.place.x,
        z: entry.place.z,
        estimatedBytes: entry.estimatedBytes,
      });
    }
    return selectNearestBaysWithinBudget({
      candidates,
      cameraPos: { x: focus.x, z: focus.z },
      selectedId,
      visibleIds: activeVisibleIds,
      loadedBytesMap: loadedBayBytes,
      maxLoadedBays: budget.maxLoadedBays,
      maxMemoryBytes: budget.maxMemoryBytes,
    });
  }

  async function loadSingleBay(id, gen) {
    const entry = builtCatalog.get(id);
    if (!entry || builtGroups.has(id) || loadingBays.has(id) || failedBays.has(id)) return;
    loadingBays.add(id);
    try {
      const model = await loadPartModel(`./${entry.gltfUrl}`, {
        maxTextureSize: budget.maxTextureSize,
        maxAnisotropy: budget.maxAnisotropy,
      });
      if (disposed || gen !== loadGeneration) {
        disposeObject3D(model, { skipTextures: sharedTextures });
        return;
      }
      const { keepIds } = currentBudgetSelection();
      if (!keepIds.has(id)) {
        disposeObject3D(model, { skipTextures: sharedTextures });
        return;
      }
      const box = new THREE.Box3().setFromObject(model);
      const center = box.getCenter(new THREE.Vector3());
      model.position.set(-center.x, -box.min.y + 0.04, -center.z);
      const wrapper = new THREE.Group();
      wrapper.add(model);
      wrapper.position.set(entry.place.x, 0, entry.place.z);
      wrapper.rotation.y = entry.place.facing;
      wrapper.visible = !activeVisibleIds || activeVisibleIds.has(id);
      bayRoot.add(wrapper);
      builtGroups.set(id, wrapper);
      const measuredBytes = Math.max(
        estimateObjectMemoryBytes(wrapper),
        entry.item.part?.total_bytes ?? 0,
      );
      loadedBayBytes.set(id, measuredBytes);
      const slot = slotGroups.get(id);
      if (slot) {
        slot.userData.wireMat.visible = false;
        slot.userData.subtleMat.visible = false;
      }
      enforceLoadedBudget();
    } catch (err) {
      failedBays.add(id);
      console.warn(`Skipped botanical bay ${id}: ${err?.message ?? err}`);
    } finally {
      loadingBays.delete(id);
    }
  }

  function reconcileBayBudget({ awaitLoads = false } = {}) {
    if (disposed || builtCatalog.size === 0) return Promise.resolve();
    const { keepIds, orderedIds } = currentBudgetSelection();

    // Evict any loaded bay outside the nearest-first budget window
    for (const id of [...builtGroups.keys()]) {
      if (!keepIds.has(id)) {
        evictBay(id);
      }
    }
    enforceLoadedBudget();

    const toLoad = orderedIds.filter(
      (id) => !builtGroups.has(id) && !loadingBays.has(id) && !failedBays.has(id),
    );
    if (toLoad.length === 0) return Promise.resolve();

    const gen = loadGeneration;
    const concurrency = budget.isMobile ? 2 : 4;
    let cursor = 0;
    const workers = [];
    for (let w = 0; w < Math.min(concurrency, toLoad.length); w++) {
      workers.push(
        (async () => {
          while (cursor < toLoad.length && !disposed && gen === loadGeneration) {
            const nextId = toLoad[cursor++];
            await loadSingleBay(nextId, gen);
          }
        })(),
      );
    }
    const batch = Promise.allSettled(workers);
    return awaitLoads ? batch : Promise.resolve();
  }

  // Brass botanical nameplates projected in screen space (clamped & collision-free)
  const projVec = new THREE.Vector3();
  function updatePlates() {
    if (!plateLayer) return;
    const w = container.clientWidth || 800;
    const h = container.clientHeight || 520;
    const compact = w < 560;
    const maxPlates = compact ? 4 : 8;
    const candidates = [];
    for (const [id, node] of plateNodes.entries()) {
      const place = bayPlacement(id);
      if (!place || mode !== 'walk' || (activeVisibleIds && !activeVisibleIds.has(id) && builtCatalog.has(id))) {
        node.style.display = 'none';
        continue;
      }
      const height = itemsById.get(id)?.geometry?.height_m ?? 3;
      projVec.set(place.x, height + 0.5, place.z);
      const dist = camera.position.distanceTo(projVec);
      projVec.project(camera);
      const visible = projVec.z > -1 && projVec.z < 1 && dist < 34 && Math.abs(projVec.x) < 0.98 && Math.abs(projVec.y) < 0.96;
      if (!visible || (!builtGroups.has(id) && id !== selectedId && dist > 9)) {
        node.style.display = 'none';
        continue;
      }
      const isSelected = id === selectedId;
      const isBuilt = builtGroups.has(id);
      candidates.push({
        id,
        node,
        dist,
        priority: (isSelected ? 0 : isBuilt ? 1 : 2),
        sx: (projVec.x * 0.5 + 0.5) * w,
        sy: (-projVec.y * 0.5 + 0.5) * h,
      });
    }
    candidates.sort((a, b) => (a.priority - b.priority) || (a.dist - b.dist));
    const placed = [];
    const padX = 8;
    const padY = 8;
    for (const c of candidates) {
      if (placed.length >= maxPlates) {
        c.node.style.display = 'none';
        continue;
      }
      c.node.style.display = 'flex';
      const pw = Math.min(c.node.offsetWidth || (compact ? 140 : 180), w - padX * 2);
      const ph = c.node.offsetHeight || 34;
      const cx = Math.max(padX + pw / 2, Math.min(w - padX - pw / 2, c.sx));
      const cy = Math.max(padY + ph, Math.min(h - padY, c.sy));
      const box = { l: cx - pw / 2 - 4, r: cx + pw / 2 + 4, t: cy - ph - 4, b: cy + 4 };
      const collides = placed.some((p) => !(box.r < p.l || box.l > p.r || box.b < p.t || box.t > p.b));
      if (collides) {
        c.node.style.display = 'none';
        continue;
      }
      placed.push(box);
      c.node.style.transform = `translate(-50%, -100%) translate(${cx.toFixed(1)}px, ${cy.toFixed(1)}px)`;
    }
  }

  let prevTime = performance.now();
  const moteDummy = new THREE.Object3D();

  function animate(now) {
    if (disposed) return;
    rafId = requestAnimationFrame(animate);
    const dt = Math.min(0.05, (now - prevTime) / 1000);
    prevTime = now;

    // Gentle fountain water ripple pulse
    const ripplePhase = (now * 0.00055) % 1;
    const rs = 0.65 + ripplePhase * 1.15;
    arch.rippleRing.scale.set(rs, rs, 1);
    arch.rippleRing.material.opacity = (1 - ripplePhase) * 0.42;

    // Drifting sunlit motes
    const tSec = now * 0.0004;
    for (let i = 0; i < arch.moteSeeds.length; i++) {
      const s = arch.moteSeeds[i];
      moteDummy.position.set(
        s.x + Math.sin(tSec + s.phase) * 0.35,
        s.y + Math.cos(tSec * 0.8 + s.phase) * 0.25,
        s.z + Math.sin(tSec * 0.6 + s.phase) * 0.35,
      );
      moteDummy.updateMatrix();
      arch.motes.setMatrixAt(i, moteDummy.matrix);
    }
    arch.motes.instanceMatrix.needsUpdate = true;

    // Camera motion
    if (lerpAlpha < 1) {
      lerpAlpha = Math.min(1, lerpAlpha + dt * 2.1);
      const ease = 1 - Math.pow(1 - lerpAlpha, 3);
      camera.position.lerpVectors(fromPos, toPos, ease);
      currentLook.lerpVectors(fromLook, toLook, ease);
      camera.lookAt(currentLook);
    } else if (mode === 'walk') {
      if (autoStroll) {
        strollTime += dt;
        // Graceful continuous stroll from South Entrance (Z = +58) through Rotunda (Z = 0) to North Apse (Z = -56) and back
        const cycle = (strollTime * 0.042) % (Math.PI * 2);
        const z = Math.cos(cycle) * 56.0;
        const headingNorth = Math.sin(cycle) >= 0;
        // Gently curve around the central fountain when crossing the Rotunda (|z| < 8)
        const rotundaAvoid = Math.exp(-Math.pow(z / 6.5, 2)) * (headingNorth ? 5.2 : -5.2);
        walkPos.set(rotundaAvoid, 1.75 + Math.sin(strollTime * 1.6) * 0.03, z);
        const targetZ = z + (headingNorth ? -12 : 12);
        const swayX = Math.sin(strollTime * 0.38) * 3.8;
        walkYaw = Math.atan2(-(swayX - walkPos.x), -(targetZ - walkPos.z));
        walkPitch = 0.09 + Math.exp(-Math.pow(z / 12, 2)) * 0.14;
      } else {
        const speed = 7.5 * dt;
        let f = 0;
        let s = 0;
        if (keys.has('w') || keys.has('arrowup')) f += speed;
        if (keys.has('s') || keys.has('arrowdown')) f -= speed;
        if (keys.has('a') || keys.has('arrowleft')) s -= speed;
        if (keys.has('d') || keys.has('arrowright')) s += speed;
        if (f !== 0 || s !== 0) stepWalk(f, s);
      }
      camera.position.copy(walkPos);
      currentLook.set(
        walkPos.x - Math.sin(walkYaw) * Math.cos(walkPitch) * 10,
        walkPos.y + Math.sin(walkPitch) * 10,
        walkPos.z - Math.cos(walkYaw) * Math.cos(walkPitch) * 10,
      );
      camera.lookAt(currentLook);
    } else {
      orbitPosition(camera.position);
      currentLook.copy(orbitTarget);
      camera.lookAt(currentLook);
    }

    const zone = mode === 'orbit' ? bayPlacement(selectedId)?.wing : wingAtZ(camera.position.z);
    if (zone !== lastZoneLabel) {
      lastZoneLabel = zone;
      onZoneChange?.(zone, mode === 'orbit' ? itemsById.get(selectedId) : null);
    }

    if (builtCatalog.size > budget.maxLoadedBays && now - lastStreamCheckMs >= 450) {
      const focus = activeFocusPoint();
      if (focus.distanceTo(lastStreamPos) >= 3.5) {
        lastStreamPos.copy(focus);
        lastStreamCheckMs = now;
        reconcileBayBudget();
      }
    }

    updatePlates();
    renderer.render(scene, camera);
  }
  rafId = requestAnimationFrame(animate);

  function clearLoadedBaysAndSlots() {
    loadGeneration += 1;
    for (const id of [...builtGroups.keys()]) {
      evictBay(id);
    }
    for (const slot of slotGroups.values()) {
      bayRoot.remove(slot);
      disposeObject3D(slot, { skipTextures: sharedTextures, skipMaterials: sharedMaterials });
    }
    slotGroups.clear();
    builtCatalog.clear();
    loadedBayBytes.clear();
    loadingBays.clear();
    failedBays.clear();
  }

  async function loadIndex(indexData) {
    clearLoadedBaysAndSlots();
    itemsById = new Map(indexData.items.map((it) => [it.id, it]));
    hitTargets.length = 0;
    plateLayer?.replaceChildren();
    plateNodes.clear();

    for (const item of indexData.items) {
      const place = bayPlacement(item.id);
      if (!place) continue;

      const slot = buildOpenBaySlot(item, place, materials);
      bayRoot.add(slot);
      slotGroups.set(item.id, slot);
      hitTargets.push(slot.userData.hitMesh);

      if (plateLayer) {
        const plate = document.createElement('button');
        plate.type = 'button';
        plate.className = 'maker-plate';
        const tSpan = document.createElement('span');
        tSpan.className = 'plate-title';
        tSpan.textContent = `${item.id.toUpperCase()} · ${item.part?.title ?? item.title}`;
        const mSpan = document.createElement('span');
        mSpan.className = 'plate-maker';
        mSpan.textContent = item.built ? `${item.builder || 'contributor'} · ${item.wing}` : `${item.wing} · open bay`;
        plate.append(tSpan, mSpan);
        plate.addEventListener('click', () => onSelect?.(item.id));
        plateLayer.appendChild(plate);
        plateNodes.set(item.id, plate);
      }

      if (item.built && item.part?.gltfUrl) {
        const estimatedBytes = Math.max(
          (item.part.total_bytes ?? 0) * 6,
          VIEWER_BUDGETS.DEFAULT_BAY_ESTIMATE_BYTES,
        );
        builtCatalog.set(item.id, {
          item,
          place,
          gltfUrl: item.part.gltfUrl,
          estimatedBytes,
        });
      }
    }
    await reconcileBayBudget({ awaitLoads: true });
    updateSlotHighlights();
  }

  function dispose() {
    if (disposed) return;
    disposed = true;
    cancelAnimationFrame(rafId);
    window.removeEventListener('resize', resize);
    window.removeEventListener('keydown', onKeyDown);
    window.removeEventListener('keyup', onKeyUp);
    renderer.domElement.removeEventListener('webglcontextlost', onContextLost, false);
    clearLoadedBaysAndSlots();
    disposeObject3D(arch.shell, { skipTextures: sharedTextures });
    for (const mat of Object.values(materials)) mat.dispose?.();
    for (const tex of sharedTextures) tex.dispose?.();
    sunEnv.dispose?.();
    duskEnv.dispose?.();
    renderer.dispose?.();
  }

  return {
    loadIndex,
    focusPreset: setMode,
    focusBay,
    stepWalk,
    selectItem(id) {
      selectedId = id;
      updateSlotHighlights();
      reconcileBayBudget();
    },
    toggleStroll() {
      if (mode !== 'walk') setMode('walk');
      if (!autoStroll) {
        const angle = Math.acos(THREE.MathUtils.clamp(walkPos.z / 56, -1, 1));
        strollTime = (Math.cos(walkYaw) >= 0 ? angle : 2 * Math.PI - angle) / 0.042;
      }
      autoStroll = !autoStroll;
      onStrollChange?.(autoStroll);
      return autoStroll;
    },
    toggleMood() {
      applyMood(mood === 'sun' ? 'dusk' : 'sun');
      return mood;
    },
    setVisibleIds(visibleSet) {
      activeVisibleIds = visibleSet instanceof Set ? visibleSet : null;
      for (const [id, grp] of builtGroups.entries()) {
        grp.visible = !activeVisibleIds || activeVisibleIds.has(id);
      }
      reconcileBayBudget();
    },
    setLiveConstruction(nextLiveMap) {
      liveMap = nextLiveMap;
      updateSlotHighlights();
    },
    getBudget: () => ({
      ...budget,
      loadedBays: builtGroups.size,
      loadedBytes: totalLoadedBytes(),
    }),
    dispose,
    getMode: () => mode,
    getMood: () => mood,
    isStrolling: () => autoStroll,
  };
}
