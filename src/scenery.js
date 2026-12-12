import * as THREE from '../vendor/three.mjs';

// Batch repeated details by material and geometry. Dimensions and pivots are in metres.
function atelier() {
  const root = new THREE.Group();
  const batches = new Map();
  const transform = new THREE.Object3D();
  const cube = new THREE.BoxGeometry();
  function place(material, x, y, z, w, h, d, yaw = 0, roll = 0, geometry = cube, pitch = 0) {
    if (!batches.has(material)) batches.set(material, new Map());
    const shapes = batches.get(material);
    if (!shapes.has(geometry)) shapes.set(geometry, []);
    transform.position.set(x, y, z);
    transform.rotation.set(pitch, yaw, roll, 'YXZ');
    transform.scale.set(w, h, d);
    transform.updateMatrix();
    shapes.get(geometry).push(transform.matrix.clone());
  }
  function finish() {
    for (const [mat, shapes] of batches) {
      for (const [geo, matrices] of shapes) {
        const batch = new THREE.InstancedMesh(geo, mat, matrices.length);
        matrices.forEach((matrix, index) => batch.setMatrixAt(index, matrix));
        batch.receiveShadow = !mat.isMeshBasicMaterial;
        batch.castShadow = !!mat.userData.casts;
        root.add(batch);
      }
    }
    return root;
  }
  const surface = (color, metalness = 0.06, roughness = 0.68, casts = false) =>
    new THREE.MeshStandardMaterial({ color, metalness, roughness, userData: { casts } });
  const luminous = (color) => new THREE.MeshBasicMaterial({ color, toneMapped: false });
  return { root, place, finish, surface, luminous };
}

// Shared irregular lobes break the silhouette of the distant canopy. Keep them
// instanced independently of the visitor's route through the glasshouse.
function crownGeometry() {
  const base = new THREE.SphereGeometry(0.5, 5, 3);
  const positions = [], indices = [];
  const source = base.getAttribute('position');
  for (let i = 0; i < 7; i++) {
    const offset = positions.length / 3;
    const a = i * 2.4;
    const reach = i === 0 ? 0 : 0.35;
    const r = i === 0 ? 0.94 : 0.52 + 0.11 * Math.sin(a);
    for (let k = 0; k < source.count; k++) {
      positions.push(
        source.getX(k) * r + reach * Math.cos(a),
        source.getY(k) * r * 0.85 + Math.sin(a * 2.3) * 0.19,
        source.getZ(k) * r + reach * Math.sin(a),
      );
    }
    for (const index of base.index.array) indices.push(offset + index);
  }
  base.dispose();
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.BufferAttribute(new Float32Array(positions), 3));
  geometry.setIndex(indices);
  geometry.computeVertexNormals();
  return geometry;
}

