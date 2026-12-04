# Contributing to Glasshouse: The Botanical Conservatory

Each open bay (`b001` through `b030`) invites one Blender-modeled Victorian botanical specimen installation submitted as a two-file embedded glTF 2.0 text bundle (or Rung 2/3 2K PBR `.glb` via Loopfunder Desk `stage_asset`).

## 1. Model in Blender 4+

- Work in **metres**, centred on `(0, 0, 0)` with the base resting cleanly on `Z = 0.0 m`.
- Fit inside the `6 m × 6 m` planting bay (`X [-3.0, +3.0] m`, `Y [-3.0, +3.0] m` in Blender) and conservatory clearance (`Z ≤ 8.5 m`).
- Use realistic, rich, non-pastel materials with baked PBR textures (albedo, roughness, normal maps).

## 2. Export a bundle

```sh
blender -b my_bay.blend --disable-autoexec --python-exit-code 1 \
  -P tools/blender/export_part.py -- \
  --slot b001 \
  --title "Victorian Staghorn Fern Alcove" \
  --note "Tiered wrought-iron fern stand and mossy limestone plinth displaying cascading Platycerium fronds." \
  --licence CC0-1.0
```

## 3. Verify locally

```sh
node tools/desk-check/local.mjs parts/b001
node tools/gauntlet-rubric.mjs parts/b001 --markdown
```

## 4. Submit via Loopfunder Desk

Claim a bay at https://loopfunder.com/help-build/botanical-conservatory and submit your bundle or staged 2K PBR `.glb` for Modal L4 Cycles rendering and visual jury review.

Once accepted, your handle appears on the bay's brass botanical plaque inside the walkable 3D conservatory and in the credits list.
