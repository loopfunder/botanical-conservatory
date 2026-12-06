import test from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { scoreGltf } from '../tools/gauntlet-rubric.mjs';
import { verifyPartBundle } from '../tools/desk-check/bay-part.mjs';

const ROOT = fileURLToPath(new URL('..', import.meta.url));

test('botanical-conservatory index, 30 SVG thumbs, vendored Three.js, and zero innerHTML', async () => {
  const idx = JSON.parse(readFileSync(join(ROOT, 'parts/index.json'), 'utf8'));
  assert.equal(idx.project, 'botanical-conservatory');
  assert.equal(idx.counts.total, 30);
  assert.equal(idx.counts.built + idx.counts.open, 30);
  assert.equal(existsSync(join(ROOT, 'vendor/three.mjs')), true);
  assert.equal(existsSync(join(ROOT, 'shots/world.jpg')), true);

  for (const item of idx.items) {
    assert.match(item.id, /^b0(?:0[1-9]|[12][0-9]|30)$/);
    const thumbPath = join(ROOT, `thumbs/slot-${item.id}.svg`);
    assert.equal(existsSync(thumbPath), true, `missing ${thumbPath}`);
    const svg = readFileSync(thumbPath, 'utf8');
    assert.equal(svg.includes('towers-blender'), false, `thumb ${item.id} must not mention towers-blender`);
    assert.equal(svg.includes('6m × 6m'), true, `thumb ${item.id} should note 6m × 6m footprint`);
  }

  const THREE = await import(new URL('../vendor/three.mjs', import.meta.url));
  for (const f of readdirSync(join(ROOT, 'src')).filter((x) => x.endsWith('.js'))) {
    const code = readFileSync(join(ROOT, 'src', f), 'utf8');
    assert.equal(/\.innerHTML\b/.test(code), false, `src/${f} must not use innerHTML`);
    for (const m of code.matchAll(/THREE\.([A-Za-z0-9_]+)/g)) {
      assert.equal(m[1] in THREE, true, `src/${f} references THREE.${m[1]} missing from vendor/three.mjs`);
    }
  }
});

test('bay-part verifier enforces 6m x 6m x 8.5m envelope and desk/project.json uses pinned public node image', () => {
  const project = JSON.parse(readFileSync(join(ROOT, 'desk/project.json'), 'utf8'));
  assert.equal(project.slug, 'botanical-conservatory');
  assert.equal(project.capability_rung, 3);
  assert.match(project.sandbox.image, /^docker\.io\/library\/node:22-bookworm-slim@sha256:[0-9a-f]{64}$/);
  assert.equal(project.sandbox.stage, 'botanical-bay');

  const res = verifyPartBundle({ itemId: 'b001', files: [], spec: {} });
  assert.equal(res.accepted, false);
  assert.equal(res.stage, 'botanical-bay');
  assert.equal(typeof scoreGltf, 'function');
});

test('bay-part verifier accepts 3-file bundles with build.py across b001-b003 and rejects oversized build.py or extra files', () => {
  const project = JSON.parse(readFileSync(join(ROOT, 'desk/project.json'), 'utf8'));
  assert.equal(project.slots[0].max_files, 3);
  const kit = JSON.parse(readFileSync(join(ROOT, 'desk/kit.json'), 'utf8'));
  assert.deepEqual(kit.bundleFiles, ['build.py', 'part.gltf', 'part.json']);

  for (const id of ['b001', 'b002', 'b003']) {
    const specDoc = JSON.parse(readFileSync(join(ROOT, `desk/items/${id}.json`), 'utf8'));
    assert.equal(specDoc.spec.limits.max_files, 3);
    const gltfText = readFileSync(join(ROOT, `parts/${id}/part.gltf`), 'utf8');
    const jsonText = readFileSync(join(ROOT, `parts/${id}/part.json`), 'utf8');
    const buildPyPath = join(ROOT, `parts/${id}/build.py`);
    const buildPyText = existsSync(buildPyPath)
      ? readFileSync(buildPyPath, 'utf8')
      : 'import bpy\n\ndef build():\n    pass\n';
    const okRes = verifyPartBundle({
      itemId: id,
      files: [
        { rel: 'build.py', text: buildPyText },
        { rel: 'part.gltf', text: gltfText },
        { rel: 'part.json', text: jsonText },
      ],
      spec: specDoc.spec,
    });
    assert.equal(okRes.accepted, true, okRes.reason);
    assert.equal(okRes.stats.file_count, 3);
  }

  const b001Spec = JSON.parse(readFileSync(join(ROOT, 'desk/items/b001.json'), 'utf8')).spec;
  const b001Gltf = readFileSync(join(ROOT, 'parts/b001/part.gltf'), 'utf8');
  const b001Json = readFileSync(join(ROOT, 'parts/b001/part.json'), 'utf8');

  const tooBigPy = verifyPartBundle({
    itemId: 'b001',
    files: [
      { rel: 'build.py', text: 'x'.repeat(65537) },
      { rel: 'part.gltf', text: b001Gltf },
      { rel: 'part.json', text: b001Json },
    ],
    spec: b001Spec,
  });
  assert.equal(tooBigPy.accepted, false);
  assert.match(tooBigPy.reason, /build\.py.*65536/);

  const badFourth = verifyPartBundle({
    itemId: 'b001',
    files: [
      { rel: 'build.py', text: 'def build(): pass\n' },
      { rel: 'part.gltf', text: b001Gltf },
      { rel: 'part.json', text: b001Json },
      { rel: 'extra.txt', text: 'nope' },
    ],
    spec: b001Spec,
  });
  assert.equal(badFourth.accepted, false);
});