export function buildScenery() {
  const { place, finish, surface, luminous } = atelier();
  // Narrow fern borders and baskets occupy only the aisle edge. The 6 m bays stay open.
  const green = [0x15453b, 0x428052, 0x88ad45, 0x275c38].map((c) => surface(c, 0.015, 0.58));
  const terracotta = surface(0xab5c32);
  const frame = surface(0x193b34, 0.42);
  const petals = [luminous(0xff9574), luminous(0xffcf68)];
  const leaf = new THREE.SphereGeometry(0.5, 6, 4);
  const pot = new THREE.CylinderGeometry(0.5, 0.32, 1, 12);
  function plume(x, y, z, size, index) {
    for (let k = 0; k < 13; k++) {
      const angle = k * 2.4 + index,
        reach = size * (0.12 + 0.026 * k);
      place(
        green[(index + k) % 4],
        x + Math.cos(angle) * reach,
        y + size * (0.57 - 0.033 * k),
        z - Math.sin(angle) * reach,
        size * 0.21,
        size * (1.15 - 0.025 * k),
        size * 0.07,
        angle,
        -0.26 - 0.095 * k,
        leaf,
      );
    }
    if (index % 3 === 0)
      for (let j = 0; j < 4; j++)
        place(
          petals[index % 2],
          x + 0.14 * Math.cos(j * 4),
          y + size * (0.93 + j * 0.055),
          z + 0.14 * Math.sin(j * 4),
          0.15,
          0.19,
          0.12,
          j,
          0.39,
          leaf,
        );
  }
  const crown = crownGeometry();
  const timber = new THREE.CylinderGeometry(0.24, 0.5, 1, 6);
  const canopy = [surface(0x628369, 0, 0.92, true), surface(0x8da06d, 0, 0.92, true)];
  const bark = surface(0x665649, 0.02, 0.92);
  const lawn = surface(0x658169, 0.01, 0.95);
  const path = surface(0xc5b798, 0.01, 0.92);
  place(lawn, 0, -0.48, 0, 62, 0.36, 151);
  place(path, 0, -0.22, 0, 31, 0.32, 135);
  place(path, 0, -0.19, 0, 8, 0.32, 151);

  // Iron mullions follow the glazed drum between the two open naves.
  for (const side of [-1, 1]) {
    const step = Math.PI * 0.75 / 24;
    for (let i = 0; i < 24; i++) {
      const a = (i - 12) * step, b = a + step / 2;
      place(frame, side * 16.6 * Math.cos(a), 5.7, 16.6 * Math.sin(a), 0.052, 11.4, 0.07, -a * side);
      for (const y of [0.5, 4.6, 8.8]) {
        place(frame, side * 16.58 * Math.cos(b), y, 16.58 * Math.sin(b), 0.09, 0.1, 1.64, -b * side);
      }
    }
    for (const sign of [-1, 1]) {
      place(frame, side * 3.91, 0.16, sign * 39.4, 0.48, 0.32, 47.8);
      for (let i = 0; i < 72; i++) {
        const z = sign * (16 + i * 0.66);
        plume(side * 3.9, 0.25, z, 0.48 + 0.28 * Math.sin(i * 8) ** 2, i);
        if (i % 9 === 1) {
          const y = 8.76 + Math.sin(i * 4) * 0.38,
            x = side * 3.75;
          place(frame, x, (y + 13.9) / 2, z, 0.022, 13.9 - y, 0.022);
          place(terracotta, x, y, z, 1.07, 0.52, 1.07, 0, 0, pot);
          plume(x, y + 0.19, z, 1.34, i);
          for (let k = 0; k < 24; k++) {
            const a = k * 2.4;
            place(
              green[k % 4],
              x + 0.56 * Math.cos(a),
              y - k * 0.05,
              z + 0.56 * Math.sin(a),
              0.22,
              0.63,
              0.08,
              a,
              0.2,
              leaf,
            );
          }
        }
      }
    }
    // Layered crowns on trunks, set back from the glazing and all contributor slots.
    for (let i = 0; i < 39; i++) {
      const z = i * 3.7 - 70.3;
      const x = side * (23.3 + 2.5 * Math.cos(i * 4.3));
      const y = 4.5 + 1.55 * Math.sin(i * 8.8);
      place(bark, x, y / 2 - 0.24, z, 0.44, y + 0.28, 0.44, 0, 0, timber);
      place(canopy[0], x, 0.08, z, 2.4, 1.2, 2.4, i, 0, crown);
      for (let k = 0; k < 7; k++) {
        const a = i * 4 + k * 2.4;
        const reach = 2.1 * Math.sin(k / 2 + 0.35);
        const size = 3.24 + Math.cos(1.6 * a) * 0.52;
        const h = y + k * 0.45;
        const dx = reach * Math.cos(a), dz = reach * Math.sin(a);
        place(bark, x + dx / 2, (h + y * 0.48) / 2, z + dz / 2, 0.19,
          Math.hypot(h - y * 0.48, reach), 0.19, -a, -Math.atan2(reach, h - y * 0.48), timber);
        place(canopy[k > 3 ? 1 : 0], x + dx, h, z + dz, size, size * 0.92, size, a, Math.sin(a), crown);
      }
    }
  }

  // Intertwined rose canes arch over the visitor without entering a planting bay.
  const rose = surface(0xdc4360, 0, 0.56);
  const porcelain = luminous(0xffedd2);
  const brass = surface(0xbb8640, 0.53, 0.37);
  const head = new THREE.TorusGeometry(1, 0.012, 6, 40, Math.PI);
  const glow = spill(0xffc562, 0.68);
  const pane = new THREE.PlaneGeometry();
  frame.name = 'rose trellis';
  for (const sign of [-1, 1]) {
    for (const side of [-1, 1]) {
      for (const offset of [0, 0.17])
        place(brass, side * (3.02 + offset), 0.013, sign * 39.5, 0.042, 0.022, 47);
      for (let k = 0; k < 47; k++)
        place(frame, side * 3.105, 0.015, sign * (16.5 + k), 0.12, 0.022, 0.12, Math.PI / 4);
    }
    for (let i = 0; i < 5; i++) {
      const z = sign * (23.3 + 7.6 * i);
      for (const side of [-1, 1]) {
        place(frame, side * 3.68, 1.59, z, 0.095, 3.18, 0.095);
        place(brass, side * 3.68, 3.17, z, 0.23, 0.31, 0.23);
        place(frame, 0, 3.17, z, 3.68 + side * 0.09, 2.54 + side * 0.09, 2, 0, 0, head);
        place(brass, side * 3.4, 3.14, z, 0.55, 0.06, 0.06);
        place(brass, side * 3.16, 2.85, z, 0.046, 0.59, 0.046);
        place(porcelain, side * 3.16, 2.49, z, 0.31, 0.52, 0.31, 0, 0, leaf);
        place(glow, side * 3.16, 2.49, z + sign * 0.17, 1.52, 1.52, 1, 0, 0, pane);
      }
      for (let j = 0; j <= 96; j++) {
        const a = (j * Math.PI) / 96,
          twist = j * 1.8 + i;
        const x = 3.68 * Math.cos(a),
          y = 3.17 + 2.54 * Math.sin(a);
        place(
          green[(i + j) % 4],
          x,
          y + 0.15 * Math.sin(twist),
          z + 0.12 * Math.cos(twist),
          0.21,
          0.55,
          0.1,
          twist * 0.42,
          a + Math.sin(twist),
          leaf,
        );
        if (j % 4 === 0) {
          for (let k = 0; k < 5; k++) {
            const b = k * Math.PI * 0.4;
            place(
              j % 12 ? rose : porcelain,
              x + 0.1 * Math.cos(b),
              y + 0.106 * Math.sin(b),
              z + sign * 0.16,
              0.176,
              0.15,
              0.145,
              b,
              a,
              leaf,
            );
          }
          place(petals[1], x, y, z + sign * 0.235, 0.095, 0.095, 0.095, 0, 0, leaf);
        }
      }
    }
  }
  return finish();
}

// Soft falloff cards are instanced along with the fixtures. No full-frame postprocessing.
function spill(color, opacity) {
  const mat = new THREE.MeshBasicMaterial({
    color,
    transparent: true,
    opacity,
    side: THREE.DoubleSide,
    depthWrite: false,
    toneMapped: false,
  });
  if (typeof document === 'undefined') return mat;
  const c = document.createElement('canvas');
  c.width = c.height = 96;
  const ctx = c.getContext('2d');
  const falloff = ctx.createRadialGradient(48, 48, 0, 48, 48, 48);
  falloff.addColorStop(0, 'white');
  falloff.addColorStop(0.18, 'rgba(255,255,255,.58)');
  falloff.addColorStop(0.5, 'rgba(255,255,255,.18)');
  falloff.addColorStop(1, 'rgba(255,255,255,0)');
  ctx.fillStyle = falloff;
  ctx.fillRect(0, 0, 96, 96);
  mat.map = new THREE.CanvasTexture(c);
  return mat;
}
