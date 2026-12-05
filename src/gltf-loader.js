// Hardened offline glTF 2.0 (embedded JSON and binary GLB) loader for Three.js.
// Enforces strict URI allowlisting, bounded fetches with timeouts, accessor/bufferView bounds,
// primitive & node-graph limits, and device-appropriate texture dimension caps.
import * as THREE from '../vendor/three.mjs';

const GLB_MAGIC = 0x46546c67;
const CHUNK_JSON = 0x4e4f534a;
const CHUNK_BIN = 0x004e4942;

export const GLTF_LIMITS = Object.freeze({
  FETCH_TIMEOUT_MS: 15_000,
  MAX_GLTF_BYTES: 6 * 1024 * 1024, // 6 MiB
  MAX_VERTICES: 2_000_000,
  MAX_INDICES: 6_000_000,
  MAX_NODE_DEPTH: 64,
  MAX_NODES: 4096,
  MAX_PRIMITIVES: 4096,
  MAX_IMAGE_DECODE_DIM: 8192,
  MAX_IMAGE_DECODE_PIXELS: 33_554_432,
  MAX_TEX_DIM_DESKTOP: 2048,
  MAX_TEX_DIM_MOBILE: 1024,
  MAX_TEX_DIM_LOW_END_MOBILE: 512,
});

const BUFFER_DATA_URI_RE =
  /^data:(?:application\/octet-stream|application\/gltf-buffer)(?:;charset=[A-Za-z0-9._-]+)?;base64,([A-Za-z0-9+/=]+)$/;
const IMAGE_DATA_URI_RE =
  /^data:image\/(?:png|jpeg|jpg|webp|avif|gif)(?:;charset=[A-Za-z0-9._-]+)?;base64,([A-Za-z0-9+/=]+)$/;
const ALLOWED_IMAGE_MIMES = new Set([
  'image/png',
  'image/jpeg',
  'image/jpg',
  'image/webp',
  'image/avif',
  'image/gif',
]);
const SCHEME_RE = /^[a-zA-Z][a-zA-Z0-9+.-]*:/;
const CONTROL_CHAR_RE = /[\u0000-\u001f\u007f]/;

const COMPONENT_SIZES = Object.freeze({
  5120: 1, // BYTE
  5121: 1, // UNSIGNED_BYTE
  5122: 2, // SHORT
  5123: 2, // UNSIGNED_SHORT
  5125: 4, // UNSIGNED_INT
  5126: 4, // FLOAT
});

const TYPE_COUNTS = Object.freeze({
  SCALAR: 1,
  VEC2: 2,
  VEC3: 3,
  VEC4: 4,
  MAT2: 4,
  MAT3: 9,
  MAT4: 16,
});

const INDEX_COMPONENT_TYPES = new Set([5121, 5123, 5125]);

const TEXTURE_SLOTS = [
  'map',
  'normalMap',
  'roughnessMap',
  'metalnessMap',
  'aoMap',
  'emissiveMap',
  'bumpMap',
  'alphaMap',
  'clearcoatMap',
  'clearcoatNormalMap',
  'clearcoatRoughnessMap',
  'specularMap',
  'lightMap',
  'displacementMap',
  'envMap',
];

function isPlainObject(v) {
  return v !== null && typeof v === 'object' && !Array.isArray(v);
}

function isNonNegativeSafeInt(v) {
  return Number.isInteger(v) && v >= 0 && Number.isSafeInteger(v);
}

function accessorElementByteSize(type, compSize) {
  if (type === 'MAT2' && compSize === 1) return 8;
  if (type === 'MAT3' && compSize === 1) return 12;
  if (type === 'MAT3' && compSize === 2) return 24;
  return TYPE_COUNTS[type] * compSize;
}

