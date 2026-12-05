import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import * as THREE from '../vendor/three.mjs';
import {
  GLTF_LIMITS,
  assertSafeUri,
  clampTextureImage,
  detectTextureBudget,
  disposeObject3D,
  enforceModelTextureBounds,
  fetchBoundedBytes,
  isSafeUri,
  loadPartModel,
  parseEmbeddedGltf,
  parseGlb,
  validateGltfDocument,
} from '../src/gltf-loader.js';
import {
  VIEWER_BUDGETS,
  getViewerBudget,
  selectNearestBaysWithinBudget,
} from '../src/viewer3d.js';
import { allBayPlacements } from '../src/conservatory-layout.js';

const ROOT = fileURLToPath(new URL('..', import.meta.url));

function makeMinimalGltfDoc(mutate) {
  const verts = new Float32Array([0, 0, 0, 1, 0, 0, 0, 1, 0]);
  const indices = new Uint16Array([0, 1, 2]);
  const bin = new Uint8Array(verts.byteLength + indices.byteLength);
  bin.set(new Uint8Array(verts.buffer), 0);
  bin.set(new Uint8Array(indices.buffer), verts.byteLength);
  const b64 = Buffer.from(bin).toString('base64');

  const doc = {
    asset: { version: '2.0' },
    scene: 0,
    scenes: [{ nodes: [0] }],
    nodes: [{ name: 'tri', mesh: 0 }],
    meshes: [
      {
        name: 'mesh0',
        primitives: [
          {
            attributes: { POSITION: 0 },
            indices: 1,
          },
        ],
      },
    ],
    buffers: [
      {
        byteLength: bin.byteLength,
        uri: `data:application/octet-stream;base64,${b64}`,
      },
    ],
    bufferViews: [
      { buffer: 0, byteOffset: 0, byteLength: verts.byteLength },
      { buffer: 0, byteOffset: verts.byteLength, byteLength: indices.byteLength },
    ],
    accessors: [
      { bufferView: 0, componentType: 5126, count: 3, type: 'VEC3' },
      { bufferView: 1, componentType: 5123, count: 3, type: 'SCALAR' },
    ],
  };

  if (mutate) mutate(doc, bin);
  return doc;
}

function makeMinimalGlb(docObj, binBytes) {
  const jsonBytes = new TextEncoder().encode(JSON.stringify(docObj));
  const jsonPad = (4 - (jsonBytes.length % 4)) % 4;
  const jsonChunkLen = jsonBytes.length + jsonPad;
  const binPad = (4 - (binBytes.length % 4)) % 4;
  const binChunkLen = binBytes.length + binPad;
  const totalLen = 12 + 8 + jsonChunkLen + 8 + binChunkLen;

  const out = new Uint8Array(totalLen);
  const view = new DataView(out.buffer);
  view.setUint32(0, 0x46546c67, true);
  view.setUint32(4, 2, true);
  view.setUint32(8, totalLen, true);
  view.setUint32(12, jsonChunkLen, true);
  view.setUint32(16, 0x4e4f534a, true);
  out.set(jsonBytes, 20);
  for (let i = 0; i < jsonPad; i++) out[20 + jsonBytes.length + i] = 0x20;
  const binOff = 20 + jsonChunkLen;
  view.setUint32(binOff, binChunkLen, true);
  view.setUint32(binOff + 4, 0x004e4942, true);
  out.set(binBytes, binOff + 8);
  return out.buffer;
}

test('rejects unbacked accessors (missing or out-of-range bufferView)', () => {
  const missingBv = makeMinimalGltfDoc((doc) => {
    delete doc.accessors[0].bufferView;
    doc.accessors[0].count = 500_000;
  });
  assert.throws(() => parseEmbeddedGltf(missingBv), /unbacked/i);

  const oobBv = makeMinimalGltfDoc((doc) => {
    doc.accessors[0].bufferView = 99;
  });
  assert.throws(() => parseEmbeddedGltf(oobBv), /unbacked|out-of-range/i);
});

test('rejects sparse accessors', () => {
  const sparseDoc = makeMinimalGltfDoc((doc) => {
    doc.accessors[0].sparse = {
      count: 1,
      indices: { bufferView: 1, componentType: 5123 },
      values: { bufferView: 0 },
    };
  });
  assert.throws(() => parseEmbeddedGltf(sparseDoc), /sparse/i);
});

