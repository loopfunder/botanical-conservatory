# Quality Floor: Glasshouse: The Botanical Conservatory

Every specimen bay is checked deterministically in pure Node (`tools/desk-check/bay-part.mjs`) inside a network-free Node 22 sandbox, scored on the 100-point PBR rubric (`tools/gauntlet-rubric.mjs`), and evaluated on Rung 3 via Modal L4 4-view Cycles renders and a 3-judge visual jury (median score ≥ 0.70).

## Tier budgets (`6 m × 6 m · H ≤ 8.5 m`)

| Tier | Effort | Points | Height band | Unique triangles | Min parts | Min PBR mats | Min baked textures | Min surface area |
|---|---|---|---|---|---|---|---|---|
| `starter` | ~25 min | 2 | 1.2 to 8.5 m | 2,000 to 25,000 | 3 | 3 | 2 | 12 m² |
| `standard` | ~40 min | 4 | 1.5 to 8.5 m | 4,000 to 45,000 | 4 | 3 | 2 | 20 m² |
| `showcase` | ~65 min | 6 | 2.5 to 8.5 m | 8,000 to 65,000 | 6 | 4 | 2 | 32 m² |

## Shared hard checks

- **Footprint & clearance**: fits cleanly inside `X [-3.0, +3.0] m`, `Z [-3.0, +3.0] m`, `Y [0.0, 8.5] m`.
- **Floor seating & connectivity**: minimum Y rests within 20 mm of `Y = 0.0 m` (Blender `Z = 0.0 m`), and every welded triangle island connects to the floor or a grounded island within 5 mm (no floating leaves, blooms, or urns).
- **Baked PBR textures**: realistic, non-pastel Victorian botanical materials (weathered cast iron, mossy limestone, terracotta, wet basalt, unlacquered brass, organic foliage and bark) with at least 2 embedded PBR maps (albedo + roughness/normal).
- **Organic curvature floor**: at least 20%–24% of surface area with off-axis normals (> 5° from X/Y/Z) and at least 24–32 distinct face normal directions.