export function assertSafeUri(uri, { kind = 'any', allowDataUri = true } = {}) {
  if (typeof uri !== 'string' || uri.length === 0) {
    throw new Error(`Disallowed ${kind} URI: must be a non-empty string`);
  }
  if (uri !== uri.trim() || CONTROL_CHAR_RE.test(uri)) {
    throw new Error(`Disallowed ${kind} URI: contains control characters or surrounding whitespace`);
  }

  if (/^data:/i.test(uri)) {
    if (!allowDataUri) {
      throw new Error(`Disallowed ${kind} URI: inline data URI not permitted here`);
    }
    const okBuffer = (kind === 'buffer' || kind === 'any') && BUFFER_DATA_URI_RE.test(uri);
    const okImage = (kind === 'image' || kind === 'any') && IMAGE_DATA_URI_RE.test(uri);
    if (!okBuffer && !okImage) {
      throw new Error(`Disallowed ${kind} data URI: unsupported MIME type or encoding`);
    }
    return uri;
  }

  if (uri.includes('\\') || uri.includes('//') || SCHEME_RE.test(uri)) {
    throw new Error(`Disallowed ${kind} URI: external, protocol-relative, or scheme URLs are forbidden`);
  }

  const pathPart = uri.split(/[?#]/, 1)[0];
  if (!pathPart) {
    throw new Error(`Disallowed ${kind} URI: missing relative path`);
  }

  let decoded;
  try {
    decoded = decodeURIComponent(pathPart);
  } catch {
    throw new Error(`Disallowed ${kind} URI: invalid percent-encoding`);
  }

  for (const candidate of [pathPart, decoded]) {
    if (CONTROL_CHAR_RE.test(candidate) || candidate.includes('\\') || candidate.includes('//') || SCHEME_RE.test(candidate)) {
      throw new Error(`Disallowed ${kind} URI: forbidden path sequence`);
    }
    const segments = candidate.split('/');
    for (const seg of segments) {
      if (seg === '..') {
        throw new Error(`Disallowed ${kind} URI: parent directory traversal ("..") is forbidden`);
      }
    }
  }

  return uri;
}

export function isSafeUri(uri, options) {
  try {
    assertSafeUri(uri, options);
    return true;
  } catch {
    return false;
  }
}

function decodeBase64ToUint8(b64, maxBytes = GLTF_LIMITS.MAX_GLTF_BYTES) {
  const estimated = Math.floor((b64.length * 3) / 4);
  if (estimated > maxBytes + 4) {
    throw new Error(`Embedded base64 payload exceeds byte cap (${estimated} > ${maxBytes})`);
  }
  let out;
  if (typeof Buffer !== 'undefined') {
    const buf = Buffer.from(b64, 'base64');
    out = new Uint8Array(buf.buffer, buf.byteOffset, buf.byteLength);
  } else {
    const binStr = atob(b64);
    out = new Uint8Array(binStr.length);
    for (let i = 0; i < binStr.length; i++) out[i] = binStr.charCodeAt(i);
  }
  if (out.byteLength > maxBytes) {
    throw new Error(`Decoded base64 payload exceeds byte cap (${out.byteLength} > ${maxBytes})`);
  }
  return out;
}

function inspectImageDimensions(bytes) {
  if (!(bytes instanceof Uint8Array) || bytes.byteLength < 10) return null;
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);

  // PNG: 89 50 4E 47 0D 0A 1A 0A, IHDR at offset 16..23
  if (
    bytes.byteLength >= 24 &&
    bytes[0] === 0x89 &&
    bytes[1] === 0x50 &&
    bytes[2] === 0x4e &&
    bytes[3] === 0x47
  ) {
    return { width: view.getUint32(16, false), height: view.getUint32(20, false) };
  }

  // GIF87a / GIF89a
  if (
    bytes[0] === 0x47 &&
    bytes[1] === 0x49 &&
    bytes[2] === 0x46 &&
    bytes[3] === 0x38
  ) {
    return { width: view.getUint16(6, true), height: view.getUint16(8, true) };
  }

  // JPEG SOI (FF D8)
  if (bytes[0] === 0xff && bytes[1] === 0xd8) {
    let offset = 2;
    while (offset + 9 <= bytes.byteLength) {
      if (bytes[offset] !== 0xff) break;
      while (offset < bytes.byteLength && bytes[offset] === 0xff) offset++;
      if (offset >= bytes.byteLength) break;
      const marker = bytes[offset++];
      if (marker === 0xd9 || marker === 0xda) break; // EOI / SOS
      if (marker === 0x01 || (marker >= 0xd0 && marker <= 0xd7)) continue;
      if (offset + 2 > bytes.byteLength) break;
      const segLen = view.getUint16(offset, false);
      if (segLen < 2 || offset + segLen > bytes.byteLength) break;
      if (
        (marker >= 0xc0 && marker <= 0xc3) ||
        (marker >= 0xc5 && marker <= 0xc7) ||
        (marker >= 0xc9 && marker <= 0xcb) ||
        (marker >= 0xcd && marker <= 0xcf)
      ) {
        if (offset + 7 <= bytes.byteLength) {
          return { width: view.getUint16(offset + 5, false), height: view.getUint16(offset + 3, false) };
        }
        break;
      }
      offset += segLen;
    }
    return null;
  }

  // WebP: RIFF....WEBP
  if (
    bytes.byteLength >= 30 &&
    bytes[0] === 0x52 && bytes[1] === 0x49 && bytes[2] === 0x46 && bytes[3] === 0x46 &&
    bytes[8] === 0x57 && bytes[9] === 0x45 && bytes[10] === 0x42 && bytes[11] === 0x50
  ) {
    const chunk = String.fromCharCode(bytes[12], bytes[13], bytes[14], bytes[15]);
    if (chunk === 'VP8X') {
      const w = 1 + (bytes[24] | (bytes[25] << 8) | (bytes[26] << 16));
      const h = 1 + (bytes[27] | (bytes[28] << 8) | (bytes[29] << 16));
      return { width: w, height: h };
    }
    if (chunk === 'VP8 ') {
      return { width: view.getUint16(26, true) & 0x3fff, height: view.getUint16(28, true) & 0x3fff };
    }
    if (chunk === 'VP8L') {
      const bits = view.getUint32(21, true);
      return { width: (bits & 0x3fff) + 1, height: ((bits >> 14) & 0x3fff) + 1 };
    }
  }

  return null;
}

function assertSafeImageDimensions(dims, label) {
  if (!dims) return;
  const { width, height } = dims;
  if (
    !Number.isInteger(width) ||
    !Number.isInteger(height) ||
    width <= 0 ||
    height <= 0 ||
    width > GLTF_LIMITS.MAX_IMAGE_DECODE_DIM ||
    height > GLTF_LIMITS.MAX_IMAGE_DECODE_DIM ||
    width * height > GLTF_LIMITS.MAX_IMAGE_DECODE_PIXELS
  ) {
    throw new Error(`glTF ${label} dimensions (${width}x${height}) exceed safe decode limits`);
  }
}

export function validateGltfDocument(doc, buffers = null, options = {}) {
  const maxBytes = options.maxBytes ?? GLTF_LIMITS.MAX_GLTF_BYTES;
  const maxVertices = options.maxVertices ?? GLTF_LIMITS.MAX_VERTICES;
  const maxIndices = options.maxIndices ?? GLTF_LIMITS.MAX_INDICES;
  const maxNodeDepth = options.maxNodeDepth ?? GLTF_LIMITS.MAX_NODE_DEPTH;

  if (!isPlainObject(doc)) {
    throw new Error('Invalid glTF document: root must be a JSON object');
  }

  // 1. Single-scene contract
  if (!Array.isArray(doc.scenes) || doc.scenes.length !== 1) {
    throw new Error(`glTF must declare exactly 1 scene (found ${doc.scenes?.length ?? 0})`);
  }
  const sceneIdx = Number.isInteger(doc.scene) ? doc.scene : 0;
  if (sceneIdx !== 0 || !Array.isArray(doc.scenes[0]?.nodes) || doc.scenes[0].nodes.length < 1) {
    throw new Error('glTF scene 0 must contain at least 1 root node');
  }

  // 2. Buffers & URI allowlist
  const docBuffers = doc.buffers ?? [];
  if (!Array.isArray(docBuffers)) throw new Error('glTF buffers must be an array');
  let totalDeclaredBufferBytes = 0;
  const bufferLengths = [];

  for (let i = 0; i < docBuffers.length; i++) {
    const b = docBuffers[i];
    if (!isPlainObject(b)) throw new Error(`glTF buffer ${i} must be an object`);
    if (b.uri !== undefined) {
      assertSafeUri(b.uri, { kind: 'buffer', allowDataUri: true });
    }
    const declaredLen = b.byteLength;
    if (declaredLen !== undefined && (!isNonNegativeSafeInt(declaredLen) || declaredLen > maxBytes)) {
      throw new Error(`glTF buffer ${i} byteLength ${declaredLen} is invalid or exceeds cap`);
    }
    const actualLen = buffers && buffers[i] instanceof Uint8Array ? buffers[i].byteLength : null;
    if (actualLen !== null) {
      if (actualLen > maxBytes) {
        throw new Error(`glTF buffer ${i} actual bytes (${actualLen}) exceed cap (${maxBytes})`);
      }
      if (declaredLen !== undefined && actualLen < declaredLen) {
        throw new Error(`glTF buffer ${i} truncated (${actualLen} < ${declaredLen})`);
      }
    }
    const effectiveLen = actualLen !== null
      ? (declaredLen !== undefined ? Math.min(actualLen, declaredLen) : actualLen)
      : (declaredLen ?? 0);
    if (!isNonNegativeSafeInt(effectiveLen) || effectiveLen > maxBytes) {
      throw new Error(`glTF buffer ${i} length is invalid`);
    }
    totalDeclaredBufferBytes += effectiveLen;
    if (totalDeclaredBufferBytes > maxBytes) {
      throw new Error(`Total glTF buffer bytes (${totalDeclaredBufferBytes}) exceed cap (${maxBytes})`);
    }
    bufferLengths.push(effectiveLen);
  }

  // 3. BufferViews
  const bufferViews = doc.bufferViews ?? [];
  if (!Array.isArray(bufferViews)) throw new Error('glTF bufferViews must be an array');

  for (let i = 0; i < bufferViews.length; i++) {
    const bv = bufferViews[i];
    if (!isPlainObject(bv)) throw new Error(`glTF bufferView ${i} must be an object`);
    const bufIdx = bv.buffer;
    if (!Number.isInteger(bufIdx) || bufIdx < 0 || bufIdx >= docBuffers.length) {
      throw new Error(`glTF bufferView ${i} references invalid buffer ${bufIdx}`);
    }
    const bvOffset = bv.byteOffset ?? 0;
    const bvLength = bv.byteLength;
    if (!isNonNegativeSafeInt(bvOffset)) {
      throw new Error(`glTF bufferView ${i} has invalid byteOffset`);
    }
    if (!Number.isInteger(bvLength) || bvLength <= 0 || !Number.isSafeInteger(bvLength)) {
      throw new Error(`glTF bufferView ${i} has invalid byteLength`);
    }
    if (!Number.isSafeInteger(bvOffset + bvLength) || bvOffset + bvLength > bufferLengths[bufIdx]) {
      throw new Error(`glTF bufferView ${i} overruns buffer ${bufIdx}`);
    }
    if (bv.byteStride !== undefined) {
      if (!Number.isInteger(bv.byteStride) || bv.byteStride < 4 || bv.byteStride > 252 || bv.byteStride % 4 !== 0) {
        throw new Error(`glTF bufferView ${i} has invalid byteStride ${bv.byteStride}`);
      }
    }
  }

  // 4. Accessors (reject unbacked, reject sparse, validate types, strides, and bounds)
  const accessors = doc.accessors ?? [];
  if (!Array.isArray(accessors)) throw new Error('glTF accessors must be an array');
  const maxAccessorCount = Math.max(maxVertices, maxIndices);

  for (let i = 0; i < accessors.length; i++) {
    const acc = accessors[i];
    if (!isPlainObject(acc)) throw new Error(`glTF accessor ${i} must be an object`);
    if (acc.sparse !== undefined && acc.sparse !== null) {
      throw new Error(`glTF accessor ${i} uses forbidden sparse accessor encoding`);
    }
    if (!Number.isInteger(acc.bufferView) || acc.bufferView < 0 || acc.bufferView >= bufferViews.length) {
      throw new Error(`glTF accessor ${i} is unbacked (missing or out-of-range bufferView)`);
    }
    const compSize = Object.hasOwn(COMPONENT_SIZES, acc.componentType) ? COMPONENT_SIZES[acc.componentType] : 0;
    if (!compSize) {
      throw new Error(`glTF accessor ${i} has unsupported componentType ${acc.componentType}`);
    }
    if (typeof acc.type !== 'string' || !Object.hasOwn(TYPE_COUNTS, acc.type)) {
      throw new Error(`glTF accessor ${i} has unsupported type ${acc.type}`);
    }
    if (!isNonNegativeSafeInt(acc.count) || acc.count > maxAccessorCount) {
      throw new Error(`glTF accessor ${i} count ${acc.count} is invalid or exceeds cap`);
    }
    const accOffset = acc.byteOffset ?? 0;
    if (!isNonNegativeSafeInt(accOffset)) {
      throw new Error(`glTF accessor ${i} has invalid byteOffset`);
    }
    const bv = bufferViews[acc.bufferView];
    const elemBytes = accessorElementByteSize(acc.type, compSize);
    if (bv.byteStride !== undefined) {
      if (bv.byteStride < elemBytes || bv.byteStride % compSize !== 0) {
        throw new Error(`glTF accessor ${i} incompatible with bufferView byteStride ${bv.byteStride}`);
      }
    }
    const stride = bv.byteStride ?? elemBytes;
    if (acc.count === 0) {
      if (accOffset > bv.byteLength) {
        throw new Error(`glTF accessor ${i} byteOffset overruns bufferView ${acc.bufferView}`);
      }
    } else {
      const spanEnd = bv.byteStride === undefined
        ? accOffset + acc.count * stride
        : accOffset + (acc.count - 1) * stride + elemBytes;
      if (!Number.isSafeInteger(spanEnd) || spanEnd > bv.byteLength) {
        throw new Error(`glTF accessor ${i} overruns bufferView ${acc.bufferView} (${spanEnd} > ${bv.byteLength})`);
      }
    }
  }

  // 5. Images (URI allowlist + header dimension bomb check)
  const images = doc.images ?? [];
  if (!Array.isArray(images)) throw new Error('glTF images must be an array');

  for (let i = 0; i < images.length; i++) {
    const img = images[i];
    if (!isPlainObject(img)) throw new Error(`glTF image ${i} must be an object`);
    if (img.mimeType !== undefined) {
      if (typeof img.mimeType !== 'string' || !ALLOWED_IMAGE_MIMES.has(img.mimeType.toLowerCase())) {
        throw new Error(`glTF image ${i} has disallowed mimeType ${img.mimeType}`);
      }
    }
    if (img.uri !== undefined) {
      assertSafeUri(img.uri, { kind: 'image', allowDataUri: true });
      const dataMatch = img.uri.match(IMAGE_DATA_URI_RE);
      if (dataMatch) {
        const imgBytes = decodeBase64ToUint8(dataMatch[1], maxBytes);
        assertSafeImageDimensions(inspectImageDimensions(imgBytes), `image ${i}`);
      }
    } else if (img.bufferView !== undefined) {
      if (!Number.isInteger(img.bufferView) || img.bufferView < 0 || img.bufferView >= bufferViews.length) {
        throw new Error(`glTF image ${i} references invalid bufferView ${img.bufferView}`);
      }
      const bv = bufferViews[img.bufferView];
      const bufBytes = buffers?.[bv.buffer];
      if (bufBytes instanceof Uint8Array) {
        const start = bv.byteOffset ?? 0;
        const slice = bufBytes.subarray(start, start + bv.byteLength);
        assertSafeImageDimensions(inspectImageDimensions(slice), `image ${i}`);
      }
    } else {
      throw new Error(`glTF image ${i} must provide a safe uri or valid bufferView`);
    }
  }

  // 6. Meshes & Primitives (accessor refs, morph targets, indices, vertex/index caps)
  const meshes = doc.meshes ?? [];
  if (!Array.isArray(meshes)) throw new Error('glTF meshes must be an array');

  let totalPrimitives = 0;
  let declaredVertices = 0;
  let declaredIndices = 0;
  const meshStats = [];

  for (let mi = 0; mi < meshes.length; mi++) {
    const mesh = meshes[mi];
    if (!isPlainObject(mesh)) throw new Error(`glTF mesh ${mi} must be an object`);
    const prims = mesh.primitives ?? [];
    if (!Array.isArray(prims)) throw new Error(`glTF mesh ${mi} primitives must be an array`);
    let meshVerts = 0;
    let meshIndices = 0;

    for (let pi = 0; pi < prims.length; pi++) {
      totalPrimitives += 1;
      if (totalPrimitives > GLTF_LIMITS.MAX_PRIMITIVES) {
        throw new Error(`glTF primitive count exceeds cap (${GLTF_LIMITS.MAX_PRIMITIVES})`);
      }
      const prim = prims[pi];
      if (!isPlainObject(prim) || !isPlainObject(prim.attributes)) {
        throw new Error(`glTF mesh ${mi} primitive ${pi} missing attributes`);
      }

      const posIdx = prim.attributes.POSITION;
      if (!Number.isInteger(posIdx) || posIdx < 0 || posIdx >= accessors.length) {
        throw new Error(`glTF mesh ${mi} primitive ${pi} missing valid POSITION accessor`);
      }
      const posAcc = accessors[posIdx];
      if (posAcc.componentType !== 5126 || posAcc.normalized === true || posAcc.type !== 'VEC3') {
        throw new Error(`POSITION accessor must be unnormalized float32 VEC3 (got ${posAcc.componentType}/${posAcc.type})`);
      }

      for (const [attrName, accIdx] of Object.entries(prim.attributes)) {
        if (!Number.isInteger(accIdx) || accIdx < 0 || accIdx >= accessors.length) {
          throw new Error(`glTF mesh ${mi} primitive ${pi} attribute ${attrName} references invalid accessor ${accIdx}`);
        }
      }

      if (prim.targets !== undefined) {
        if (!Array.isArray(prim.targets)) {
          throw new Error(`glTF mesh ${mi} primitive ${pi} targets must be an array`);
        }
        for (let ti = 0; ti < prim.targets.length; ti++) {
          const target = prim.targets[ti];
          if (!isPlainObject(target)) {
            throw new Error(`glTF mesh ${mi} primitive ${pi} morph target ${ti} must be an object`);
          }
          for (const [attrName, accIdx] of Object.entries(target)) {
            if (!Number.isInteger(accIdx) || accIdx < 0 || accIdx >= accessors.length) {
              throw new Error(`glTF mesh ${mi} primitive ${pi} morph target ${ti}.${attrName} references invalid accessor ${accIdx}`);
            }
          }
        }
      }

      if (prim.indices !== undefined) {
        if (!Number.isInteger(prim.indices) || prim.indices < 0 || prim.indices >= accessors.length) {
          throw new Error(`glTF mesh ${mi} primitive ${pi} references invalid indices accessor ${prim.indices}`);
        }
        const idxAcc = accessors[prim.indices];
        if (idxAcc.type !== 'SCALAR' || !INDEX_COMPONENT_TYPES.has(idxAcc.componentType)) {
          throw new Error(`glTF mesh ${mi} primitive ${pi} indices accessor must be unsigned integer SCALAR`);
        }
        meshIndices += idxAcc.count;
        declaredIndices += idxAcc.count;
        if (declaredIndices > maxIndices) {
          throw new Error(`glTF total indices (${declaredIndices}) exceed cap (${maxIndices})`);
        }
      }

      meshVerts += posAcc.count;
      declaredVertices += posAcc.count;
      if (declaredVertices > maxVertices) {
        throw new Error(`glTF total vertices (${declaredVertices}) exceed cap (${maxVertices})`);
      }
    }

    meshStats.push({ verts: meshVerts, indices: meshIndices });
  }

  // 7. Node graph safety (cycles, multi-parent DAGs, out-of-range children, depth > 64)
  const nodes = doc.nodes ?? [];
  if (!Array.isArray(nodes)) throw new Error('glTF nodes must be an array');
  if (nodes.length > GLTF_LIMITS.MAX_NODES) {
    throw new Error(`glTF node count (${nodes.length}) exceeds cap (${GLTF_LIMITS.MAX_NODES})`);
  }

  const parentCount = new Uint32Array(nodes.length);
  for (let i = 0; i < nodes.length; i++) {
    const n = nodes[i];
    if (!isPlainObject(n)) throw new Error(`glTF node ${i} must be an object`);
    if (n.mesh !== undefined && (!Number.isInteger(n.mesh) || n.mesh < 0 || n.mesh >= meshes.length)) {
      throw new Error(`glTF node ${i} references invalid mesh ${n.mesh}`);
    }
    if (n.matrix !== undefined && (!Array.isArray(n.matrix) || n.matrix.length !== 16 || !n.matrix.every(Number.isFinite))) {
      throw new Error(`glTF node ${i} has invalid matrix`);
    }
    if (n.translation !== undefined && (!Array.isArray(n.translation) || n.translation.length !== 3 || !n.translation.every(Number.isFinite))) {
      throw new Error(`glTF node ${i} has invalid translation`);
    }
    if (n.rotation !== undefined && (!Array.isArray(n.rotation) || n.rotation.length !== 4 || !n.rotation.every(Number.isFinite))) {
      throw new Error(`glTF node ${i} has invalid rotation`);
    }
    if (n.scale !== undefined && (!Array.isArray(n.scale) || n.scale.length !== 3 || !n.scale.every(Number.isFinite))) {
      throw new Error(`glTF node ${i} has invalid scale`);
    }
    if (n.children !== undefined) {
      if (!Array.isArray(n.children)) throw new Error(`glTF node ${i} children must be an array`);
      for (const childIdx of n.children) {
        if (!Number.isInteger(childIdx) || childIdx < 0 || childIdx >= nodes.length) {
          throw new Error(`glTF node ${i} has out-of-range child index ${childIdx}`);
        }
        if (childIdx === i) {
          throw new Error(`glTF node ${i} contains a self-cycle`);
        }
        parentCount[childIdx] += 1;
        if (parentCount[childIdx] > 1) {
          throw new Error(`glTF node ${childIdx} has multiple parents (shared child DAG forbidden)`);
        }
      }
    }
  }

  const rootSeen = new Set();
  for (const rIdx of doc.scenes[0].nodes) {
    if (!Number.isInteger(rIdx) || rIdx < 0 || rIdx >= nodes.length) {
      throw new Error(`glTF scene root references out-of-range node ${rIdx}`);
    }
    if (rootSeen.has(rIdx)) {
      throw new Error(`glTF scene lists duplicate root node ${rIdx}`);
    }
    rootSeen.add(rIdx);
    if (parentCount[rIdx] > 0) {
      throw new Error(`glTF scene root node ${rIdx} is also referenced as a child`);
    }
  }

  // Iterative DFS to catch cycles & depth > maxNodeDepth across scene roots and any disconnected nodes
  const color = new Uint8Array(nodes.length); // 0 = unvisited, 1 = on stack, 2 = done
  let drawnVertices = 0;
  let drawnIndices = 0;

  function walkSubtree(startIdx, countDrawn) {
    const stack = [{ idx: startIdx, depth: 1, childCursor: 0 }];
    color[startIdx] = 1;
    if (countDrawn && Number.isInteger(nodes[startIdx].mesh)) {
      const st = meshStats[nodes[startIdx].mesh];
      drawnVertices += st.verts;
      drawnIndices += st.indices;
      if (drawnVertices > maxVertices) {
        throw new Error(`glTF drawn vertices (${drawnVertices}) exceed cap (${maxVertices})`);
      }
      if (drawnIndices > maxIndices) {
        throw new Error(`glTF drawn indices (${drawnIndices}) exceed cap (${maxIndices})`);
      }
    }

    while (stack.length > 0) {
      const frame = stack[stack.length - 1];
      if (frame.depth > maxNodeDepth) {
        throw new Error(`glTF node hierarchy depth (${frame.depth}) exceeds cap (${maxNodeDepth})`);
      }
      const children = nodes[frame.idx].children ?? [];
      if (frame.childCursor < children.length) {
        const childIdx = children[frame.childCursor++];
        if (color[childIdx] === 1) {
          throw new Error(`glTF node graph contains a cycle involving node ${childIdx}`);
        }
        if (color[childIdx] === 2) {
          throw new Error(`glTF node ${childIdx} has multiple parents or cycle`);
        }
        color[childIdx] = 1;
        const nextDepth = frame.depth + 1;
        if (nextDepth > maxNodeDepth) {
          throw new Error(`glTF node hierarchy depth (${nextDepth}) exceeds cap (${maxNodeDepth})`);
        }
        if (countDrawn && Number.isInteger(nodes[childIdx].mesh)) {
          const st = meshStats[nodes[childIdx].mesh];
          drawnVertices += st.verts;
          drawnIndices += st.indices;
          if (drawnVertices > maxVertices) {
            throw new Error(`glTF drawn vertices (${drawnVertices}) exceed cap (${maxVertices})`);
          }
          if (drawnIndices > maxIndices) {
            throw new Error(`glTF drawn indices (${drawnIndices}) exceed cap (${maxIndices})`);
          }
        }
        stack.push({ idx: childIdx, depth: nextDepth, childCursor: 0 });
      } else {
        color[frame.idx] = 2;
        stack.pop();
      }
    }
  }

  for (const rIdx of doc.scenes[0].nodes) {
    walkSubtree(rIdx, true);
  }
  for (let i = 0; i < nodes.length; i++) {
    if (color[i] === 0) {
      walkSubtree(i, false);
    }
  }

  return {
    vertices: Math.max(declaredVertices, drawnVertices),
    indices: Math.max(declaredIndices, drawnIndices),
    primitives: totalPrimitives,
    nodes: nodes.length,
  };
}

function readAccessorArray(doc, buffers, accIdx, { requireFloat = false } = {}) {
  const acc = doc.accessors[accIdx];
  if (requireFloat && (acc.componentType !== 5126 || acc.normalized === true)) {
    throw new Error(`POSITION accessor must be unnormalized float32 (got componentType ${acc.componentType})`);
  }
  const bv = doc.bufferViews[acc.bufferView];
  const binBytes = buffers[bv.buffer];
  const byteOffset = (bv.byteOffset ?? 0) + (acc.byteOffset ?? 0);
  const compPerElem = TYPE_COUNTS[acc.type];
  const compSize = COMPONENT_SIZES[acc.componentType];
  const total = acc.count * compPerElem;
  const view = new DataView(binBytes.buffer, binBytes.byteOffset + byteOffset, bv.byteLength - (acc.byteOffset ?? 0));
  const stride = bv.byteStride ?? compPerElem * compSize;

  if (acc.componentType === 5126) {
    const out = new Float32Array(total);
    for (let i = 0; i < acc.count; i++) {
      for (let c = 0; c < compPerElem; c++) out[i * compPerElem + c] = view.getFloat32(i * stride + c * 4, true);
    }
    return out;
  }
  if (acc.componentType === 5123) {
    const out = new Uint16Array(total);
    for (let i = 0; i < acc.count; i++) {
      for (let c = 0; c < compPerElem; c++) out[i * compPerElem + c] = view.getUint16(i * stride + c * 2, true);
    }
    return out;
  }
  if (acc.componentType === 5125) {
    const out = new Uint32Array(total);
    for (let i = 0; i < acc.count; i++) {
      for (let c = 0; c < compPerElem; c++) out[i * compPerElem + c] = view.getUint32(i * stride + c * 4, true);
    }
    return out;
  }
  if (acc.componentType === 5121) {
    const out = new Uint8Array(total);
    for (let i = 0; i < acc.count; i++) {
      for (let c = 0; c < compPerElem; c++) out[i * compPerElem + c] = view.getUint8(i * stride + c);
    }
    return out;
  }
  if (acc.componentType === 5120) {
    const out = new Int8Array(total);
    for (let i = 0; i < acc.count; i++) {
      for (let c = 0; c < compPerElem; c++) out[i * compPerElem + c] = view.getInt8(i * stride + c);
    }
    return out;
  }
  if (acc.componentType === 5122) {
    const out = new Int16Array(total);
    for (let i = 0; i < acc.count; i++) {
      for (let c = 0; c < compPerElem; c++) out[i * compPerElem + c] = view.getInt16(i * stride + c * 2, true);
    }
    return out;
  }
  throw new Error(`Unsupported glTF accessor componentType ${acc.componentType}`);
}

function buildGroupFromDoc(doc, buffers, options = {}) {
  validateGltfDocument(doc, buffers, options);

  const materials = (doc.materials ?? []).map((m) => {
    const pbr = m.pbrMetallicRoughness ?? {};
    const c = pbr.baseColorFactor ?? [0.65, 0.62, 0.58, 1];
    const emissive = m.emissiveFactor ?? [0, 0, 0];
    const emissiveStrength = m.extensions?.KHR_materials_emissive_strength?.emissiveStrength ?? 1;
    const isBlend = m.alphaMode === 'BLEND' || (c[3] !== undefined && c[3] < 0.99);
    return new THREE.MeshStandardMaterial({
      color: new THREE.Color().setRGB(c[0], c[1], c[2], THREE.LinearSRGBColorSpace),
      metalness: pbr.metallicFactor ?? 0.1,
      roughness: pbr.roughnessFactor ?? 0.65,
      emissive: new THREE.Color().setRGB(emissive[0], emissive[1], emissive[2], THREE.LinearSRGBColorSpace),
      emissiveIntensity: emissiveStrength,
      transparent: isBlend,
      opacity: c[3] ?? 1,
      side: m.doubleSided ? THREE.DoubleSide : THREE.FrontSide,
    });
  });
  const defaultMat = new THREE.MeshStandardMaterial({ color: 0x6f685f, metalness: 0.2, roughness: 0.7 });

  function buildMeshObject(meshDef) {
    const group = new THREE.Group();
    group.name = meshDef.name || 'mesh';
    for (const prim of meshDef.primitives ?? []) {
      const geo = new THREE.BufferGeometry();
      const pos = readAccessorArray(doc, buffers, prim.attributes.POSITION, { requireFloat: true });
      geo.setAttribute('position', new THREE.BufferAttribute(pos, 3));
      if (prim.attributes.NORMAL !== undefined) {
        const norm = readAccessorArray(doc, buffers, prim.attributes.NORMAL);
        geo.setAttribute('normal', new THREE.BufferAttribute(norm, 3));
      }
      if (prim.attributes.TEXCOORD_0 !== undefined) {
        const uv = readAccessorArray(doc, buffers, prim.attributes.TEXCOORD_0);
        geo.setAttribute('uv', new THREE.BufferAttribute(uv, 2));
      }
      if (prim.indices !== undefined) {
        const idx = readAccessorArray(doc, buffers, prim.indices);
        geo.setIndex(new THREE.BufferAttribute(idx, 1));
      }
      if (!geo.getAttribute('normal')) geo.computeVertexNormals();
      const mat = Number.isInteger(prim.material) ? (materials[prim.material] || defaultMat) : defaultMat;
      const mesh = new THREE.Mesh(geo, mat);
      mesh.castShadow = true;
      mesh.receiveShadow = true;
      group.add(mesh);
    }
    return group;
  }

  const root = new THREE.Group();
  const nodes = doc.nodes ?? [];

  function buildNode(nodeIdx) {
    const n = nodes[nodeIdx];
    const obj = new THREE.Group();
    obj.name = n?.name || `node_${nodeIdx}`;
    if (Array.isArray(n?.matrix) && n.matrix.length === 16) {
      const m = new THREE.Matrix4().fromArray(n.matrix);
      m.decompose(obj.position, obj.quaternion, obj.scale);
    } else {
      if (Array.isArray(n?.translation)) obj.position.fromArray(n.translation);
      if (Array.isArray(n?.rotation)) obj.quaternion.fromArray(n.rotation);
      if (Array.isArray(n?.scale)) obj.scale.fromArray(n.scale);
    }
    if (Number.isInteger(n?.mesh) && doc.meshes?.[n.mesh]) {
      obj.add(buildMeshObject(doc.meshes[n.mesh]));
    }
    for (const childIdx of n?.children ?? []) {
      obj.add(buildNode(childIdx));
    }
    return obj;
  }

  for (const rIdx of doc.scenes[0].nodes) {
    root.add(buildNode(rIdx));
  }
  return root;
}

function decodeEmbeddedBuffers(doc, maxBytes, requireInline = true) {
  const docBuffers = doc.buffers ?? [];
  if (!Array.isArray(docBuffers)) throw new Error('glTF buffers must be an array');
  return docBuffers.map((b, i) => {
    if (!isPlainObject(b)) throw new Error(`glTF buffer ${i} must be an object`);
    if (typeof b.uri !== 'string') {
      throw new Error(`glTF buffer ${i} missing URI`);
    }
    assertSafeUri(b.uri, { kind: 'buffer', allowDataUri: true });
    const m = b.uri.match(BUFFER_DATA_URI_RE);
    if (!m) {
      if (requireInline) {
        throw new Error(`buffer ${i} must use an embedded base64 data URI`);
      }
      return null;
    }
    return decodeBase64ToUint8(m[1], maxBytes);
  });
}

function parseGlbContainer(arrayBuffer, maxBytes = GLTF_LIMITS.MAX_GLTF_BYTES) {
  const bytes = arrayBuffer instanceof Uint8Array ? arrayBuffer : new Uint8Array(arrayBuffer);
  if (bytes.byteLength < 20) throw new Error('Invalid GLB: file too short');
  if (bytes.byteLength > maxBytes) {
    throw new Error(`GLB payload exceeds byte cap (${bytes.byteLength} > ${maxBytes})`);
  }
  const view = new DataView(bytes.buffer, bytes.byteOffset, bytes.byteLength);
  if (view.getUint32(0, true) !== GLB_MAGIC) throw new Error('Invalid GLB header');
  const version = view.getUint32(4, true);
  if (version !== 2) throw new Error(`Unsupported GLB version ${version}`);
  const declaredLen = view.getUint32(8, true);
  if (declaredLen < 20 || declaredLen > bytes.byteLength) {
    throw new Error(`Invalid GLB declared length (${declaredLen})`);
  }
  const jsonLen = view.getUint32(12, true);
  if (view.getUint32(16, true) !== CHUNK_JSON) throw new Error('Missing GLB JSON chunk');
  if (20 + jsonLen > declaredLen) throw new Error('GLB JSON chunk overruns container');
  const doc = JSON.parse(new TextDecoder().decode(bytes.subarray(20, 20 + jsonLen)));

  const binOff = 20 + jsonLen;
  let bin = null;
  if (binOff < declaredLen) {
    if (binOff + 8 > declaredLen) throw new Error('Truncated GLB BIN chunk header');
    const binLen = view.getUint32(binOff, true);
    if (view.getUint32(binOff + 4, true) !== CHUNK_BIN) throw new Error('Missing GLB BIN chunk');
    if (binOff + 8 + binLen > declaredLen) throw new Error('GLB BIN chunk overruns container');
    bin = bytes.subarray(binOff + 8, binOff + 8 + binLen);
  }
  return { doc, bin };
}

export function parseEmbeddedGltf(jsonText, options = {}) {
  const maxBytes = options.maxBytes ?? GLTF_LIMITS.MAX_GLTF_BYTES;
  if (typeof jsonText === 'string' && jsonText.length > maxBytes) {
    throw new Error(`glTF JSON text exceeds byte cap (${jsonText.length} > ${maxBytes})`);
  }
  const doc = typeof jsonText === 'string' ? JSON.parse(jsonText) : jsonText;
  const buffers = decodeEmbeddedBuffers(doc, maxBytes, true);
  return buildGroupFromDoc(doc, buffers, options);
}

export function parseGlb(arrayBuffer, options = {}) {
  const maxBytes = options.maxBytes ?? GLTF_LIMITS.MAX_GLTF_BYTES;
  const { doc, bin } = parseGlbContainer(arrayBuffer, maxBytes);
  return buildGroupFromDoc(doc, bin ? [bin] : [], options);
}

export function detectTextureBudget(env = globalThis) {
  const win = env?.window ?? env;
  const nav = env?.navigator;
  const width = typeof win?.innerWidth === 'number' ? win.innerWidth : 1280;
  const ua = typeof nav?.userAgent === 'string' ? nav.userAgent : '';
  const coarsePointer = typeof win?.matchMedia === 'function'
    ? Boolean(win.matchMedia('(pointer: coarse)')?.matches)
    : false;
  const isMobile = width <= 768 || coarsePointer || /Mobi|Android|iPhone|iPad|iPod/i.test(ua);
  const deviceMemory = typeof nav?.deviceMemory === 'number' ? nav.deviceMemory : null;
  const cores = typeof nav?.hardwareConcurrency === 'number' ? nav.hardwareConcurrency : null;
  const isLowEndMobile = isMobile && (
    (deviceMemory !== null && deviceMemory <= 3) ||
    (cores !== null && cores <= 4)
  );
  const maxTextureSize = isLowEndMobile
    ? GLTF_LIMITS.MAX_TEX_DIM_LOW_END_MOBILE
    : isMobile
      ? GLTF_LIMITS.MAX_TEX_DIM_MOBILE
      : GLTF_LIMITS.MAX_TEX_DIM_DESKTOP;
  const maxAnisotropy = isMobile ? 2 : 8;
  return { isMobile, isLowEndMobile, maxTextureSize, maxAnisotropy };
}

export function clampTextureImage(texture, maxDim, { createCanvas } = {}) {
  if (!texture || !texture.image || !Number.isFinite(maxDim) || maxDim <= 0) return false;
  const img = texture.image;
  const w = img.naturalWidth || img.width || 0;
  const h = img.naturalHeight || img.height || 0;
  if (w <= 0 || h <= 0 || (w <= maxDim && h <= maxDim)) return false;

  const scale = maxDim / Math.max(w, h);
  const tw = Math.max(1, Math.round(w * scale));
  const th = Math.max(1, Math.round(h * scale));

  let canvas = null;
  if (typeof createCanvas === 'function') {
    canvas = createCanvas(tw, th);
  } else if (typeof OffscreenCanvas !== 'undefined') {
    canvas = new OffscreenCanvas(tw, th);
  } else if (typeof document !== 'undefined' && typeof document.createElement === 'function') {
    canvas = document.createElement('canvas');
    canvas.width = tw;
    canvas.height = th;
  }
  if (!canvas) return false;

  const ctx = canvas.getContext?.('2d');
  if (!ctx || typeof ctx.drawImage !== 'function') return false;
  ctx.drawImage(img, 0, 0, tw, th);
  if (typeof img.close === 'function') {
    try { img.close(); } catch { /* ignore */ }
  }
  texture.image = canvas;
  texture.needsUpdate = true;
  return true;
}

export function enforceModelTextureBounds(root, options = {}) {
  const budget = detectTextureBudget();
  const maxTextureSize = options.maxTextureSize ?? budget.maxTextureSize;
  const maxAnisotropy = options.maxAnisotropy ?? budget.maxAnisotropy;
  const seenTextures = new Set();
  let resizedCount = 0;

  root?.traverse?.((obj) => {
    if (!obj.isMesh) return;
    const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
    for (const mat of mats) {
      if (!mat) continue;
      for (const slot of TEXTURE_SLOTS) {
        const tex = mat[slot];
        if (!tex || seenTextures.has(tex)) continue;
        seenTextures.add(tex);
        if (clampTextureImage(tex, maxTextureSize, options)) {
          resizedCount += 1;
        }
        if (typeof tex.anisotropy === 'number' && Number.isFinite(maxAnisotropy)) {
          tex.anisotropy = Math.min(Math.max(1, tex.anisotropy), maxAnisotropy);
        }
      }
    }
  });

  return { textureCount: seenTextures.size, resizedCount };
}

export function disposeObject3D(root, { skipTextures, skipMaterials } = {}) {
  if (!root) return { geometries: 0, materials: 0, textures: 0 };
  const geometries = new Set();
  const materials = new Set();
  const textures = new Set();
  const skipTex = skipTextures instanceof Set ? skipTextures : null;
  const skipMat = skipMaterials instanceof Set ? skipMaterials : null;

  root.traverse?.((obj) => {
    if (obj.geometry && typeof obj.geometry.dispose === 'function') {
      geometries.add(obj.geometry);
    }
    if (obj.material) {
      const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
      for (const mat of mats) {
        if (!mat) continue;
        if (!skipMat || !skipMat.has(mat)) {
          materials.add(mat);
        }
        for (const slot of TEXTURE_SLOTS) {
          const tex = mat[slot];
          if (tex && typeof tex.dispose === 'function' && (!skipTex || !skipTex.has(tex))) {
            textures.add(tex);
          }
        }
      }
    }
  });

  for (const tex of textures) {
    if (tex.image && typeof tex.image.close === 'function') {
      try { tex.image.close(); } catch { /* ignore */ }
    }
    tex.dispose();
  }
  for (const mat of materials) {
    mat.dispose();
  }
  for (const geo of geometries) {
    geo.dispose();
  }

  return { geometries: geometries.size, materials: materials.size, textures: textures.size };
}

export function estimateObjectMemoryBytes(root) {
  if (!root) return 0;
  const geometries = new Set();
  const textures = new Set();
  let bytes = 0;

  root.traverse?.((obj) => {
    if (obj.geometry && !geometries.has(obj.geometry)) {
      geometries.add(obj.geometry);
      const attrs = obj.geometry.attributes ?? {};
      for (const attr of Object.values(attrs)) {
        bytes += attr?.array?.byteLength ?? 0;
      }
      if (obj.geometry.index?.array) {
        bytes += obj.geometry.index.array.byteLength;
      }
    }
    if (obj.material) {
      const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
      for (const mat of mats) {
        if (!mat) continue;
        for (const slot of TEXTURE_SLOTS) {
          const tex = mat[slot];
          if (!tex || textures.has(tex)) continue;
          textures.add(tex);
          const w = tex.image?.naturalWidth || tex.image?.width || 0;
          const h = tex.image?.naturalHeight || tex.image?.height || 0;
          if (w > 0 && h > 0) {
            // RGBA8 + ~33% mipmap chain
            bytes += Math.ceil(w * h * 4 * 1.33);
          }
        }
      }
    }
  });

  return bytes;
}

export async function fetchBoundedBytes(url, options = {}) {
  assertSafeUri(url, { kind: 'asset', allowDataUri: false });
  const timeoutMs = options.timeoutMs ?? GLTF_LIMITS.FETCH_TIMEOUT_MS;
  const maxBytes = options.maxBytes ?? GLTF_LIMITS.MAX_GLTF_BYTES;
  const fetchImpl = options.fetchImpl ?? globalThis.fetch;
  if (typeof fetchImpl !== 'function') {
    throw new Error('fetch is not available');
  }

  const controller = new AbortController();
  let timedOut = false;
  const timer = setTimeout(() => {
    timedOut = true;
    controller.abort(new Error(`glTF fetch timed out after ${timeoutMs}ms`));
  }, timeoutMs);

  try {
    const res = await fetchImpl(url, { signal: controller.signal, credentials: 'same-origin' });
    if (!res.ok) throw new Error(`HTTP ${res.status} for ${url}`);

    const clHeader = res.headers?.get?.('content-length');
    if (clHeader !== null && clHeader !== undefined && clHeader !== '') {
      const cl = Number(clHeader);
      if (Number.isFinite(cl) && cl > maxBytes) {
        controller.abort();
        throw new Error(`glTF response exceeds byte cap (${cl} > ${maxBytes})`);
      }
    }

    if (res.body && typeof res.body.getReader === 'function') {
      const reader = res.body.getReader();
      const chunks = [];
      let total = 0;
      try {
        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          if (!value) continue;
          const chunk = value instanceof Uint8Array ? value : new Uint8Array(value);
          total += chunk.byteLength;
          if (total > maxBytes) {
            await reader.cancel().catch(() => {});
            controller.abort();
            throw new Error(`glTF payload exceeds byte cap (> ${maxBytes} bytes)`);
          }
          chunks.push(chunk);
        }
      } finally {
        reader.releaseLock?.();
      }
      const out = new Uint8Array(total);
      let offset = 0;
      for (const c of chunks) {
        out.set(c, offset);
        offset += c.byteLength;
      }
      return out;
    }

    const ab = await res.arrayBuffer();
    if (ab.byteLength > maxBytes) {
      throw new Error(`glTF payload exceeds byte cap (${ab.byteLength} > ${maxBytes})`);
    }
    return new Uint8Array(ab);
  } catch (err) {
    if (timedOut) {
      throw new Error(`glTF fetch timed out after ${timeoutMs}ms for ${url}`);
    }
    throw err;
  } finally {
    clearTimeout(timer);
  }
}