test('rejects bufferView overruns, invalid byteStride, and unknown accessor types', () => {
  const overrunAcc = makeMinimalGltfDoc((doc) => {
    doc.accessors[0].count = 100; // 1200 bytes > 36-byte bufferView
  });
  assert.throws(() => parseEmbeddedGltf(overrunAcc), /overrun/i);

  const offsetOverrun = makeMinimalGltfDoc((doc) => {
    doc.accessors[0].byteOffset = 12; // 12 + 36 = 48 > 36
  });
  assert.throws(() => parseEmbeddedGltf(offsetOverrun), /overrun/i);

  const badStride = makeMinimalGltfDoc((doc) => {
    doc.bufferViews[0].byteStride = 3; // not multiple of 4 and < 4
  });
  assert.throws(() => parseEmbeddedGltf(badStride), /byteStride/i);

  const badCompType = makeMinimalGltfDoc((doc) => {
    doc.accessors[1].componentType = 9999;
  });
  assert.throws(() => parseEmbeddedGltf(badCompType), /componentType/i);

  const badType = makeMinimalGltfDoc((doc) => {
    doc.accessors[1].type = 'VEC9';
  });
  assert.throws(() => parseEmbeddedGltf(badType), /unsupported type/i);
});

test('enforces vertex and index caps and validates primitive/morph-target accessor refs', () => {
  // Exceed 2,000,000 vertices by referencing a valid small mesh across many primitives
  const manyVerts = makeMinimalGltfDoc((doc) => {
    // 1000 vertices packed into a valid bufferView would be 12 KB; test via custom low cap or instancing
    doc.meshes[0].primitives = Array.from({ length: 10 }, () => ({
      attributes: { POSITION: 0 },
      indices: 1,
    }));
  });
  // Direct cap enforcement via validateGltfDocument options (and default 2M cap via repeated nodes)
  assert.throws(
    () => validateGltfDocument(manyVerts, null, { maxVertices: 20 }),
    /total vertices.*exceed cap/i,
  );
  assert.throws(
    () => validateGltfDocument(manyVerts, null, { maxIndices: 20 }),
    /total indices.*exceed cap/i,
  );

  // Exceed default 2_000_000 vertex cap via instanced nodes referencing a mesh with 1000 vertices
  const instancedOverrun = makeMinimalGltfDoc((doc) => {
    const bigBufLen = 1000 * 12;
    const bigBin = new Uint8Array(bigBufLen);
    doc.buffers = [{ byteLength: bigBufLen, uri: `data:application/octet-stream;base64,${Buffer.from(bigBin).toString('base64')}` }];
    doc.bufferViews = [{ buffer: 0, byteOffset: 0, byteLength: bigBufLen }];
    doc.accessors = [{ bufferView: 0, componentType: 5126, count: 1000, type: 'VEC3' }];
    doc.meshes = [{ primitives: [{ attributes: { POSITION: 0 } }] }];
    // 2001 nodes * 1000 vertices = 2,001,000 > 2,000,000
    doc.nodes = Array.from({ length: 2001 }, () => ({ mesh: 0 }));
    doc.scenes = [{ nodes: doc.nodes.map((_, i) => i) }];
  });
  assert.throws(() => validateGltfDocument(instancedOverrun), /vertices.*exceed cap/i);

  // Invalid attribute and morph target references
  const badAttr = makeMinimalGltfDoc((doc) => {
    doc.meshes[0].primitives[0].attributes.NORMAL = 42;
  });
  assert.throws(() => parseEmbeddedGltf(badAttr), /invalid accessor/i);

  const badMorph = makeMinimalGltfDoc((doc) => {
    doc.meshes[0].primitives[0].targets = [{ POSITION: 77 }];
  });
  assert.throws(() => parseEmbeddedGltf(badMorph), /morph target.*invalid accessor/i);
});

