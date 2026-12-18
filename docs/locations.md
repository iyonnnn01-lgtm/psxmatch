# Locations: at least 6 per 60 s

**Rule:** a film has at least 1 location per 10 s, rounded up (55 s = 6, 60 s = 6, 70 s = 7, 75 s = 8). `node motion.mjs .` (PLACES), `tools/preflight.sh` and `tools/shots.py` (the LOCATIONS line) all use it.

**What counts as a location:** a different place with its own set, ground and background: a station hall, a ship's deck, a canyon, a courtyard, a kitchen, a bridge, a market street. These do NOT count: another camera angle in the same room, the same street from the other end, a close-up of an object, a mode shot (cutaway, x-ray) of the same place. A place counts once it is on screen for **3 s or more in total** (all its shots added up); a place that only flashes by is listed but not counted. A place may return later and its seconds add up.

**In the files**
- `work/PLAN.md`: a place column on every shot row; the list of places comes first (`docs/outline.md` section 5).
- `src/story.ts`: `place: "<name>"` on every `ShotDef` (the name is yours; use the same name each time the place returns).
- `world.ts`: one island per place, `at = [i * 5000, 0, 0]`, as in `example/sets`; the shot's camera is offset by `at`.

**Moving between them:** a place change is a preset, not always a dissolve: dissolve, match cut, push-through or follow (`ShotDef.via`, `docs/camera.md` "Place changes"); mix them. With 6 places in 60 s the average stay is 10 s, so every place still gets its own establishing framing and at least one action beat.

**Where the places come from**
1. Ready-made sets (`docs/detail.md`): canyon, throne hall, army courtyard, storm sea, glass station hall, ship deck, ship's galley.
2. Kit pieces (`docs/kit.md`): city buildings, scene-tool worlds, props.
3. Your own set built like the ready ones (`engine/sets.ts` is the pattern; `docs/diorama.md`, `docs/forma.md`).
A story that cannot reach the number with these is a story to change, not a number to bend: write the script so the sentences happen in different places (where it started, the object, the witness, the proof, where it ended).

**Check:** `node motion.mjs .` prints `PLACES ok: 6 locations for 60.0 s (need 6): ...` or FAIL with what is missing.

## When the narration happens in one room

The rule is enforced (FAIL), and the fix is in the script, not in the number. In order of preference:
1. **Each place needs only 3 s, not 10.** Five satellite places at 3-4 s each leave about 45 s of a 60 s film in the main place; places may return and their seconds add up.
2. **Map every sentence to where the event happened, not where the narrator sits:** where it started, the object, the witness, the proof, where it ended. A clock story: the clockmaker's workshop (start), grandfather's room (main), the antique shop (witness), the station (memory), the hospital (result), the room again (twist).
3. **Split one building into several sets.** Kitchen, hall, cellar and roof each have their own set and background and count; only another camera angle of the same room does not.
4. **A flashback or another era is another place** (a time jump is the 4-frame white flash after the hook).
5. **Choose from the ready-made sets** (`docs/detail.md`) before building new ones.
6. **Add 4-5 sentences naming other places to the script before the voice is recorded.** Adding them after recording means recording again.
7. **Show the place table (`work/PLAN.md`, places first) and wait for approval before writing code or rendering.** A render costs hours.
8. **Shorter film, fewer places:** 45 s needs 5.
9. **Last resort, a decision for the owner of the video:** `PLACES_SECONDS=15 node motion.mjs .` (and the same variable for `tools/preflight.sh` and `tools/shots.py`) asks for 1 location per 15 s instead of 10. Default stays 10; a one-set film tends to feel static.


## Performance with 6 or more places (v24.3)
One island per place still holds (`at = [i * 5000, 0, 0]`), but a world must not build, light and tick all of them for every frame. `engine/places.ts`:
```ts
this.places = new Places(R, [{ name: "canyon", at: S(0), build: canyonSet }, ...], { keep: 2 });
// in update(): builds the place on first use, hides all others, lights and ticks only this one
this.places.show([{ name: s.place, light: s.light }], t, cam.position);
```
- Each place gets its own node and its own `ColorRig`: its lights leave the shader when it is hidden (lights are never frustum-culled), `rig.swap()` scans only its island, `noInkFallback` walks only the visible subtree.
- **Lazy:** a render chunk builds only the places its frames visit (boot of the `sets` example: 12-18 s -> 0.3 s per process). **`keep: 2`:** the 3rd place built disposes the geometry and materials of the oldest one (shared PBR texture maps stay in their cache); a place that comes back is rebuilt identically.
- `show()` throws on an unknown place name. Every `xxxSet(root, rig, at)` must put everything under `root` (all ready-made sets do).
- **Measured** (software GL, 1080 x 1920, `tools/bench_places.mjs`, `sets` example): the cost of a frame is the place on screen, not the islands that are out of sight (same frames, 10.4 / 8.9 / 6.8 / 7.6 s before, 11.2 / 8.9 / 6.4 / 7.5 s after), and resident memory is the same at 4 places (1772 vs 1766 MB). Hiding islands makes boot and chunk start-up fast and keeps GPU objects bounded; it does not make a frame faster. What does cost: **a second render slot** (cross-fade / push-through frame: 27-35 s and +770 MB). A take (`docs/camera.md` "One take") never uses one: six places, peak 1.56 GB.
