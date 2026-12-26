# Haven • Weather, lighting and planetary atmosphere

[Compare paintings offline](../Explore.html#atmosphere) · [Atlas](../README.md) · [Art bible](../../ART_BIBLE.md) · [Shared star field](../../../../client/godot/Game/Sky.cs)

Seventeen new paintings join the original daylight view of Haven Port. The studies propose a local day, regional weather and a continuous view from the surface to orbit. In the interactive atlas, pick a thumbnail and drag the divider. The left side shows the reference. The right shows the selected study. The arrow keys move the focused slider. Open either image at full size to inspect the details.

## Pad 01 through one local day

[Six views and colour samples](cycle-sheet.webp) · [Port map](../port/city.webp)

- **[Last watch](predawn.webp)** — Low fog hides the quay below the pad. The amber arch locates the market before the first shuttle lands. Follow the lights at ankle height to stay clear of the cargo lane.
- **[Sunrise](dawn.webp)** — Light from the left catches the grass tips and the shuttle skin first. Let the harbour emerge in layers. The nearest wheel should stay legible against the cool side of the hull.
- **[High sun](../port.webp)** — Use the original port painting to judge local colour. The white hull, cream towers and saffron awnings should still look like different materials in full sun.
- **[Afternoon rain](shower.webp)** — The headland disappears before the beacon does. Shelter the workers under canvas and stretch the lamps into the puddles. Keep the painted pad line visible through the glare.
- **[Afterglow](afterglow.webp)** — The light now comes from the right. Look for the first apartment windows above the harbour and the last warm reflections on the apron. The road dries more slowly in the shadow of the shuttle.
- **[Midnight](midnight.webp)** — Trace the elevated road by its lamps. Keep the water darker than the landing field and pick out the edge of the pad in cool light. The arch and the forge should each lead to a different doorway.

Treat the sequence as one example day. A shower can arrive at any hour. Drive the sky from the sun’s angle above the local horizon and let weather modify how much direct light reaches the surface. Keep all players on the same world clock. A crew crossing to the far side can enter darkness while the port is still lit. Leave the length of a day open for playtesting.

On a clear morning, move the last fog off the high ground before clearing the wet hollows. During a shower, darken porous materials before standing water appears. Afterward, break up the reflections along the wheel tracks first. On the following night, a dry apron should give the player shorter pools of light than a wet one.

## Eight field studies

[Compare weather](../Explore.html#sky-weather) · [Regional colour sheet](weather-sheet.webp) · [Habitat index](../wilderness/biomes.webp)

### Estuary meadows • Tidal fog

[Study](basin.webp) · [Original view](../wilderness/basin.webp) · [Causeway crest on the field map](../wilderness/basin-map.webp)

An incoming bank swallows the quay, then the next bend. The blue posts nearest the bus stay visible in pairs. As the grass warms, the causeway clears before the channels.

### North Sound • Coastal squall

[Study](sound.webp) · [Original view](../wilderness/sound.webp) · [Arch pools on the field map](../wilderness/sound-map.webp)

White water cuts through the rock arch. Watch the pennants stretch out before the spray reaches the bus. Between waves the nearest tail lamps reappear against the black cliff.

### Lantern wetlands • Luminous mist

[Study](fen.webp) · [Original view](../wilderness/fen.webp) · [Reed trestle on the field map](../wilderness/fen-map.webp)

The truck crosses above a low band of vapour. Amber seed heads mark the bank. Cool rings spread from small disturbances in the water, leaving the deepest channel dark.

### Cinder Rim • Ash wind

[Study](rim.webp) · [Original view](../wilderness/rim.webp) · [Twin buttresses on the field map](../wilderness/rim-map.webp)

Dust strips the colour from the distant convoy. The nearest truck still shows a hard yellow edge. Let the rock pillars briefly reappear when lightning breaks behind them.

### Mistwood • After the cloudburst

[Study](mist.webp) · [Original view](../wilderness/mist.webp) · [Three falls on the field map](../wilderness/mist-map.webp)

Sun breaks through holes in the upper canopy. The spray stays cool under the falls. Pick out the wet handrail and the next jade arch between the shafts of light.

### Southern highlands • Passing front

[Study](grass.webp) · [Original view](../wilderness/grass.webp) · [Browshield Ford on the field map](../wilderness/grass-map.webp)

A strip of sunlight moves across the herd before the rain arrives. Wind bends the seed heads first, then pulls the camp windsock taut. Leave a gap between the calves and the dark ridge.

### Brine Sea and salt basin • Salt wall

[Study](brine.webp) · [Original view](../wilderness/brine.webp) · [Ivory arch on the field map](../wilderness/brine-map.webp)

The white front takes the wind pumps out of view. Hold the dark inner edge of the wreck above the reflected sky. Salt collects on the sheltered side of the ribs after the wind drops.

### Basalt uplands • Frost and steam

[Study](outer.webp) · [Original view](../wilderness/outer.webp) · [Relay spine on the field map](../wilderness/outer-map.webp)

Cold air settles in the hollows. Steam catches the lights below the ridge while the relay lamp stays above it. The warm sweep of truck beams gives away a turn before the wheels appear.

## One sky from ground to orbit

[Sky colour sheet](sky-sheet.webp) · [Haven Station in daylight](../station/approach.webp)

**[Net End / The galactic band](transit.webp)** — Follow the faint belt of stars from the water into the sky. A climbing shuttle briefly cuts across it. Use the persistent pattern of stars to keep your bearings after the trail fades.

**[Haven Port overlook / The ringed world](rings.webp)** — The last warm horizon and the lit edge of the rings share a light source. Leave a dark gap between the ridge and the planet so the silhouettes of two travellers read at a glance.

**[Above the coast / Through the cloud deck](ascent.webp)** — A break in the clouds reveals the coast you just left. The peaks of the clouds catch light while their bases stay in shadow. As the air thins, a few stars begin to show above the shuttle.

**[Haven Station / Across the terminator](limb.webp)** — Follow the colour of the thin rim from apricot to blue. A last glint on the solar wings gives the station its width. The amber hangar remains the landing cue as the coast below slips into night.

The client already generates a star field and a galactic band from the world seed. Keep that orientation shared when clouds move or a pilot changes altitude. At the coast, obscure stars close to the horizon with haze. Above the cloud tops, thin the blue veil toward the zenith. In orbit, keep the sky dark next to the sunlit hull and concentrate the colour along Haven’s limb.

The ringed world follows the art bible. Its scale, phase and placement are composition studies. These paintings establish no additional moons, orbital periods or star coordinates. The horizon and mountain distances are artistic. Validate actual sightlines on Haven’s 1,500 m radius terrain with local up calculated from the planet centre.

## What to check in a playable lighting pass

- **Find the way home.** From the shuttle ramp, hide the HUD and pick out the arch, the forge and the path between them. Check against the light and again with the sun behind the player. Preserve detail under the market awnings.
- **Read the crossing.** At the Narrows, keep both gate arms and the ambulance visible between bursts of spray. At Iron Pass, separate the red truss from the dust with edge contrast. At Sluice Nine, keep the three operating jets distinguishable from rain. Weather alone should never signal a change of ownership or close a route in the atlas.
- **Cross a boundary.** Follow a rain band from the coast into the trees. Let the wind reach exposed branches before it disturbs the sheltered floor. The ferry wake should persist through a fog bank. On ascent, keep the bright side of cloud, shuttle and station consistent with the star.
- **Check comfort.** Offer a low-flash storm treatment. Preserve the lightning cue as a brief cloud glow. Keep wayfinding recognizable by shape, spacing and position as well as colour.

## Colour and source notes

The sheets sample the whole frame after scaling it to 240 × 135. Sort by weighted sRGB brightness and average a two-percentile band around each of five positions from dark to light. The printed hex values describe the paintings. Use them for visual comparison, then tune the engine at fixed exposure. They are neither material values nor physical light measurements.

From the atlas directory with Sharp available, run `node atmosphere/sheets.cjs` to rebuild the three WebP sheets and `node verify.cjs` to check the atlas. All assets in this chapter stay outside the playable build.