test('rejects node cycles, multi-parent DAGs, out-of-range children, and hierarchy depth > 64', () => {
  // 2-node cycle
  const cycleDoc = makeMinimalGltfDoc((doc) => {
    doc.nodes = [{ children: [1] }, { children: [0] }];
    doc.scenes = [{ nodes: [0] }];
  });
  assert.throws(() => parseEmbeddedGltf(cycleDoc), /cycle|multiple parents|also referenced/i);

  // Self-cycle
  const selfCycle = makeMinimalGltfDoc((doc) => {
    doc.nodes = [{ children: [0] }];
    doc.scenes = [{ nodes: [0] }];
  });
  assert.throws(() => parseEmbeddedGltf(selfCycle), /self-cycle/i);

  // Disconnected cycle outside scene 0
  const disconnectedCycle = makeMinimalGltfDoc((doc) => {
    doc.nodes = [{ mesh: 0 }, { children: [2] }, { children: [1] }];
    doc.scenes = [{ nodes: [0] }];
  });
  assert.throws(() => parseEmbeddedGltf(disconnectedCycle), /cycle/i);

  // Shared child (multi-parent DAG)
  const sharedChild = makeMinimalGltfDoc((doc) => {
    doc.nodes = [{ children: [2] }, { children: [2] }, { mesh: 0 }];
    doc.scenes = [{ nodes: [0, 1] }];
  });
  assert.throws(() => parseEmbeddedGltf(sharedChild), /multiple parents/i);

  // Out-of-range child index
  const oobChild = makeMinimalGltfDoc((doc) => {
    doc.nodes = [{ children: [5] }];
    doc.scenes = [{ nodes: [0] }];
  });
  assert.throws(() => parseEmbeddedGltf(oobChild), /out-of-range child/i);

  // Chain of depth 64 passes
  const chain64 = makeMinimalGltfDoc((doc) => {
    doc.nodes = Array.from({ length: 64 }, (_, i) => (i < 63 ? { children: [i + 1] } : { mesh: 0 }));
    doc.scenes = [{ nodes: [0] }];
  });
  const okGroup = parseEmbeddedGltf(chain64);
  assert.ok(okGroup instanceof THREE.Group);

  // Chain of depth 65 (> 64) rejected
  const chain65 = makeMinimalGltfDoc((doc) => {
    doc.nodes = Array.from({ length: 65 }, (_, i) => (i < 64 ? { children: [i + 1] } : { mesh: 0 }));
    doc.scenes = [{ nodes: [0] }];
  });
  assert.throws(() => parseEmbeddedGltf(chain65), /depth.*exceeds cap/i);
});

test('enforces strict URI allowlist across buffers, images, and top-level asset URLs', async () => {
  const disallowed = [
    'https://evil.example/payload.gltf',
    'http://evil.example/payload.gltf',
    '//evil.example/payload.gltf',
    'javascript:alert(1)',
    'blob:https://loopfunder.github.io/1234',
    'file:///etc/passwd',
    '../secrets/part.gltf',
    'parts/../../etc/passwd',
    'parts/%2e%2e/secret.gltf',
    'parts\\b001\\part.gltf',
    'data:image/svg+xml;base64,PHN2Zz48L3N2Zz4=',
    'data:text/html;base64,PHNjcmlwdD48L3NjcmlwdD4=',
  ];

  for (const bad of disallowed) {
    assert.equal(isSafeUri(bad, { kind: 'any', allowDataUri: true }), false, `expected ${bad} to be rejected`);
  }

  assert.equal(isSafeUri('./parts/b001/part.gltf', { kind: 'asset', allowDataUri: false }), true);
  assert.equal(isSafeUri('textures/albedo.jpg', { kind: 'image', allowDataUri: true }), true);
  assert.equal(isSafeUri('data:image/png;base64,AAAA', { kind: 'image', allowDataUri: true }), true);
  assert.equal(isSafeUri('data:application/octet-stream;base64,AAAA', { kind: 'buffer', allowDataUri: true }), true);
  assert.equal(isSafeUri('data:application/octet-stream;base64,AAAA', { kind: 'asset', allowDataUri: false }), false);

  // External image URI inside glTF doc is rejected
  const extImgDoc = makeMinimalGltfDoc((doc) => {
    doc.images = [{ uri: 'https://attacker.example/tracker.png' }];
  });
  assert.throws(() => parseEmbeddedGltf(extImgDoc), /Disallowed image URI/i);

  // External buffer URI inside glTF doc is rejected
  const extBufDoc = makeMinimalGltfDoc((doc) => {
    doc.buffers[0].uri = 'https://attacker.example/buf.bin';
  });
  assert.throws(() => validateGltfDocument(extBufDoc), /Disallowed buffer URI/i);

  // Top-level external URL rejected before fetch is ever invoked
  let fetched = false;
  await assert.rejects(
    () =>
      loadPartModel('https://attacker.example/part.gltf', {
        fetchImpl: async () => {
          fetched = true;
          throw new Error('should not fetch');
        },
      }),
    /Disallowed asset URI/i,
  );
  assert.equal(fetched, false);
});

