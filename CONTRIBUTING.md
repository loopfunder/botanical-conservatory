# Contributing to Glasshouse: The Botanical Conservatory

Choose one open bay (`b001` through `b030`). Submit the [embedded glTF bundle](docs/FORMAT.md) in `parts/<id>/` with `part.gltf`, `part.json` and an optional `build.py`. The full bundle may be up to 8 MiB.

## 1. Model in Blender 4+

- Work in **metres**, centred on `(0, 0, 0)` with the base resting cleanly on `Z = 0.0 m`.
- Fit inside the `6 m × 6 m` planting bay (`X [-3.0, +3.0] m`, `Y [-3.0, +3.0] m` in Blender) and conservatory clearance (`Z ≤ 8.5 m`).
- Use realistic, rich, non-pastel materials with baked PBR textures (albedo, roughness, normal maps).

## 2. Export a bundle

Replace `b001` with your claimed slot in every command. The exporter writes directly to `parts/<id>/` and replaces files there.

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

Claim a bay at https://loopfunder.com/help-build/botanical-conservatory and send the checked bundle for review. Keep binary GLB exports outside the submission folder.

Once accepted, your handle appears on the bay's brass botanical plaque inside the walkable 3D conservatory and in the credits list.
