# Glasshouse: The Botanical Conservatory

A walkable Victorian iron-and-glass botanical conservatory built bay by bay in Blender.

- **Walk the live 3D glasshouse:** https://loopfunder.github.io/botanical-conservatory/
- **Claim an open bay on Loopfunder:** https://loopfunder.com/help-build/botanical-conservatory
- **Bundle format:** [docs/FORMAT.md](./docs/FORMAT.md)
- **Quality floor:** [docs/QUALITY.md](./docs/QUALITY.md)
- **Contributing guide:** [CONTRIBUTING.md](./CONTRIBUTING.md)

[**How a plant fills a room**](docs/CRAFT.md) pairs three planting studies with their original models.

[**The lotus court**](docs/SCENE.md) · 6 models in one scene, with maker credits and original files.

## Structure

Thirty symmetrical `6 m × 6 m` specimen bays (`b001` through `b030`, height `≤ 8.5 m`) line the central herringbone travertine promenade and ring the soaring Octagonal Palm Rotunda across five wings:

- **Palm Nave** (`b002`, `b008`, `b011`–`b014`)
- **Fernery Wing** (`b001`, `b004`, `b007`, `b015`–`b017`)
- **Rotunda Alcove** (`b003`, `b010`, `b018`–`b021`)
- **Orchid Gallery** (`b005`, `b022`–`b026`)
- **Arid Pavilion** (`b006`, `b009`, `b027`–`b030`)

Every accepted specimen bay passes a deterministic Node 22 sandbox geometry check (`tools/desk-check/bay-part.mjs`), PBR quality rubric (`tools/gauntlet-rubric.mjs`), and Modal L4 Cycles 4-view visual jury.

## Local checks

```sh
npm test
node tools/desk-check/local.mjs parts/b001
node tools/gauntlet-rubric.mjs parts/b001 --markdown
```

## Licences

- Code: Apache-2.0 ([LICENSE](./LICENSE))
- Specimen bays & visual assets: CC0-1.0 or CC-BY-4.0 ([LICENSE-ASSETS](./LICENSE-ASSETS))

## Use these specimen bays

Each built piece is CC0-1.0 or CC-BY-4.0, given per piece; pieces under a licence other than CC0-1.0 require credit. To build with them:

- Instructions for an agent or developer: https://loopfunder.github.io/botanical-conservatory/use.txt
- The catalogue of built pieces (titles, makers, sizes, and `.gltf`, `.glb`, and `.usdz` URLs with SHA-256 hashes): https://loopfunder.github.io/botanical-conservatory/catalog.json

Rebuild the catalogue and the release zip locally:

```sh
node tools/remix/build-formats.mjs --out dist/formats --usdz --verify
node tools/remix/build-catalog.mjs --site dist/formats --out dist/formats/catalog.json --served gltf,glb,usdz
node tools/remix/build-release.mjs --usdz --verify
```
