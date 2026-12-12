// Spatial architecture and 30-bay floorplan for Glasshouse: The Botanical Conservatory.
// Pure ESM module (no DOM or Three.js dependencies) shared by Node build tools and the 3D viewer.

export const CONSERVATORY = {
  naveHalfWidth: 11.2,
  naveWallHeight: 8.8,
  naveVaultCrown: 15.2,
  naveHalfLength: 64.0,
  aisleHalfWidth: 3.6,
  rotundaRadius: 16.6,
  rotundaDrumHeight: 11.4,
  rotundaDomeCrown: 21.8,
  rotundaCupolaCrown: 25.6,
  baySize: 6.0,
  bayMaxHeight: 8.5,
  bayPitchZ: 7.6,
};

export const WINGS = [
  'Palm Nave',
  'Fernery Wing',
  'Rotunda Alcove',
  'Orchid Gallery',
  'Arid Pavilion',
];

// Physical coordinates (metres, glTF Y-up) and inward-facing yaw (radians) for all 30 bays.
// South Entrance is at Z = +64 m; walking north moves along -Z through the central Octagonal Palm
// Rotunda at Z = 0 to the North Sun-Apse at Z = -64 m.
const BAY_SLOTS = [
  // Palm Nave (South Nave, rows 1-3: Z = +57.5, +49.9, +42.3)
  { id: 'b002', wing: 'Palm Nave', x: -7.2, z: 57.5, facing: Math.PI / 2, side: 'west', order: 1 },
  { id: 'b008', wing: 'Palm Nave', x: 7.2, z: 57.5, facing: -Math.PI / 2, side: 'east', order: 2 },
  { id: 'b011', wing: 'Palm Nave', x: -7.2, z: 49.9, facing: Math.PI / 2, side: 'west', order: 3 },
  { id: 'b012', wing: 'Palm Nave', x: 7.2, z: 49.9, facing: -Math.PI / 2, side: 'east', order: 4 },
  { id: 'b013', wing: 'Palm Nave', x: -7.2, z: 42.3, facing: Math.PI / 2, side: 'west', order: 5 },
  { id: 'b014', wing: 'Palm Nave', x: 7.2, z: 42.3, facing: -Math.PI / 2, side: 'east', order: 6 },

  // Fernery Wing (South Mid-Nave approaching Rotunda, rows 4-6: Z = +34.7, +27.1, +19.5)
  { id: 'b001', wing: 'Fernery Wing', x: -7.2, z: 34.7, facing: Math.PI / 2, side: 'west', order: 7 },
  { id: 'b004', wing: 'Fernery Wing', x: 7.2, z: 34.7, facing: -Math.PI / 2, side: 'east', order: 8 },
  { id: 'b007', wing: 'Fernery Wing', x: -7.2, z: 27.1, facing: Math.PI / 2, side: 'west', order: 9 },
  { id: 'b015', wing: 'Fernery Wing', x: 7.2, z: 27.1, facing: -Math.PI / 2, side: 'east', order: 10 },
  { id: 'b016', wing: 'Fernery Wing', x: -7.2, z: 19.5, facing: Math.PI / 2, side: 'west', order: 11 },
  { id: 'b017', wing: 'Fernery Wing', x: 7.2, z: 19.5, facing: -Math.PI / 2, side: 'east', order: 12 },

  // Rotunda Alcove (6 octagonal bays ringing the Palm Dome fountain at R = 12.6 m)
  { id: 'b003', wing: 'Rotunda Alcove', x: -8.91, z: 8.91, facing: Math.PI * 0.75, side: 'west', order: 13 },
  { id: 'b010', wing: 'Rotunda Alcove', x: 8.91, z: 8.91, facing: -Math.PI * 0.75, side: 'east', order: 14 },
  { id: 'b018', wing: 'Rotunda Alcove', x: -12.6, z: 0.0, facing: Math.PI / 2, side: 'west', order: 15 },
  { id: 'b019', wing: 'Rotunda Alcove', x: 12.6, z: 0.0, facing: -Math.PI / 2, side: 'east', order: 16 },
  { id: 'b020', wing: 'Rotunda Alcove', x: -8.91, z: -8.91, facing: Math.PI * 0.25, side: 'west', order: 17 },
  { id: 'b021', wing: 'Rotunda Alcove', x: 8.91, z: -8.91, facing: -Math.PI * 0.25, side: 'east', order: 18 },

  // Orchid Gallery (North Mid-Nave, rows 7-9: Z = -19.5, -27.1, -34.7)
  { id: 'b005', wing: 'Orchid Gallery', x: -7.2, z: -19.5, facing: Math.PI / 2, side: 'west', order: 19 },
  { id: 'b022', wing: 'Orchid Gallery', x: 7.2, z: -19.5, facing: -Math.PI / 2, side: 'east', order: 20 },
  { id: 'b023', wing: 'Orchid Gallery', x: -7.2, z: -27.1, facing: Math.PI / 2, side: 'west', order: 21 },
  { id: 'b024', wing: 'Orchid Gallery', x: 7.2, z: -27.1, facing: -Math.PI / 2, side: 'east', order: 22 },
  { id: 'b025', wing: 'Orchid Gallery', x: -7.2, z: -34.7, facing: Math.PI / 2, side: 'west', order: 23 },
  { id: 'b026', wing: 'Orchid Gallery', x: 7.2, z: -34.7, facing: -Math.PI / 2, side: 'east', order: 24 },

  // Arid Pavilion (North Sun-Apse, rows 10-12: Z = -42.3, -49.9, -57.5)
  { id: 'b006', wing: 'Arid Pavilion', x: -7.2, z: -42.3, facing: Math.PI / 2, side: 'west', order: 25 },
  { id: 'b009', wing: 'Arid Pavilion', x: 7.2, z: -42.3, facing: -Math.PI / 2, side: 'east', order: 26 },
  { id: 'b027', wing: 'Arid Pavilion', x: -7.2, z: -49.9, facing: Math.PI / 2, side: 'west', order: 27 },
  { id: 'b028', wing: 'Arid Pavilion', x: 7.2, z: -49.9, facing: -Math.PI / 2, side: 'east', order: 28 },
  { id: 'b029', wing: 'Arid Pavilion', x: -7.2, z: -57.5, facing: Math.PI / 2, side: 'west', order: 29 },
  { id: 'b030', wing: 'Arid Pavilion', x: 7.2, z: -57.5, facing: -Math.PI / 2, side: 'east', order: 30 },
];

