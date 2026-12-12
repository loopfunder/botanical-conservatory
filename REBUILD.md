# Rebuild Glasshouse: The Botanical Conservatory in Blender

Extract the whole ZIP and work from its top folder. Use Blender 5.3.0 for the examples. Review Python source before running it. The commands use local files and write previews to separate paths. Choose an unused output name if you have run a command before.

Use the runner for b010, b021 and b027. The scripts for b001 through b004 have their own exporters. The rockery in b009 keeps its original glTF as a separate, credited source. See [the rockery notes](docs/ROCKERY.md) for its licence, changes and input hash.

## Build b010

```sh
blender -b --factory-startup --disable-autoexec --offline-mode --threads 2 \
  --python-exit-code 1 -P tools/build_part.py -- parts/b010 --out b010-preview.gltf
```

## Export a bay with its own builder

```sh
blender -b --factory-startup --disable-autoexec --offline-mode --threads 2 \
  --python-exit-code 1 -P parts/b001/build.py -- --out b001-preview.gltf
```

## Recreate the rockery

```sh
blender -b --factory-startup --disable-autoexec --offline-mode --threads 2 \
  --python-exit-code 1 -P tools/refine_agave.py -- --input tools/rockery/original.gltf --out b009-preview.gltf
```

The local scene runner adapts the [Loopfunder blender-10k exporter](https://github.com/loopfunder/blender-10k/blob/main/tools/build_part.py) under Apache 2.0. It uses this project’s example slot and requires no second checkout.

The [source inventory](tools/blender-sources.json) lists the shared inputs. Keep the original metadata and the maker credits in CREDITS.txt and catalog.json. Preserve the licence and identify your changes when sharing a modified model.