function baseDirOfUrl(url) {
  const pathOnly = url.split(/[?#]/, 1)[0];
  const idx = pathOnly.lastIndexOf('/');
  return idx >= 0 ? pathOnly.slice(0, idx + 1) : '';
}

export async function loadPartModel(url, options = {}) {
  const maxBytes = options.maxBytes ?? GLTF_LIMITS.MAX_GLTF_BYTES;
  const bytes = await fetchBoundedBytes(url, options);
  const isGlb =
    (bytes.byteLength >= 4 && new DataView(bytes.buffer, bytes.byteOffset, 4).getUint32(0, true) === GLB_MAGIC) ||
    url.toLowerCase().split(/[?#]/, 1)[0].endsWith('.glb');

  let doc;
  let validatedBuffers;
  let rawText = null;

  if (isGlb) {
    const parsed = parseGlbContainer(bytes, maxBytes);
    doc = parsed.doc;
    validatedBuffers = parsed.bin ? [parsed.bin] : [];
    validateGltfDocument(doc, validatedBuffers, { maxBytes });
  } else {
    rawText = new TextDecoder().decode(bytes);
    doc = JSON.parse(rawText);
    validatedBuffers = decodeEmbeddedBuffers(doc, maxBytes, false);
    validateGltfDocument(doc, validatedBuffers, { maxBytes });
  }

  if (typeof THREE.GLTFLoader === 'function' && typeof document !== 'undefined' && options.useFallback !== true) {
    const loader = new THREE.GLTFLoader();
    const basePath = baseDirOfUrl(url);
    const payload = isGlb
      ? bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength)
      : rawText;
    const gltf = await loader.parseAsync(payload, basePath);
    const root = gltf.scene || new THREE.Group();
    root.traverse((obj) => {
      if (obj.isMesh) {
        obj.castShadow = true;
        obj.receiveShadow = true;
        const mats = Array.isArray(obj.material) ? obj.material : [obj.material];
        for (const mat of mats) {
          if (mat && mat.isMeshStandardMaterial) {
            mat.envMapIntensity = 1.15;
          }
        }
      }
    });
    enforceModelTextureBounds(root, options);
    return root;
  }

  if (!isGlb && validatedBuffers.some((b) => b === null)) {
    throw new Error('Fallback glTF loader requires embedded base64 buffers');
  }
  return buildGroupFromDoc(doc, validatedBuffers, { maxBytes });
}
