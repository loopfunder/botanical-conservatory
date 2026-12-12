import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { PerspectiveCamera, Vector3 } from '../vendor/three.mjs';
import { bayPlacement, frameBay } from '../src/conservatory-layout.js';

const items = JSON.parse(readFileSync(new URL('../parts/index.json', import.meta.url), 'utf8')).items;

test('the portrait camera faces each planting and clears the caption on narrow and wide stages', () => {
  for (const item of items) {
    const { facing } = bayPlacement(item.id);
    const [w, h, d] = item.geometry?.bounds?.extent ?? [6, 5.4, 6];
    for (const aspect of [270 / 420, 340 / 420, 890 / 550]) {
      const { target, theta, phi, radius } = frameBay(item, aspect);
      assert.ok(Math.abs(theta - facing) < 0.2, item.id);
      const center = new Vector3(...target);
      const camera = new PerspectiveCamera(52, aspect, 0.2, 420);
      camera.position.setFromSphericalCoords(radius, phi, theta).add(center);
      camera.lookAt(center);
      camera.updateMatrixWorld();
      let coverage = 0;
      for (const x of [-w / 2, w / 2]) for (const y of [-h / 2, h / 2]) for (const z of [-d / 2, d / 2]) {
        const p = new Vector3(x, y, z).applyAxisAngle(new Vector3(0, 1, 0), facing).add(center).project(camera);
        assert.ok(Math.abs(p.x) <= 0.921 && Math.abs(p.y) <= 0.821 && Math.abs(p.z) < 1, item.id);
        coverage = Math.max(coverage, Math.abs(p.x), Math.abs(p.y));
      }
      assert.ok(coverage > 0.8, item.id);
    }
  }
});
