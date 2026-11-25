# 18. 3D reconstructions (Minute Zero and any channel that shows places)

Owner brief (2026-11-20): much more 3D, detailed and accurate, built from the real maps, plans and data published
about each case, like the best heist explainers that show in 3D when the robbers arrived, went in and left. Renders
may take long and run in pieces over several days. The goal is million-view quality. No two videos may share the
same models or buildings; elements (a chair, a car, a camera) may be reused.

## 1. What a 3D shot is

A `scene3d` shot in shots.json renders a **set** (one building or site, in metres) with Blender, animates the people
and vehicles along their documented times, moves a camera, and hands Remotion a video plus the screen position of
every label per frame. Remotion draws the labels (sharp, in the channel's fonts), the story clock and the
"Reconstruction · based on published plans" tag.

```
videos/<ch>/<id>/sets/<name>.json      the set (rooms, walls, doors, props, actors, vehicles, sources)
videos/<ch>/<id>/shots.json            scene3d shots: {set, story, look, cam, labels}
pipeline/render3d/scene.py             builds the Blender scene from a set
pipeline/render3d/props.py             prop library (elements: reused freely)
pipeline/render3d/render.py            renders, caches, resumes, writes public/3d/<hash>.mp4 + label anchors
pipeline/render/src/film/shots/Scene3D.tsx   plays the render and draws the labels
```

## 2. Building a set from real sources

1. Collect the sources first: published floor plans, museum or bank maps, court records, police timelines, news
   graphics, satellite views for the street. Fetch them on the runner with the **Fetch references** workflow
   (`pipeline/research/refs.py`, PDF pages become PNGs in `<video>/refs/`).
2. Trace every room as a polygon in metres (+x east, +y north). Use a scale bar or a known width (a door ~0.9 m,
   a parking space ~2.5 m, a street lane ~3.5 m) to fix the scale. Rooms that share a wall share the edge exactly.
3. Put the documented objects where the sources put them: the desk, the cabinet, the frames, the alarm panel,
   the cameras, the motion sensors. Mark what was taken with its state (`cut`, `gone`, `open`, `smashed`).
4. Actors get keys `{t, level, at}` from the timeline: arrival, entry, every room the motion log puts them in, exit.
   Between keys they walk in a straight line, so add a key at each doorway they must pass.
5. List every source in `"sources": [{url | ref, what}]`. G13b fails a set without them. Where a source is silent
   (a room's exact depth, a door's swing), choose the plainest reading and say so in `"assumptions": []`. The video
   always carries the "Reconstruction" tag, and the description says the model is based on published plans.

Set keys: `levels[{id, z, h, slab, rooms[{id, label, poly, floor, open}], walls?, doors[{at, w}],
windows[{at, w, sill, h}]}]`, `exterior[{id, footprint, height, windows{every, w, h, rows}}]`,
`streets[{name, path, width}]`, `streetlights[[x, y, arm deg]]`, `props[]`, `actors[]`, `vehicles[]`,
`ground{size, grid}`, `sources[]`, `assumptions[]`.

## 3. The look (casefile 3D)

Night architectural model: cool ambient, cold rim light from behind, walls as translucent glass (`xray`) with a
glowing top edge, rooms where something happens lit amber (`highlight`), thieves red, guards blue, glowing trails
that draw where people walked during the shot, a faint 5 m blueprint grid for scale, sodium streetlights outside.
AgX Medium High Contrast, soft bloom. Variety comes from the case: every building, layout, route and camera path
is new (G13c), and `look` per shot changes cut height, levels shown, exterior ghosting and lens.

Shot vocabulary (mix them, never the same move twice in a video):
- **Establish**: high orbit around the whole site at the hour the story starts (`cam.orbit`).
- **Arrival**: low street-level dolly following the vehicle in.
- **Entry**: push from outside through the ghosted facade into the first room.
- **Cutaway floor**: `cut` 2-3 m and `levels` [one floor], top-down tilt as people move room to room.
- **Detail**: long lens (60-85 mm), shallow depth of field on one object (an empty frame, a smashed sensor).
- **Clock jump**: same framing, story time jumps (`story` [t0, t1] far apart) while trails grow.
- **Exit and vanish**: wide, the vehicle leaves, the building goes dark.

## 4. Rendering

`python pipeline/render3d/render.py <video> [--preview] [--still] [--budget MIN] [--only IDS]`

- Shot length comes from `pipeline/render/public/plan.json`, so run `prepare_film.mjs <video> --allow-pending-3d`
  first (real voice timing), then render.py, then `prepare_film.mjs <video>` again. A missing render stops the build.
- Frames cache in `C:\yt-cache\3d\<hash>` (runner) keyed by set + shot + frame count + code. Changing one shot
  re-renders only that shot. Rendering resumes at the first missing frame, so a run stopped by `--budget` or a
  shutdown continues where it was on the next run, even days later.
- EEVEE by default (fast on the runner GPU). `engine: cycles` per shot for hero shots (thumbnail frames, the
  opening orbit) with `samples` 128-256 and denoising.
- `--still` renders the middle frame of each shot to `public/3d/<id>-still.png` for look development and the
  visual review loop before committing to a full render.

## 5. Gates (G13, plan stage)

| Gate | Rule |
|---|---|
| G13a | casefile videos: >= 8 scene3d shots and >= 15% of narration runtime in 3D |
| G13b | every set lists real sources (url or ref) |
| G13c | no set geometry (rooms, walls, exterior, 10 cm rounding) and no camera move equal to any other video's; no camera move twice in one video |
| G13d | film mode: people are animated rigs (characters.py), never `"people": "mannequin"` |
| G13e | no person's route passes through a wall or furniture footprint (nav.py check) |
| G13f | no person moves faster than 7 m/s on screen (story time runs near real time while people are seen) |

Plus everything in docs/17: the 3D shots count toward shot-type mix (G2), the story clock (G10) runs over them,
and the visual review loop judges each 3D shot like any other.

## 6. Living people (owner feedback 2026-11-25)

001's figures were static mannequins that slid through tables, because the story clock ran about 120x real time and
moves were straight lines. Now:

- `characters.py` loads the free CC0 Quaternius Universal Animation Library (one rigged humanoid, walk/jog/run/idle/
  sit/crouch/fall/push and more). `runner.sh` downloads it once to `C:\yt-cache\chars` and sets `CHAR_LIB`.
- `nav.py` routes every move around walls (doors are gaps) and furniture footprints (`FOOT`), with 0.3 m body
  clearance. Chairs and other `WALKABLE` props are not obstacles.
- The legs play an in-place cycle whose speed matches the body's ground speed (no foot sliding). Standing keys play
  the key's `do` action: idle, sit, talk, phone, type, crouch, crawl, fall, lie, push, point, look.
- Trails are off for rigs (set `"trails": true` to bring them back).
- Plan so that a shot with people covers about as much story time as screen time. Long spans belong in shots without
  people (aerials, the well, the sea).
