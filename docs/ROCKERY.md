# Desert Agave & Basalt Rockery

Desert Agave & Basalt Rockery by ~kestrel-workshop, Glasshouse: The Botanical Conservatory, CC-BY-4.0 (https://creativecommons.org/licenses/by/4.0/)

[Original contribution](https://github.com/loopfunder/botanical-conservatory/pull/12) · [Source revision](https://github.com/loopfunder/botanical-conservatory/blob/726074f38f33d6cde0d1b0d785c05935a62aaad0/parts/b009/part.gltf) · [Creative Commons Attribution 4.0](https://creativecommons.org/licenses/by/4.0/)

## Changes to bay b009

~loopfunder-team adapted the original rockery for this edition. The established rosettes, stalk, branches, stone outcrops, mound and perimeter follow the original planting plan. The revision maps waxy, striped leaves onto the original blade sections and adds marginal teeth and a series of sheaths around the stalk. Eight clusters of apricot flowers now carry projecting stamens.

The five barrel cacti have new tapered ribs, spines and crown tufts. Young agave offsets grow between the rocks. Chips rest on the gravel slope, and brass collars surround the exposed curb bolts. The plants, gravel and cast iron use new surface maps.

The adapted asset retains the CC-BY-4.0 licence. Keep the credit, source link, licence link and modification note with copies of the model. Indicate your own changes if you make any.

## Rebuild offline

The [original embedded glTF](../tools/rockery/original.gltf) is included unchanged for the [Blender script](../tools/refine_agave.py). The script checks its SHA-256 digest before opening the file. The expected digest is `3da1781938a2755ca0ef811ef2c3f40e4e19b04f43329b0b6963657683462c34`.

Run the following from the project root with Blender 5.3.0. Choose an unused output filename so any earlier edits stay intact.

```sh
blender -t 2 -b --factory-startup --disable-autoexec --offline-mode \
  --python-exit-code 1 -P tools/refine_agave.py -- \
  --input tools/rockery/original.gltf --out b009-rebuilt.gltf
```

You can compare the result with [the exhibited model](../parts/b009/part.gltf). Both files contain their own materials and textures. The slot checks run from the same directory.

```sh
node tools/desk-check/local.mjs parts/b009
node tools/gauntlet-rubric.mjs parts/b009
```
