# Sound

**Score and SFX are written by code in `audio/`: no ready-made songs, no downloaded sound effects, no Freesound.** SFX are pure synthesis. Music is played by recorded instruments when FluidSynth is installed (see "Music player"), otherwise by the plain synth. Voice is gain-only. The music follows the mood of each part of the story. SFX are built for what happens on screen. Master: **-14 LUFS**, true peak -2 dBTP. The whole soundtrack renders in seconds on every CPU core (SFX and music chunks in parallel, each cached).

## Procedure (after the voice, `work/words.json` and `src/story.ts` exist)
1. `python3 audio/cuegen.py` writes `cues.suggested.json` (shot changes, time jump, key words of the narration), `score.suggested.json` (one section per light) and `cues.table.md` (shots and words with times and frames). It only suggests.
2. **Read the script and look at what each shot SHOWS** (`work/PLAN.md`, `src/choreo.ts`, `cues.table.md`). Write `audio/score.json` (the music) and `audio/cues.json` (the sounds). Anything that moves, hits, breaks, opens, falls, glints or ends on screen gets a cue at its frame / 30. Do not stop at the suggestions.
3. Sounds the library does not have are written for the story in `audio/story_sfx.py` (below). Try any sound alone: `python3 audio/sfx.py --render <name> key=value ... -o test.wav`.
4. `python3 audio/mix.py` -> `mix_final.wav`, and it writes `audio/cues.md` (cue sheet, loudness, per-section margins) and the stems. It stops if the length differs from the picture.
5. `python3 audio/selftest.py` checks every recipe and mood (crashes, silence, clipping, tempo). `--wav <folder>` writes them as wav files so the user can listen. Claude cannot hear: say so, and judge by `cues.md` numbers plus the user's ears.

