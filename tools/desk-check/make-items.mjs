// Generates the 30 curated botanical specimen bay tickets in desk/items/b001.json..b030.json.
import { mkdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { bayPlacement, CONSERVATORY } from '../../src/conservatory-layout.js';

const ROOT = fileURLToPath(new URL('../..', import.meta.url));
const ITEMS_DIR = join(ROOT, 'desk/items');

const TIER_SPEC = {
  starter: {
    points: 2,
    effort: { minutes: 25, model: 'standard', label: 'starter bay' },
    min_triangles: 2000,
    max_triangles: 25000,
    min_parts: 3,
    min_materials: 3,
    min_textures: 2,
    min_surface_area_m2: 12,
    min_extent_m: [1.8, 1.2, 1.8],
    min_off_axis_area_share: 0.20,
    min_distinct_normals: 24,
    min_distance: 0.05,
    height_band: { min_m: 1.2, max_m: 8.5 },
  },
  standard: {
    points: 4,
    effort: { minutes: 40, model: 'standard', label: 'standard bay' },
    min_triangles: 4000,
    max_triangles: 45000,
    min_parts: 4,
    min_materials: 3,
    min_textures: 2,
    min_surface_area_m2: 20,
    min_extent_m: [2.4, 1.5, 2.4],
    min_off_axis_area_share: 0.22,
    min_distinct_normals: 28,
    min_distance: 0.05,
    height_band: { min_m: 1.5, max_m: 8.5 },
  },
  showcase: {
    points: 6,
    effort: { minutes: 65, model: 'heavy', label: 'showcase bay' },
    min_triangles: 8000,
    max_triangles: 65000,
    min_parts: 6,
    min_materials: 4,
    min_textures: 2,
    min_surface_area_m2: 32,
    min_extent_m: [3.0, 2.5, 3.0],
    min_off_axis_area_share: 0.24,
    min_distinct_normals: 32,
    min_distance: 0.06,
    height_band: { min_m: 2.5, max_m: 8.5 },
  },
};

export const BAYS = [
  {
    id: 'b001', tier: 'starter', family: 'fern-alcove',
    title: 'Victorian Staghorn Fern Alcove',
    summary: 'Tiered cast-iron fern stand and weathered mossy limestone plinth displaying cascading Platycerium staghorn fronds mounted on charred cedar slabs with brass misting nozzles.',
    why: 'Combines sculpted forked fronds, mossy stone curb work, and dark wrought-iron scrollwork in a compact bay.',
    prompt_detail: 'Weathered limestone plinth, forged dark-iron stand, charred cedar mounts, lush forked Platycerium fronds, and brass mist pipes.',
  },
  {
    id: 'b002', tier: 'starter', family: 'tropical-palm',
    title: 'Giant Bird-of-Paradise Pavilion',
    summary: 'Clumping Strelitzia nicolai paddle-shaped split leaves and dark-blue-and-white crane bracts rising from a fluted octagonal terracotta planter with bronze bracing.',
    why: 'Broad curved leaf blades with natural wind-splits read crisply under sunlit glasshouse shadows.',
    prompt_detail: 'Fluted octagonal terracotta urn, damp soil bed, arching Strelitzia stalks, split paddle leaves, and bronze support ring.',
  },
  {
    id: 'b003', tier: 'starter', family: 'bonsai-basin',
    title: 'Ancient Japanese Black Pine Bonsai Basin',
    summary: 'Gnarled Pinus thunbergii windswept trunk with layered needle pads planted in a wide dark stoneware basin atop a carved granite pedestal and raked river-gravel tray.',
    why: 'Sculpted bark grain, stone pedestal bevels, and layered foliage pads showcase high-craft organic modeling.',
    prompt_detail: 'Carved granite pedestal, dark glazed stoneware bonsai tray, twisted pine trunk with rough bark, and dense needle clouds.',
  },
  {
    id: 'b004', tier: 'starter', family: 'hanging-arbour',
    title: 'Nepenthes Hanging Pitcher Arbour',
    summary: 'Arched Victorian wrought-iron pergola suspending copper wire baskets of mottled crimson-and-olive Nepenthes pitcher plants over damp moss-lined slate drip troughs.',
    why: 'Swept iron ribs framing suspended botanical pitchers deliver strong silhouette and vertical layering.',
    prompt_detail: 'Dark iron arch frame, suspended woven copper baskets, curling tendrils with speckled pitchers, and wet slate catch basin.',
  },
  {
    id: 'b005', tier: 'starter', family: 'wardian-terrarium',
    title: 'White Moth Orchid Glass Terrarium',
    summary: 'Faceted leaded-brass Wardian glass display case on turned cast-iron legs housing arching white Phalaenopsis orchid sprays rooted in mossy driftwood bark.',
    why: 'Pairs crisp Victorian glass-and-brass joinery with delicate sculpted orchid petals and aerial roots.',
    prompt_detail: 'Turned cast-iron table base, faceted brass-framed glass cloche, mossy driftwood log, and arching moth orchid blooms.',
  },
  {
    id: 'b006', tier: 'starter', family: 'mediterranean-court',
    title: 'Mediterranean Olive & Terracotta Court',
    summary: 'Sculptural twisted Olea europaea olive tree in a banded Tuscan terracotta urn surrounded by rosemary herb planters, warm limestone cobbles, and weathered copper watering cans.',
    why: 'Silvery-sage olive canopy against warm terracotta and limestone creates grounded, non-pastel sunlit contrast.',
    prompt_detail: 'Knotted olive trunk, banded Tuscan terracotta urn, rosemary pots, limestone flags, and aged copper watering can.',
  },
  {
    id: 'b007', tier: 'standard', family: 'tree-fern-grotto',
    title: 'Tasmanian Tree Fern & Moss Grotto',
    summary: 'Twin fibrous-trunked Dicksonia antarctica tree ferns unfurling wide lacy frond crowns above a terraced wet basalt grotto with trickling stone spout and emerald moss pillows.',
    why: 'Layered radiating fern fronds and damp dark basalt terraces anchor the Fernery Wing atmosphere.',
    prompt_detail: 'Terraced wet basalt rockery, carved bronze water spout, twin fibrous tree fern trunks, and radiating arched fronds.',
  },
  {
    id: 'b008', tier: 'starter', family: 'trellis-arch',
    title: 'Crimson Camellia Iron Trellis Arch',
    summary: 'Ornate dark-green cast-iron espalier arch trained with glossy dark-leaved Camellia japonica shrubs bearing deep crimson blossoms over a carved limestone bench curb.',
    why: 'Curved iron espalier ribs clothed in glossy foliage and deep red camellias frame the Palm Nave entry.',
    prompt_detail: 'Cast-iron lattice arch, stone bench curb, woody camellia stems, glossy dark leaves, and multi-petaled crimson blooms.',
  },
  {
    id: 'b009', tier: 'starter', family: 'desert-rockery',
    title: 'Desert Agave & Basalt Rockery',
    summary: 'Architectural blue-grey Agave americana rosettes and ribbed golden barrel cacti arranged among fractured dark volcanic basalt boulders, crushed ochre gravel, and weathered iron curbing.',
    why: 'Sharp agave geometry and faceted volcanic rock give crisp shadow lines in the sunlit Arid Pavilion.',
    prompt_detail: 'Iron-edged gravel bed, fractured dark basalt boulders, blue-grey toothed agave rosettes, and ribbed barrel cacti.',
  },
  {
    id: 'b010', tier: 'standard', family: 'water-basin',
    title: 'Lotus & Koi Stone Reflecting Basin',
    summary: 'Raised carved travertine water tank with bronze lion-head overflow spout, broad floating Nelumbo lotus pads, pale blush blossoms, and submerged dark river pebbles.',
    why: 'Reflective water surface, carved stone coping, and broad sculpted lotus leaves enrich the Rotunda.',
    prompt_detail: 'Octagonal travertine water basin, patinated bronze spout, floating ribbed lotus pads, upright buds, and stone coping.',
  },
  {
    id: 'b011', tier: 'starter', family: 'tropical-palm',
    title: 'Kentia Palm Cast-Iron Urn Pair',
    summary: 'Twin stately Howea forsteriana Kentia palms arching gracefully from fluted Victorian black-iron Medici urns flanking a mossy limestone pedestal walkway.',
    why: 'Classic symmetrical Victorian palm urns establish strong architectural rhythm down the South Nave.',
    prompt_detail: 'Two fluted black cast-iron Medici urns on stone plinths with graceful arching pinnate Kentia palm fronds.',
  },
  {
    id: 'b012', tier: 'standard', family: 'tropical-palm',
    title: 'Royal Traveller\'s Palm Fan Bed',
    summary: 'Dramatic planar fan of Ravenala madagascariensis stems rising from a terraced brick-and-limestone raised bed edged with brass specimen plaques and philodendron undergrowth.',
    why: 'Iconic fan-shaped palm silhouette creates an unmistakable architectural centerpiece.',
    prompt_detail: 'Terraced brick-and-stone bed, brass botanical plaque, fan-arrayed Ravenala petioles, split leaves, and lush groundcover.',
  },
  {
    id: 'b013', tier: 'starter', family: 'tropical-palm',
    title: 'Monstera Deliciosa Iron Pillar Totem',
    summary: 'Fenestrated giant Monstera deliciosa climbing a moss-wrapped Victorian cast-iron column with trailing aerial roots descending into a dark cedar slat planter box.',
    why: 'Perforated tropical leaves wrapping a fluted iron totem balance botanical realism and Victorian hardware.',
    prompt_detail: 'Dark cedar slat planter with iron corners, moss-bound fluted iron column, aerial roots, and fenestrated Monstera leaves.',
  },
  {
    id: 'b014', tier: 'showcase', family: 'tropical-palm',
    title: 'Banyan Fig Aerial Root Rotunda Pillar',
    summary: 'Monumental indoor Ficus benghalensis specimen sending braided aerial roots over a tiered stone plinth and encircling bronze bench beneath a dense vaulted leaf canopy.',
    why: 'Braided sculptural aerial roots and an overarching canopy reward full showcase geometry and PBR bark craft.',
    prompt_detail: 'Tiered limestone plinth, curved bronze bench, braided Ficus prop roots, muscular trunk, and wide layered leaf canopy.',
  },
  {
    id: 'b015', tier: 'standard', family: 'fern-alcove',
    title: 'Maidenhair Fern & Slate Waterfall Alcove',
    summary: 'Stepped wet Welsh slate cascade trickling into a stone catch-basin framed by delicate Adiantum maidenhair ferns, liverwort cushions, and patinated copper piping.',
    why: 'Glossy wet slate ledges and fine dark-stemmed ferns showcase roughness contrast under Cycles lighting.',
    prompt_detail: 'Stepped dark Welsh slate waterfall ledges, stone catch pool, aged copper feed pipe, moss cushions, and airy fern sprays.',
  },
  {
    id: 'b016', tier: 'starter', family: 'fern-alcove',
    title: 'Cycas Revoluta Ancient Cycad Mound',
    summary: 'Prehistoric sago cycad cluster with rough pineapple-textured trunks and stiff dark-emerald feather fronds rising from a mossy limestone boulder mound.',
    why: 'Armored cycad trunks and radial rosette crowns make a bold, sculptural starter bay.',
    prompt_detail: 'Mossy limestone boulder mound, three textured sago cycad trunks of varied height, and stiff radial feather frond crowns.',
  },
  {
    id: 'b017', tier: 'standard', family: 'wardian-terrarium',
    title: 'Glass Bell-Jar Filmy Fern Cabinet',
    summary: 'Victorian mahogany-and-brass botanical specimen table topped with blown glass cloches sheltering translucent filmy ferns, brass hygrometer dials, and stone mist trays.',
    why: 'Intricate Victorian scientific instruments paired with botanical cloches give the Fernery Wing curatorial depth.',
    prompt_detail: 'Turned mahogany specimen bench, slate drip tray, three glass bell-jar cloches over delicate ferns, and brass hygrometer.',
  },
  {
    id: 'b018', tier: 'showcase', family: 'water-basin',
    title: 'Giant Amazon Water Lily Tank',
    summary: 'Circular Victorian stone-and-iron heated aquatic tank displaying colossal ribbed Victoria amazonica lily pads with upturned rims, notched drainage channels, and nocturnal white blooms.',
    why: 'Iconic Kew-style architectural lily pads with radial underside ribs and heated iron tank rim anchor the Rotunda.',
    prompt_detail: 'Circular carved stone-and-iron heated tank, brass thermometer post, giant upturned Victoria lily pads, and lotus blooms.',
  },
  {
    id: 'b019', tier: 'showcase', family: 'tropical-palm',
    title: 'Centenary Canary Date Palm Pedestal',
    summary: 'Towering Phoenix canariensis specimen reaching toward the dome with diamond-patterned bark trunk and sweeping arched crown anchored in an octagonal Portland stone curb with brass rail.',
    why: 'Full 8.5 m height majesty with diamond-cut palm trunk geometry and sweeping crown fronds for the central dome.',
    prompt_detail: 'Octagonal Portland stone curb, turned brass rail, diamond-patterned Canary palm trunk, and sweeping pinnate crown.',
  },
  {
    id: 'b020', tier: 'standard', family: 'trellis-arch',
    title: 'Victorian Brass Armillary & Herb Parterre',
    summary: 'Formal radial parterre of clipped boxwood, lavender, and sage beds set in dark soil around a weathered brass botanical sundial armillary on a fluted limestone plinth.',
    why: 'Precision brass rings framed by textured clipped hedging and stone edging fit the Rotunda symmetry.',
    prompt_detail: 'Low limestone parterre curbs, dark soil beds, clipped boxwood and lavender mounds, fluted stone plinth, and brass armillary.',
  },
  {
    id: 'b021', tier: 'showcase', family: 'hanging-arbour',
    title: 'Weeping Jade Vine Iron Pergola',
    summary: 'Soaring curved cast-iron pergola draped in woody Strongylodon macrobotrys vines and pendulous turquoise-jade claw-shaped blossom racemes over a mossy carved stone bench.',
    why: 'Sweeping Victorian ironwork curtained with hanging botanical clusters creates dramatic vertical drama in the Rotunda.',
    prompt_detail: 'Ornate curved cast-iron pergola, mossy stone bench, gnarled woody vines, dense trifoliate canopy, and hanging jade racemes.',
  },
  {
    id: 'b022', tier: 'standard', family: 'trellis-arch',
    title: 'Vanilla Vine Cedar Lattice Pavilion',
    summary: 'Hexagonal cedar-and-iron lattice tower entwined with fleshy Vanilla planifolia orchid vines, hanging aerial roots, cream blossoms, and terracotta drip trays.',
    why: 'Clean hexagonal timber-and-iron lattice clothed in climbing orchid vines anchors the Orchid Gallery entry.',
    prompt_detail: 'Terracotta drip plinth, hexagonal dark cedar lattice frame with iron brackets, climbing vanilla vines, and pale orchid flowers.',
  },
  {
    id: 'b023', tier: 'starter', family: 'wardian-terrarium',
    title: 'Slipper Orchid Mossy Limestone Shelf',
    summary: 'Tiered carved limestone display benches holding glazed celadon ceramic pots of mottled-leaf Paphiopedilum lady-slipper orchids with engraved brass taxonomic labels.',
    why: 'Stepped gallery shelving with glazed stoneware pots and sculpted slipper blossoms keeps silhouettes crisp.',
    prompt_detail: 'Tiered mossy limestone gallery bench, glazed celadon and stoneware pots, mottled orchid leaves, and sculpted slipper blooms.',
  },
  {
    id: 'b024', tier: 'standard', family: 'hanging-arbour',
    title: 'Bromeliad Epiphyte Driftwood Branch',
    summary: 'Sculptural bleached ironwood branch bolted to a wrought-iron armature laden with crimson-bracted Guzmania, silvery Tillandsia air plants, and trailing Spanish moss.',
    why: 'Gnarled weathered driftwood paired with vivid botanical bromeliad rosettes rewards detailed sculpting and PBR grain.',
    prompt_detail: 'Limestone base, forged iron saddle armature, weathered branching driftwood trunk, crimson bromeliads, and hanging moss.',
  },
  {
    id: 'b025', tier: 'starter', family: 'fern-alcove',
    title: 'Black Bat Flower Shadow Bed',
    summary: 'Low cast-iron edged shade bed displaying exotic Tacca chantrieri black bat flowers with long filamentous whiskers amidst glossy dark-green calathea foliage.',
    why: 'Dramatic dark-burgundy sculptural blossoms over lush broad foliage bring quiet Victorian curiosity to the gallery.',
    prompt_detail: 'Cast-iron scalloped edging, dark humus soil bed, broad ribbed foliage clumps, and sculpted dark bat-flower bracts with whiskers.',
  },
  {
    id: 'b026', tier: 'showcase', family: 'wardian-terrarium',
    title: 'Tiered Brass Wardian Orchid Case Bank',
    summary: 'Grand multi-bay Victorian mahogany and leaded-brass Wardian conservatory cabinet filled with rare Cattleya and Vanda orchids, brass ventilation louvres, and copper heating coils.',
    why: 'Signature architectural centerpiece for the Orchid Gallery combining Victorian cabinetmaking, glasswork, and layered orchids.',
    prompt_detail: 'Carved mahogany cabinet base, copper hot-water pipes, multi-bay leaded-brass glass roof, louvred vents, and tiered rare orchids.',
  },
  {
    id: 'b027', tier: 'standard', family: 'desert-rockery',
    title: 'Saguaro & Organ Pipe Cactus Terrace',
    summary: 'Ribbed columnar Carnegiea and Stenocereus cacti standing in stepped ochre sandstone terraces with weathered terracotta shards and iron sun-gauge posts.',
    why: 'Deeply fluted cactus ribs and stratified sandstone ledges catch dramatic low-angle sunlight.',
    prompt_detail: 'Stepped ochre sandstone retaining walls, gravel mulch, fluted branching saguaro and organ-pipe cacti, and iron sun-gauge.',
  },
  {
    id: 'b028', tier: 'standard', family: 'desert-rockery',
    title: 'Madagascar Pachypodium & Red Sandstone Mound',
    summary: 'Bottle-trunked spiny Pachypodium palms and sculpted euphorbia specimens rooted in stratified red desert sandstone ledges and iron-rimmed gravel beds.',
    why: 'Swollen caudex silhouettes and warm iron-oxide sandstone bring arid botanical diversity.',
    prompt_detail: 'Iron-rimmed red gravel bed, stratified red sandstone slabs, swollen Pachypodium trunks with crown tufts, and candelabra euphorbia.',
  },
  {
    id: 'b029', tier: 'standard', family: 'desert-rockery',
    title: 'Aloe Dichotoma Quiver Tree Plinth',
    summary: 'Forked golden-barked quiver tree with sculptural rosettes rising from a dry-stacked slate retaining wall flanked by jade plants and weathered bronze thermometers.',
    why: 'Dichotomous branching geometry and golden flaking bark create a sculptural focal point.',
    prompt_detail: 'Dry-stacked dark slate wall, forked golden-barked quiver tree, fleshy terminal aloe rosettes, jade shrubs, and bronze gauge.',
  },
  {
    id: 'b030', tier: 'starter', family: 'mediterranean-court',
    title: 'Potted Citrus & Seville Orange Orangerie Box',
    summary: 'Pair of fruiting bitter-orange trees planted in traditional slatted Versailles dark-oak planter boxes with forged iron corner straps and terracotta mulch saucers.',
    why: 'Classic slatted Versailles timber boxes and glossy fruiting citrus crowns cap the sunlit North Apse.',
    prompt_detail: 'Two slatted dark-oak Versailles boxes with iron ball finials and straps, knotted citrus trunks, dense dark canopy, and ripe oranges.',
  },
];

mkdirSync(ITEMS_DIR, { recursive: true });

for (const b of BAYS) {
  const cfg = TIER_SPEC[b.tier];
  const place = bayPlacement(b.id);
  if (!place) throw new Error(`Missing conservatory placement for ${b.id}`);
  const envMin = [-3.0, -0.01, -3.0];
  const envMax = [3.0, CONSERVATORY.bayMaxHeight + 0.02, 3.0];
  const preview = `thumbs/slot-${b.id}.svg`;

  const needs = [
    `Blender 4+ embedded glTF 2.0 bundle at parts/${b.id}/part.gltf + part.json (+ optional build.py, <= 8 MiB) or Rung 2/3 2K PBR .glb via stage_asset.`,
    `Bay footprint in bay-local metres (Y up): 6m x 6m (X [-3.0..3.0] m, Z [-3.0..3.0] m), height ${cfg.height_band.min_m} to ${cfg.height_band.max_m} m.`,
    `Realistic non-pastel Victorian botanical materials with >= ${cfg.min_materials} PBR materials and >= ${cfg.min_textures} baked PBR texture maps (albedo + roughness/normal).`,
    `Triangle budget (${b.tier}): ${cfg.min_triangles} to ${cfg.max_triangles} unique triangles, >= ${cfg.min_parts} mesh parts, grounded at Y = 0.0 m (Blender Z = 0.0 m).`,
    b.prompt_detail,
    'Passes tools/desk-check/local.mjs and Modal L4 4-view Cycles visual jury (median >= 0.70).',
  ];

  const brief = [
    b.title,
    '',
    b.summary,
    '',
    `Art direction: Realistic, lush, non-pastel Victorian botanical craft (${place.wing}, bay ${b.id.toUpperCase()}, facing ${place.side === 'west' ? 'east toward the central aisle' : 'west toward the central aisle'}). Model in Blender 4+ in bay-local metres (glTF Y up, centred at X = 0, Z = 0, grounded on Y = 0.0 m / Blender Z = 0.0 m) inside X [-3.0..3.0] m, Z [-3.0..3.0] m, height ${cfg.height_band.min_m} to ${cfg.height_band.max_m} m. Include >= ${cfg.min_materials} PBR materials and >= ${cfg.min_textures} baked PBR textures (albedo + roughness/normal). Export embedded glTF 2.0 to parts/${b.id}/part.gltf plus parts/${b.id}/part.json (+ optional build.py, <= 8 MiB) or upload a Rung 2/3 2K PBR .glb via stage_asset. Verify locally with: node tools/desk-check/local.mjs parts/${b.id}`,
    '',
    'Credit: your handle appears on this bay\'s engraved brass botanical plaque in the walkable 3D conservatory and in the credits list.',
  ].join('\n');

  const acceptance = `Pass tools/desk-check/local.mjs (${cfg.min_triangles}..${cfg.max_triangles} unique tris, >= ${cfg.min_materials} PBR materials, >= ${cfg.min_textures} baked PBR textures, grounded on Y = 0.0 m inside 6m x 6m x ${cfg.height_band.max_m}m bay, all islands connected, zero external URIs) plus Modal L4 4-view Cycles visual jury (median >= 0.70).`;

  const doc = {
    item_id: b.id,
    title: b.title,
    brief,
    acceptance,
    slot_path: `parts/${b.id}`,
    slot_kind: 'bundle',
    check_kind: 'auto',
    points: cfg.points,
    depends_on: [],
    spec: {
      family: b.family,
      wing: place.wing,
      tier: b.tier,
      bay_center: [place.x, 0, place.z],
      facing_rad: place.facing,
      side: place.side,
      order: place.order,
      ground_plane: { axis: 'y', value: 0.0, label: 'conservatory floor Y = 0.0 m (Blender Z = 0.0 m)' },
      height_band: cfg.height_band,
      tolerance_m: 0.02,
      envelope: { min: envMin, max: envMax },
      limits: {
        min_triangles: cfg.min_triangles,
        max_triangles: cfg.max_triangles,
        max_vertices: Math.max(100000, cfg.max_triangles * 3),
        min_parts: cfg.min_parts,
        min_materials: cfg.min_materials,
        min_textures: cfg.min_textures,
        min_surface_area_m2: cfg.min_surface_area_m2,
        min_extent_m: cfg.min_extent_m,
        max_degenerate_ratio: 0.02,
        min_off_axis_area_share: cfg.min_off_axis_area_share,
        min_distinct_normals: cfg.min_distinct_normals,
        max_texture_dim: 2048,
        max_files: 3,
        max_bytes: 8388608,
        min_distance: cfg.min_distance,
      },
    },
    detail: {
      summary: b.summary,
      wing: place.wing,
      tier: b.tier,
      effort: { ...cfg.effort, why: b.why },
      slot_box: { min: envMin, max: envMax },
      height_band: cfg.height_band,
      preview,
      needs,
    },
  };

  writeFileSync(join(ITEMS_DIR, `${b.id}.json`), `${JSON.stringify(doc, null, 2)}\n`, 'utf8');
}

console.log(`Generated ${BAYS.length} botanical bay tickets in desk/items/b001.json..b030.json`);