test('enforces fetch timeout via AbortController and streaming/content-length byte cap', async () => {
  // Fetch timeout
  let aborted = false;
  await assert.rejects(
    () =>
      fetchBoundedBytes('./parts/b001/part.gltf', {
        timeoutMs: 25,
        fetchImpl: (_url, { signal }) =>
          new Promise((_resolve, reject) => {
            signal.addEventListener('abort', () => {
              aborted = true;
              reject(signal.reason || new Error('aborted'));
            });
          }),
      }),
    /timed out/i,
  );
  assert.equal(aborted, true);

  // Content-Length header cap rejection
  await assert.rejects(
    () =>
      fetchBoundedBytes('./parts/b001/part.gltf', {
        maxBytes: 1024,
        fetchImpl: async () => ({
          ok: true,
          status: 200,
          headers: new Headers({ 'content-length': '2048' }),
          body: null,
          arrayBuffer: async () => new ArrayBuffer(2048),
        }),
      }),
    /exceeds byte cap/i,
  );

  // Streaming body cap rejection without Content-Length header
  let canceled = false;
  await assert.rejects(
    () =>
      fetchBoundedBytes('./parts/b001/part.gltf', {
        maxBytes: 100,
        fetchImpl: async () => {
          let emitted = 0;
          const stream = new ReadableStream({
            pull(controller) {
              emitted += 64;
              controller.enqueue(new Uint8Array(64));
              if (emitted >= 256) controller.close();
            },
            cancel() {
              canceled = true;
            },
          });
          return { ok: true, status: 200, headers: new Headers(), body: stream };
        },
      }),
    /exceeds byte cap/i,
  );
  assert.equal(canceled, true);
});

test('rejects image decompression bombs and clamps oversized textures + disposes GPU objects', () => {
  // Construct a tiny 24-byte PNG header claiming 20000x20000 dimensions
  const fakePng = new Uint8Array(24);
  fakePng.set([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a], 0);
  const view = new DataView(fakePng.buffer);
  view.setUint32(16, 20000, false);
  view.setUint32(20, 20000, false);

  const bombDoc = makeMinimalGltfDoc((doc) => {
    doc.images = [{ uri: `data:image/png;base64,${Buffer.from(fakePng).toString('base64')}` }];
  });
  assert.throws(() => parseEmbeddedGltf(bombDoc), /exceed safe decode limits/i);

  // Texture clamping downscales 4096x2048 -> 1024x512 on mobile and caps anisotropy <= 2
  const tex = new THREE.Texture({ width: 4096, height: 2048 });
  tex.anisotropy = 16;
  const draws = [];
  const createCanvas = (w, h) => ({
    width: w,
    height: h,
    getContext: () => ({
      drawImage: (_img, _x, _y, dw, dh) => draws.push({ dw, dh }),
    }),
  });
  const mesh = new THREE.Mesh(
    new THREE.BoxGeometry(1, 1, 1),
    new THREE.MeshStandardMaterial({ map: tex }),
  );
  const root = new THREE.Group();
  root.add(mesh);

  const res = enforceModelTextureBounds(root, {
    maxTextureSize: 1024,
    maxAnisotropy: 2,
    createCanvas,
  });
  assert.equal(res.resizedCount, 1);
  assert.deepEqual(draws, [{ dw: 1024, dh: 512 }]);
  assert.equal(tex.image.width, 1024);
  assert.equal(tex.image.height, 512);
  assert.equal(tex.anisotropy, 2);

  // Clean GPU disposal helper
  let geoDisposed = 0;
  let matDisposed = 0;
  let texDisposed = 0;
  mesh.geometry.dispose = () => { geoDisposed++; };
  mesh.material.dispose = () => { matDisposed++; };
  tex.dispose = () => { texDisposed++; };
  const stats = disposeObject3D(root);
  assert.deepEqual(stats, { geometries: 1, materials: 1, textures: 1 });
  assert.equal(geoDisposed, 1);
  assert.equal(matDisposed, 1);
  assert.equal(texDisposed, 1);
});

