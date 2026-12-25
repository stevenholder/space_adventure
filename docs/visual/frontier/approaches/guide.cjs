const fs=require('node:fs')
const {sites,find,check}=require('./check.cjs')
check()
let guide=`# Stillwater approaches • Field atlas

[Browse locally](index.html) · [Placement data](layouts.json) · [Stillwater crossing](../stillwater/README.md) · [World plan](../START-HERE.md)

Begin with **Sailbank → Beacon → Buoy**. Take a fibre load out of the mill court, exchange it for medical cases and deliver them through the offset gates. Run the direct Sailbank–Buoy track separately with a stop at service-14. Both trips converge on the same eastern exit toward Stillwater. Each row below opens a dimensioned plan, an aerial painting and two perspectives on one plate. The [offline viewer](index.html) preserves the selected view when changing sites.

| Site | Plan | Overhead | Approach and close view |
|---|---|---|---|
`
const gallery={}
for(const [id,s] of Object.entries(sites)){
 const name=find(id).name||s.name
 gallery[id]=[name,...s.notes]
 guide+='| '+id+' · '+name+' | [Plan]('+id+'-plan.webp) | [Aerial]('+id+'-air.webp) | [Views]('+id+'-views.webp) |\n'
}
guide+=`
## Read the route before building

- **Northern diversion.** Leave Sailbank for Icehook and continue by truck to Flint Row. Only infantry can follow the cairns from Icehook down to Stillwater. From Flint Row, compare the track to Hearth with the highway via Auger.
- **Eastern convoy.** Load at Auger and descend through Hearth toward Stillwater. Verify the salvage crane and tow operations leave both gates open.
- **Five first-test stops.** Service-14 belongs on the C2–C10 track and checkpoint-08 on the C6–C10 highway. Mine-10, wreck-34 and habitat-12 are associated with C10–X1. The last two are off-road excursions. Check their actual distance from the fitted road in [world.json](../world.json) before promising a view from a cab. Preserve their anchors unless a terrain survey calls for a local adjustment.
- **Long Scree.** X2 is a future route reservation between Low Wharf and Rust Basin. It adds no dependency to the first playable loop.

## Placement contract for these studies

These are visual proposals for #128 and #151. Use [world.json](../world.json) for spherical anchors, ownership and strategic links. Use [layouts.json](layouts.json) for local blockout dimensions. The diagrams set the intended footprints. The paintings explore light, scale and materials. Expect small differences in roof counts, road bends, lens and placement. All art is generated reference material and stays outside game imports and the CC0 manifest.

- Each site ID resolves to a node or local site. Use north up and the sheet center as local (0, 0). All distances are metres. Width is span, height is 0.7 × span. Apply the [Stillwater spherical placement method](../stillwater/README.md) at each site's own anchor.
- Each pads row gives name, east, north, full east width, full north depth and proposed height above terrain. Resource patches, rock fins, groups of homes and pools use a bounding envelope. Numbering follows array order. Do not turn an entire grouped envelope into one collider.
- Links are undirected local centerlines keyed by neighboring node. For local sites, spur and path connect to the parent route. Sample each approach only to the sheet edge, then fit the continuation to terrain. The highway is 12 m wide, tracks and spurs 7 m, footpaths 2.5 m. Each lanes row starts with its own width followed by centerline pairs. Walls break at null. Keep gate openings and overhead clearances free. The two looks pairs give proposed A and B viewpoints in east/north order.
- Recheck grades, loaded turning circles, runoff, mast sightlines, pedestrian clearance, defense and network behavior in the engine. The background relief is illustrative. Preserve the existing capture and safe-zone rules.

From this folder run \`node check.cjs\` for atlas links, plan bounds, connected route strips and sampled clearance against rectangular pads. Run \`node draw.cjs\` with Sharp available to rebuild the WebP plans. Run \`node guide.cjs\` to refresh this index and the viewer text. Keep the viewer beside its files.

## Site notes
`
for(const [id,[title,a,b]] of Object.entries(gallery)){
 guide+='\n### '+id+' • '+title+'\n\n'+a+' '+b+'\n\n![Plan of '+title+']('+id+'-plan.webp)\n\n![Overhead study of '+title+']('+id+'-air.webp)\n\n![Two perspectives of '+title+']('+id+'-views.webp)\n'
}
for(const [,src] of guide.matchAll(/\]\(([^)]+)\)/g))if(!fs.existsSync(src))throw Error(src)
fs.writeFileSync('README.md',guide)
fs.writeFileSync('gallery.js','const gallery = '+JSON.stringify(gallery,null,2)+'\n')