const BY_ID = new Map(BAY_SLOTS.map((s) => [s.id, s]));

export function bayPlacement(id) {
  return BY_ID.get(id) ?? null;
}

export function allBayPlacements() {
  return BAY_SLOTS;
}

export function bayNumber(id) {
  const m = typeof id === 'string' && id.match(/^b(\d{3})$/);
  return m ? Number(m[1]) : null;
}

export function wingAtZ(z) {
  if (z > 38.5) return 'Palm Nave';
  if (z > 14.5) return 'Fernery Wing';
  if (z >= -14.5) return 'Rotunda Alcove';
  if (z >= -38.5) return 'Orchid Gallery';
  return 'Arid Pavilion';
}

// A centered model sits 4 cm above the bay floor. Keep the glasshouse aisle
// in front of it and leave the bottom edge clear for the caption.
export function frameBay(item, aspect, fov = 52) {
  const place = bayPlacement(item.id);
  const [w, h, d] = item.geometry?.bounds?.extent ?? [CONSERVATORY.baySize, 5.4, CONSERVATORY.baySize];
  const rotunda = place.wing === 'Rotunda Alcove';
  const rad = Math.PI / 180;
  const yaw = (rotunda ? -9 : 8) * rad;
  const elevation = (h < 0.7 * Math.max(w, d) ? 34 : 20) * rad;
  const tanY = Math.tan(fov * rad / 2);
  let radius = 3;
  for (const x of [-w / 2, w / 2]) for (const y of [-h / 2, h / 2]) for (const z of [-d / 2, d / 2]) {
    const forward = x * Math.sin(yaw) + z * Math.cos(yaw);
    const depth = forward * Math.cos(elevation) + y * Math.sin(elevation);
    const horizontal = x * Math.cos(yaw) - z * Math.sin(yaw);
    const vertical = y * Math.cos(elevation) - forward * Math.sin(elevation);
    radius = Math.max(radius, depth + Math.max(
      Math.abs(horizontal) / (tanY * aspect * 0.92),
      Math.abs(vertical) / (tanY * 0.82),
    ));
  }
  return {
    target: [place.x, h / 2 + 0.04, place.z],
    theta: place.facing + yaw,
    phi: Math.PI / 2 - elevation,
    radius,
  };
}
