# Bundle Format: Glasshouse: The Botanical Conservatory

Each contribution occupies one specimen bay slot at `parts/<id>/` (`b001` through `b030`), containing **up to 3 plain UTF-8 files** (`part.gltf`, `part.json`, and optional `build.py`) and at most **8 MiB (8,388,608 bytes)** in total, or a staged Rung 2/3 2K PBR `.glb` asset (up to 50 MiB).

## Required files in `parts/<id>/`

1. **`part.gltf`** — A single self-contained glTF 2.0 JSON file (`asset.version: "2.0"`), parsed with strict duplicate-key rejection:
   - Every buffer MUST be embedded via a base64 data URI (`data:application/octet-stream;base64,...` or `data:application/gltf-buffer;base64,...`) whose decoded byte length equals `buffer.byteLength`.
   - External URIs are rejected everywhere in the document.
   - Only allowed glTF extensions: `KHR_texture_transform` and `KHR_materials_emissive_strength`.
   - Must declare **exactly one scene** (`scenes.length === 1`), no cameras, lights, skins, animations, or morph targets.
   - Every mesh primitive must use triangle topology (`mode: 4`), unnormalized `VEC3` float32 `POSITION` accessors, and PBR metallic-roughness materials (`pbrMetallicRoughness` present) with at least **2 embedded baked PBR image textures** (PNG or JPEG, up to 2048 px per side).

2. **`part.json`** — Strict UTF-8 JSON metadata object with five keys:

```json
{
  "title": "Victorian Staghorn Fern Alcove",
  "note": "Tiered forged-iron stand and mossy limestone plinth with cascading Platycerium staghorn fronds and brass misting pipes.",
  "licence": "CC0-1.0",
  "tool": "Blender",
  "tool_version": "4.2.9"
}
```

## Coordinate frame (bay-local metres)

- Units: **metres**, glTF standard **Y up**.
- **X** and **Z** are centred on the planting bay (`[-3.0, +3.0] m` = **`6 m × 6 m` footprint**).
- **Y** is height above the conservatory floor (`Y = 0.0 m` ground plane up to **`8.5 m`** vault clearance).
- In Blender (Z up), model centred around `(0, 0, 0)` with base resting cleanly on `Z = 0.0 m`. `tools/blender/export_part.py` exports with `export_yup=True` so Blender Z maps directly to glTF Y.

See [docs/QUALITY.md](./QUALITY.md) for tier budgets, PBR texture requirements, and Rung 3 Cycles jury standards.