test('mobile WebGL budgets and nearest-first bay scheduler enforce 8 bays / 128 MB cap', () => {
  const mobileBudget = getViewerBudget(
    { window: { innerWidth: 390 }, navigator: { userAgent: 'iPhone', deviceMemory: 4, hardwareConcurrency: 6 } },
    16,
  );
  assert.equal(mobileBudget.isMobile, true);
  assert.equal(mobileBudget.maxPixelRatio, 1.5);
  assert.equal(mobileBudget.maxAnisotropy, 2);
  assert.equal(mobileBudget.shadowMapSize, 1024);
  assert.equal(mobileBudget.maxTextureSize, 1024);
  assert.equal(mobileBudget.maxLoadedBays, 8);
  assert.equal(mobileBudget.maxMemoryBytes, 128 * 1024 * 1024);

  const lowEndBudget = detectTextureBudget({
    window: { innerWidth: 375 },
    navigator: { userAgent: 'iPhone', deviceMemory: 2, hardwareConcurrency: 4 },
  });
  assert.equal(lowEndBudget.isLowEndMobile, true);
  assert.equal(lowEndBudget.maxTextureSize, 512);

  const desktopBudget = getViewerBudget(
    { window: { innerWidth: 1440 }, navigator: { userAgent: 'Mozilla/5.0 Macintosh' } },
    16,
  );
  assert.equal(desktopBudget.isMobile, false);
  assert.equal(desktopBudget.maxPixelRatio, 2);
  assert.equal(desktopBudget.maxTextureSize, 2048);

  // 30 bays scheduled nearest-first from South Entrance (z = 56) under mobile 8-bay / 128 MB cap
  const candidates = allBayPlacements().map((p) => ({
    id: p.id,
    x: p.x,
    z: p.z,
    estimatedBytes: 14 * 1024 * 1024, // 14 MB each -> 8 bays = 112 MB <= 128 MB
  }));
  const picked = selectNearestBaysWithinBudget({
    candidates,
    cameraPos: { x: 0, z: 56 },
    selectedId: 'b030', // far north bay selected -> must be prioritized
    maxLoadedBays: VIEWER_BUDGETS.MOBILE_MAX_LOADED_BAYS,
    maxMemoryBytes: VIEWER_BUDGETS.MOBILE_MAX_MEMORY_BYTES,
  });
  assert.equal(picked.keepIds.size, 8);
  assert.equal(picked.orderedIds[0], 'b030');
  assert.equal(picked.keepIds.has('b002'), true); // closest to z = 56
  assert.ok(picked.estimatedTotalBytes <= 128 * 1024 * 1024);

  // Memory-bound cap: 30 MB per bay -> at most 4 bays (120 MB <= 128 MB)
  const memTight = selectNearestBaysWithinBudget({
    candidates: candidates.map((c) => ({ ...c, estimatedBytes: 30 * 1024 * 1024 })),
    cameraPos: { x: 0, z: 0 },
    maxLoadedBays: 8,
    maxMemoryBytes: 128 * 1024 * 1024,
  });
  assert.equal(memTight.keepIds.size, 4);
  assert.ok(memTight.estimatedTotalBytes <= 128 * 1024 * 1024);
});

test('GLB container parser validates magic, length, and document bounds', () => {
  let rawBin;
  const doc = makeMinimalGltfDoc((d, bin) => {
    rawBin = bin;
    d.buffers = [{ byteLength: bin.byteLength }];
  });
  const glb = makeMinimalGlb(doc, rawBin);
  const group = parseGlb(glb);
  assert.ok(group instanceof THREE.Group);

  // Truncated GLB rejected
  assert.throws(() => parseGlb(glb.slice(0, 16)), /too short/i);
});

test('all 3 published botanical bays (b001-b003) pass the hardened glTF security policy', async () => {
  for (const id of ['b001', 'b002', 'b003']) {
    const filePath = join(ROOT, 'parts', id, 'part.gltf');
    const rawText = readFileSync(filePath, 'utf8');
    assert.ok(Buffer.byteLength(rawText, 'utf8') <= GLTF_LIMITS.MAX_GLTF_BYTES, `${id} exceeds 6 MiB cap`);

    const group = parseEmbeddedGltf(rawText);
    let meshCount = 0;
    group.traverse((obj) => {
      if (obj.isMesh) meshCount += 1;
    });
    assert.ok(meshCount >= 3, `${id} should produce >= 3 meshes (got ${meshCount})`);

    // Also verify end-to-end loadPartModel via relative path + mocked fetch
    const loaded = await loadPartModel(`./parts/${id}/part.gltf`, {
      useFallback: true,
      fetchImpl: async () => ({
        ok: true,
        status: 200,
        headers: new Headers({ 'content-length': String(Buffer.byteLength(rawText, 'utf8')) }),
        body: null,
        arrayBuffer: async () => Buffer.from(rawText, 'utf8'),
      }),
    });
    assert.ok(loaded instanceof THREE.Group);
    disposeObject3D(loaded);
  }
});