## Music player (install once)
```
apt-get install -y fluidsynth fluid-soundfont-gm
```
- **soundfont** (default when installed): [FluidSynth](https://github.com/FluidSynth/fluidsynth) (LGPL-2.1, run as a program) with **FluidR3 GM** by Frank Wen (MIT licence): recorded ukulele, xylophone, clarinet, upright bass, claps ... Much clearer on phone speakers than the synth. `SOUNDFONT=/path/bank.sf2` picks another bank; read its licence first.
- **synth** (`"engine": "synth"`, or nothing installed): pure maths, no samples at all.
- `python3 audio/music.py --plan` and `audio/cues.md` say which player was used. Run `mix.py` where FluidSynth is installed; `mix_final.wav` is what gets committed, CI does not need it.

## Explainer for children: one hook, one tempo
Moods `curious` (the question), `playful` (work and play), `puzzle` (the problem, minor), `discover` (the clever idea), `celebrate` (done) share a 4-bar hook (melody `style: "theme"`). Give every section the **same `key`, `bpm` and `theme`**; the band then changes with the story while the tune stays the same. A short run (`fill` layer) leads into each next section. `ending_t` on a downbeat of the last section (`t0 + n * 240 / bpm`): the band stops there and the final chord lands.
```json
{"sections": [
  {"t0": 0.0,  "t1": 5.0,  "mood": "curious",   "key": "D", "theme": 7},
  {"t0": 5.0,  "t1": 14.0, "mood": "playful",   "key": "D", "theme": 7},
  {"t0": 14.0, "t1": 20.0, "mood": "puzzle",    "key": "D", "theme": 7},
  {"t0": 20.0, "t1": 24.0, "mood": "discover",  "key": "D", "theme": 7},
  {"t0": 24.0, "t1": 30.0, "mood": "celebrate", "key": "D", "theme": 7}],
 "ending": "resolve", "ending_t": 28.29}
```

## Music: `audio/score.json`
Sections with a time range and a **mood**; the music changes where the story's feeling changes (setup, trouble, reveal, payoff), not where the camera cuts. No `score.json`: one section per run of equal light (day = cheerful, golden = warm, night = mystery).
```json
{"sections": [
  {"t0": 0.0,  "t1": 10.0, "mood": "<mood of the opening>", "name": "setup",  "key": "A", "mode": "minor", "bpm": 100, "intensity": 0.7},
  {"t0": 10.0, "t1": 20.0, "mood": "<mood after the turn>", "name": "payoff", "intensity": 0.6, "arc": "build", "end": "cut"}],
 "ending": "none", "dips": [{"t0": 8.0, "t1": 8.6, "db": -4}]}
```
Moods (`python3 audio/music.py --moods`): cheerful, warm, calm, wonder, explainer, comedy, heroic, epic, triumph, tense, dread, mystery, sad, chase, waltz, curious, playful, puzzle, discover, celebrate, silence. Section keys: `mood`, `t0`, `t1`, `name`, `key`, `mode` (major minor dorian phrygian lydian mixolydian harmonic_minor), `bpm`, `beats` (3 or 4), `prog` (roman numerals `i VI V7 bVII` or chord names `Am F E7`), `bars_per_chord`, `intensity` 0-1 (fewer layers and softer when low), `arc` flat / build / fade, `level` (LU under the voice, default per mood), `end` ring / cut (cut = the music stops dead at `t1`, e.g. on a spoken line), `layers_off: ["perc"]`, `layers: {"melody": {"inst": "flute", "style": "mournful"}}`, `seed` (another take of the same mood), `theme` (same number = same hook). Layers: pad, bass, perc, melody, arp, strum, pulse, brass, fill, drone. `"engine"` (top level): auto / soundfont / synth. `ending`: resolve (final chord on `ending_t`, default 0.9 s before the end), hang (open chord), none, fade, cut. `dips`: music rides under a quiet word.
Mood by feeling, not by genre: a funny story about a sad thing can be `sad` with `intensity` 0.4; a reveal is a section change plus a `sting_dread` / `sting_hit` cue; silence before a payoff is a `silence` section.
`python3 audio/music.py --plan` prints the resolved sections.

## Sounds: `audio/cues.json`
```json
[{"t": 4.00, "sfx": "<recipe>", "level": -8, "note": "what happens on screen at this frame"},
 {"t": 0.00, "sfx": "<bed recipe>", "kind": "bed", "dur": 12, "level": -30, "params": {"<key>": 0.8}},
 {"t": 9.20, "sfx": "<recipe>", "anchor": "end", "level": -16}]
```
`t` seconds (frame / 30) | `sfx` recipe | `params` | `level` LU vs the voice (events: max momentary, then -6 dB; beds: integrated, -26 to -34 typical) | `kind` event / bed (beds loop to `dur`) | `pan`, `pan_to` (sound that crosses the frame) | `anchor` start / peak / end (which point of the sound lands on `t`) | `dist` 0-1 (far = darker and roomier) | `reverb` | `lp`, `hp` | `pitch` (semitones) | `reverse` | `seed` (another variation) | `fade_in`, `fade_out`. `python3 audio/sfx.py --list` shows the ~80 recipes: transitions (whoosh, swish, riser, impact, time_warp), hits (thunk by material, stomp, slam, knock, snap, clang, crash, debris, rumble, explosion), water, weather and beds (wind, rain, stream, waves, fire, birds, crickets, crowd), steps and hooves by surface, cloth, trains (chuff, whistle, clatter, brake_squeal, steam_hiss), bells, brass, drums, stings, cartoon sounds, clocks, heartbeat, snore, cuckoo.
Rules of thumb: a sound lands on the frame of the action (hit, not wind-up); a whoosh starts about 3 frames before a cut; one new sound at a time under speech; beds under the whole scene they belong to; the dangerous or surprising moment is the loudest cue and the music gets out of its way (`end: cut`, `dips`).
Cues at the same `t` stack (a hit = `thunk` + `debris` + `rumble`). A short transient is never louder than the voice's peak (automatic).

## A sound for this story: `audio/story_sfx.py`
When the picture shows something no recipe makes (a particular machine, a creature, a place with its own sound), write a recipe from what it is made of and how it moves; the file loads automatically and uses the same decorator as `audio/sfxlib.py` (the file ships empty, with the shape of a recipe in its header).
- material -> `modal(d, [(freq, amp, decay_s), ...], r)` (wood: low, short; metal: high, long, inharmonic ratios 1 : 2.3 : 4.2 : 6.6; stone: short, dull), or filtered noise (`lp`, `hp`, `bp`, `reson`)
- motion -> a swell (`_swell`), a glide (`np.sin(phase(f_of_t))`), random repeated hits (`_at(buf, x, t, gain)`)
- size -> lower pitch and longer decay; distance -> the cue's `dist`, not a new recipe.
Render it alone (`sfx.py --render`), check `cues.md`, then use it by name as `{"sfx": "<your recipe name>"}`.

## Mix
`mix.py`: voice gain-only; music ducked under speech (keyed from `words.json`), section levels relative to the voice, `MUSIC_OFFSET_DB` (-2) moves the whole bed; SFX stem; master to -14 LUFS with a look-ahead true-peak limiter. `audio/cues.md` lists the speech margin per section (voice minus bed, median >= 10 LU is clear speech). `finish.sh` and `preflight.sh` stop when `mix_final.wav` is more than 1 s from the picture length or older than `cues.json` / `score.json` / `story_sfx.py`.
Speed: `AUDIO_WORKERS=<n>` sets the process count (default all cores, 1 = serial). `audio/_cache/` keeps every rendered sound and music chunk (delete it to force a re-render); a rerun after one changed cue renders only that cue.

## Licence
Code, scores and SFX in `audio/` are original work. With the soundfont player the music also contains instrument samples from FluidR3 GM, released by its author under the MIT licence (commercial use allowed). The soundfont file is installed from the system packages and is not shipped in this repo or in projects. With `"engine": "synth"` no third-party audio is involved at all.
