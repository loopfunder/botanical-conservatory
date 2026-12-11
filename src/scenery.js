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
  for (const side of [-1, 1]) {
    for (const sign of [-1, 1]) {
      place(frame, side * 3.91, 0.16, sign * 39.4, 0.48, 0.32, 47.8);
      for (let i = 0; i < 72; i++) {
        const z = sign * (16 + i * 0.66);
        plume(side * 3.9, 0.25, z, 0.48 + 0.28 * Math.sin(i * 8) ** 2, i);
        if (i % 9 === 1) {
          const y = 5.55 + Math.sin(i * 4),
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
    // Distant crowns break up the white beyond the panes without occupying contributor slots.
    for (let i = 0; i < 75; i++) {
      const z = i * 2 - 74,
        x = side * (22 + 5 * Math.cos(i * 4.3)),
        y = 6 + 3 * Math.sin(i * 8.8);
      place(green[i % 4], x, y, z, 8, 10, 8, i, 0, leaf);
    }
  }
  return finish();
}
