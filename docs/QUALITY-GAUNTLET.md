# Rung 2/3 Botanical Quality Gauntlet — Glasshouse: The Botanical Conservatory

Every new specimen bay (`b001` through `b030`, Starter, Standard, and Showcase) must pass both `desk-check` (including at least 2 embedded PBR textures) and the two-pass **Visual Quality Gauntlet** before submission:

1. **Realistic, Non-Pastel Victorian Botanical Materials (Hard Requirement):**
   - **Never use flat untextured colors or pastel/toy palettes** (no neon lime, candy pink, chalky white plastic, or unweathered uniform primitives).
   - Build with **grounded conservatory palettes**: dark wrought iron (`#282c30`), weathered terracotta and kiln-fired clay (`#8d4c34`), mossy limestone plinths (`#8d887b`), verdigris copper and oiled brass misting hardware (`#496b5e` / `#8f7140`), damp humus soil (`#2d241c`), and layered deep botanical greens (`#254427` to `#4a6b36`) with organic leaf-vein variation.
   - Embed **Cycles-baked PBR textures** (`BaseColor` with ambient occlusion and organic variation, `Roughness` separating damp foliage/stone from cast iron and brass, and `Normal` relief — zero external URIs).
2. **Real Botanical Craft & Bay Proportions:**
   - Model in bay-local metres (`6 m × 6 m` footprint, `X` and `Z` in `[-3.0, +3.0] m`, height up to `8.5 m`, grounded cleanly at `Y = 0.0 m`).
   - Combine structural beds, stone curbs, iron trellises, planters, brass irrigation pipes, and layered asymmetric foliage canopies — never floating spheres or stacked smooth cylinders.
3. **Pass 1 — Build & 4-View Cycles Lookdev:**
   - Run `node tools/gauntlet-render.mjs parts/<id>` and `node tools/gauntlet-rubric.mjs parts/<id>` (target `>= 85/100`).
   - Render the 4-view Cycles contact sheet (`gauntlet-hero.jpg`, `gauntlet-opposite.jpg`, `gauntlet-low.jpg`, `gauntlet-top.jpg`, and `gauntlet-contact.jpg`) under the `sunlit_conservatory` preset (`AgX - Medium High Contrast`).
4. **Critique & Pass 2 — Refine Until It Reads Like a Real Conservatory Bay:**
   - Inspect all four views for floating stems or planters, backward faces, chalky/pastel materials, plastic sheen, or blocky silhouettes.
   - Fix every flaw, deepen material weathering and contrast, re-render all four views, and confirm `node tools/desk-check/local.mjs parts/<id>` prints `ACCEPTED` before submitting.
