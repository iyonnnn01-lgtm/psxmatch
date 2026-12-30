# Soundtrack cue sheet

Music: own score (`music.py`), played by: FluidSynth + FluidR3_GM.sf2 (recorded instruments; FluidR3 GM is MIT licensed).
SFX: synthesized from code (`sfx.py` + `sfxlib.py` + `story_sfx.py`), no recordings or samples.
Voice = `voice/voice.wav`, gain only (no EQ, no compression, no pitch).

## Files
| file | content |
|---|---|
| `mix.wav` | final mix, 48 kHz, stereo, 24-bit, 5,040,000 samples = 105.000 s |
| `stem_voice.wav` / `stem_music.wav` / `stem_sfx.wav` | stems at mix gain (they sum to the mix before the master limiter) |

## Master loudness (own BS.1770-4 meter)
- Integrated **-14.0 LUFS**, true peak **-2.0 dBTP**, LRA 1.9 LU, max momentary -9.4 LUFS, max short-term -12.4 LUFS
- Stems: voice -14.0 LUFS, music -26.5 LUFS, sfx -31.6 LUFS (voice gain +8.36 dB, same gain on every stem)
- Master limiter (4x oversampled look-ahead, ceiling -2.0 dBTP): max gain reduction 4.58 dB, active (>0.1 dB) on 30.64 % of samples, >0.5 dB on 10.64 %

ffmpeg ebur128 cross-check:
```
Summary:
  Integrated loudness:
    I:         -14.0 LUFS
    Threshold: -24.1 LUFS
  Loudness range:
    LRA:         1.9 LU
    Threshold: -34.0 LUFS
    LRA low:   -15.0 LUFS
    LRA high:  -13.1 LUFS
  True peak:
    Peak:       -2.0 dBFS
```

## Voice on top: per-section loudness (LUFS, integrated per stem, at mix gain)
bed = music + sfx. margin = voice - bed (integrated over the section). speech median / p10 = median and 10th percentile of the 400 ms momentary margin (voice - bed) over windows centred on spoken words.

| section (shots) | time s | voice | music | sfx | bed | margin LU | speech median LU | speech p10 LU |
|---|---|---|---|---|---|---|---|---|
| halaman (1) | 0.00-3.10 | -14.4 | -26.9 | -33.8 | -26.3 | 11.9 | 12.5 | 11.0 |
| lempar (2) | 3.10-6.80 | -13.5 | -26.9 | -30.1 | -25.5 | 12.0 | 11.9 | 9.5 |
| bengkel_belah (3) | 6.80-14.67 | -13.8 | -26.0 | -29.2 | -24.5 | 10.8 | 11.4 | 7.9 |
| belakang (4) | 14.67-18.67 | -13.8 | -25.6 | -31.0 | -24.7 | 10.8 | 11.5 | 8.1 |
| rumput (5) | 18.67-21.87 | -14.1 | -28.0 | -29.1 | -25.5 | 11.5 | 11.6 | 9.7 |
| kaki (6) | 21.87-25.90 | -14.0 | -26.4 | -32.2 | -25.5 | 11.5 | 12.1 | 7.9 |
| panas (7) | 25.90-33.93 | -14.1 | -25.7 | -31.9 | -24.8 | 10.8 | 10.6 | 8.0 |
| dalam_abu (8) | 33.93-43.70 | -14.0 | -26.8 | -34.0 | -26.1 | 12.1 | 12.2 | 9.4 |
| ventilasi (9) | 43.70-54.27 | -14.0 | -26.8 | -32.7 | -25.9 | 11.9 | 12.6 | 9.2 |
| jeruji (10) | 54.27-63.77 | -14.0 | -26.7 | -33.3 | -25.9 | 11.9 | 12.6 | 9.1 |
| teduh (11) | 63.77-73.93 | -13.8 | -25.9 | -30.8 | -24.9 | 11.0 | 11.3 | 7.9 |
| rak (12) | 73.93-80.53 | -13.9 | -26.0 | -32.0 | -25.1 | 11.2 | 11.5 | 7.7 |
| termometer (13) | 80.53-90.73 | -13.9 | -27.3 | -32.8 | -26.7 | 12.8 | 13.0 | 9.7 |
| dalam_dial (14) | 90.73-94.30 | -13.3 | -27.3 | -35.1 | -26.8 | 13.5 | 14.0 | 10.3 |
| atur_suhu (15) | 94.30-99.37 | -14.6 | -26.1 | -33.7 | -25.5 | 10.8 | 11.1 | 7.1 |
| peringatan (16) | 99.37-105.00 | -13.9 | -27.9 | -31.0 | -26.7 | 12.8 | 13.0 | 10.2 |

## Music map (the mood score, audio/score.json)
Music target per section, LU under the voice (after a -3 dB speech duck keyed from words.json): pembuka -13.0, belah_engsel -12.0, rumput_api -13.5, kaki_pegangan -12.0, abu -13.5, penampung -12.5, api_mati -13.5, ventilasi -12.5, gosong -13.5, jeruji_berat -12.0, roda_rak -12.5, tertutup -13.5, termometer -12.5, peringatan -13.5, selesai -11.0. Applied section gains (dB): pembuka -13.3, belah_engsel -11.6, rumput_api -14.5, kaki_pegangan -11.7, abu -14.3, penampung -13.2, api_mati -14.8, ventilasi -12.8, gosong -14.7, jeruji_berat -11.6, roda_rak -12.9, tertutup -14.3, termometer -13.0, peringatan -14.0, selesai -18.7.

Rides (music only, dB): none

- player: FluidSynth + FluidR3_GM.sf2 (recorded instruments; FluidR3 GM is MIT licensed)
- **pembuka** (curious) 0.00-6.80 s, key G major, 112 bpm, 4/4, chords I IV I V, intensity 0.60, level -11.0 LU; layers: bass:upright, pulse:pizz, perc:curious, melody:clarinet, fill:xylophone
- **belah_engsel** (playful) 6.80-18.20 s, key G major, 112 bpm, 4/4, chords I IV V I, intensity 0.65, level -10.0 LU; layers: bass:upright, strum:ukulele, perc:kids, melody:xylophone, fill:glock
- **rumput_api** (puzzle) 18.20-21.80 s, key G minor, 112 bpm, 4/4, chords i iv i V, intensity 0.55, level -11.5 LU; layers: bass:tuba, pulse:pizz, perc:tick, melody:bassoon, fill:marimba
- **kaki_pegangan** (playful) 21.80-34.10 s, key G major, 112 bpm, 4/4, chords I IV V I, intensity 0.65, level -10.0 LU; layers: bass:upright, strum:ukulele, perc:kids, melody:xylophone, fill:glock
- **abu** (puzzle) 34.10-37.00 s, key G minor, 112 bpm, 4/4, chords i iv i V, intensity 0.50, level -11.5 LU; layers: bass:tuba, pulse:pizz, perc:tick, melody:bassoon, fill:marimba
- **penampung** (discover) 37.00-43.70 s, key G major, 112 bpm, 4/4, chords I V IV V, intensity 0.65, level -10.5 LU; layers: bass:upright, strum:ukulele, arp:harp, perc:soft8, melody:glock, fill:xylophone
- **api_mati** (puzzle) 43.70-47.80 s, key G minor, 112 bpm, 4/4, chords i iv i V, intensity 0.50, level -11.5 LU; layers: bass:tuba, pulse:pizz, perc:tick, melody:bassoon, fill:marimba
- **ventilasi** (discover) 47.80-54.40 s, key G major, 112 bpm, 4/4, chords I V IV V, intensity 0.70, level -10.5 LU; layers: bass:upright, strum:ukulele, arp:harp, perc:soft8, melody:glock, fill:xylophone
- **gosong** (puzzle) 54.40-57.60 s, key G minor, 112 bpm, 4/4, chords i iv i V, intensity 0.50, level -11.5 LU; layers: bass:tuba, pulse:pizz, perc:tick, melody:bassoon, fill:marimba
- **jeruji_berat** (playful) 57.60-68.60 s, key G major, 112 bpm, 4/4, chords I IV V I, intensity 0.70, level -10.0 LU; layers: bass:upright, strum:ukulele, perc:kids, melody:xylophone, fill:glock
- **roda_rak** (discover) 68.60-80.20 s, key G major, 112 bpm, 4/4, chords I V IV V, intensity 0.70, level -10.5 LU; layers: bass:upright, strum:ukulele, arp:harp, perc:soft8, melody:glock, fill:xylophone
- **tertutup** (puzzle) 80.20-87.50 s, key G minor, 112 bpm, 4/4, chords i iv i V, intensity 0.50, level -11.5 LU; layers: bass:tuba, pulse:pizz, perc:tick, melody:bassoon, fill:marimba
- **termometer** (discover) 87.50-99.30 s, key G major, 112 bpm, 4/4, chords I V IV V, intensity 0.70, level -10.5 LU; layers: bass:upright, strum:ukulele, arp:harp, perc:soft8, melody:glock, fill:xylophone
- **peringatan** (puzzle) 99.30-103.30 s, key G minor, 112 bpm, 4/4, chords i iv i V, intensity 0.50, level -11.5 LU; layers: bass:tuba, pulse:pizz, perc:tick, melody:bassoon, fill:marimba
- **selesai** (celebrate) 103.30-105.00 s, key G major, 112 bpm, 4/4, chords I IV V I, intensity 0.80, level -9.0 LU; layers: bass:upright, strum:ukulele, perc:kids_full, melody:trumpet, arp:glock, brass:hits, pad:strings
- 104.00 s (frame 3120): final chord (resolve) rings out

## SFX events
Level convention: every EVENT has a naive level (LU vs the voice stem, as the event's max momentary loudness); applied = naive - 6 dB (standard mix rule) + distance/intensity offsets. BEDS are integrated loudness, not reduced. 'mix LUFS' = the event's max momentary loudness in the final mix (voice stem = -14.0 LUFS integrated). 

| # | time s | frame | cue | what | naive LU | applied LU | mix LUFS | pan |
|---|---|---|---|---|---|---|---|---|
| 1 | 0.000 | 0.0 | birds (bed, integrated) | BED: bird chirps (stereo); density 0..1 | -34 | -34.0 | -48.0 | +0.00 |
| 2 | 0.300 | 9.0 | pop | pop | -12 | -18.0 | -32.0 | +0.00 |
| 3 | 1.333 | 40.0 | swish | short high swing (sword, arrow, tail) | -17 | -23.0 | -37.0 | +0.00 |
| 4 | 1.533 | 46.0 | swish | short high swing (sword, arrow, tail) | -17 | -23.0 | -37.0 | +0.00 |
| 5 | 1.733 | 52.0 | swish | short high swing (sword, arrow, tail) | -17 | -23.0 | -37.0 | +0.00 |
| 6 | 1.933 | 58.0 | swish | short high swing (sword, arrow, tail) | -17 | -23.0 | -37.0 | +0.00 |
| 7 | 2.133 | 64.0 | swish | short high swing (sword, arrow, tail) | -17 | -23.0 | -37.0 | +0.00 |
| 8 | 2.333 | 70.0 | swish | short high swing (sword, arrow, tail) | -17 | -23.0 | -37.0 | +0.00 |
| 9 | 2.600 | 78.0 | creak | stick-slip creak: f0 pitch, rough | -18 | -24.0 | -38.0 | +0.00 |
| 10 | 3.100 | 93.0 | whoosh | air sweep: dir up / down / none | -10 | -16.0 | -30.0 | +0.00 |
| 11 | 3.200 | 96.0 | thunk | dull hit; mat = wood / stone / earth / flesh / hollow / metal {"mat": "hollow", "size": 1.5} | -6 | -12.0 | -26.0 | +0.00 |
| 12 | 4.333 | 130.0 | swish | short high swing (sword, arrow, tail) | -9 | -15.0 | -29.0 | +0.00 |
| 13 | 5.067 | 152.0 | boing | cartoon spring | -7 | -13.0 | -27.0 | +0.00 |
| 14 | 5.167 | 155.0 | clang | struck metal plate: f = pitch, size {"d": 0.5, "f": 300} | -16 | -22.0 | -36.0 | +0.00 |
| 15 | 5.933 | 178.0 | splat | wet splat | -10 | -16.0 | -30.0 | +0.00 |
| 16 | 6.133 | 184.0 | sad_trombone | comedic failure: four falling wah notes {"d": 0.9} | -18 | -24.0 | -38.0 | +0.00 |
| 17 | 6.800 | 204.0 | sting_hit | bright orchestral stab (surprise) | -16 | -22.0 | -36.0 | +0.00 |
| 18 | 6.933 | 208.0 | scrape | rough scrape (helmet lifted, metal on stone) | -13 | -19.0 | -33.0 | +0.00 |
| 19 | 7.133 | 214.0 | scrape | rough scrape (helmet lifted, metal on stone) | -13 | -19.0 | -33.0 | +0.00 |
| 20 | 7.333 | 220.0 | scrape | rough scrape (helmet lifted, metal on stone) | -13 | -19.0 | -33.0 | +0.00 |
| 21 | 7.533 | 226.0 | scrape | rough scrape (helmet lifted, metal on stone) | -13 | -19.0 | -33.0 | +0.00 |
| 22 | 7.733 | 232.0 | scrape | rough scrape (helmet lifted, metal on stone) | -13 | -19.0 | -33.0 | +0.00 |
| 23 | 7.933 | 238.0 | scrape | rough scrape (helmet lifted, metal on stone) | -13 | -19.0 | -33.0 | +0.00 |
| 24 | 8.133 | 244.0 | scrape | rough scrape (helmet lifted, metal on stone) | -13 | -19.0 | -33.0 | +0.00 |
| 25 | 8.400 | 252.0 | snap | wood snap / beam breaking, with splinter ticks | -10 | -16.0 | -30.0 | +0.00 |
| 26 | 8.667 | 260.0 | pop | pop | -8 | -14.0 | -28.0 | +0.00 |
| 27 | 8.767 | 263.0 | ting | bright glint / ting for a detail catching the light | -14 | -20.0 | -34.0 | +0.00 |
| 28 | 9.667 | 290.0 | chime | soft ascending chime (glockenspiel) | -10 | -16.0 | -30.0 | +0.00 |
| 29 | 10.400 | 312.0 | creak | stick-slip creak: f0 pitch, rough | -13 | -19.0 | -33.0 | +0.00 |
| 30 | 11.400 | 342.0 | squeak | squeak | -14 | -20.0 | -34.0 | +0.00 |
| 31 | 12.067 | 362.0 | creak | stick-slip creak: f0 pitch, rough | -15 | -21.0 | -35.0 | +0.00 |
| 32 | 13.000 | 390.0 | slide_whistle | slide whistle f0 -> f1 {"f0": 1200, "f1": 350} | -13 | -19.0 | -33.0 | +0.00 |
| 33 | 13.967 | 419.0 | clang | struck metal plate: f = pitch, size {"d": 0.8, "f": 240} | -7 | -13.0 | -27.0 | +0.00 |
| 34 | 13.967 | 419.0 | thunk | dull hit; mat = wood / stone / earth / flesh / hollow / metal {"mat": "earth", "size": 1.4} | -5 | -11.0 | -25.0 | +0.00 |
| 35 | 14.667 | 440.0 | whoosh | air sweep: dir up / down / none | -10 | -16.0 | -30.0 | +0.00 |
| 36 | 15.533 | 466.0 | clink | small bright metal/glass tap | -9 | -15.0 | -29.0 | +0.00 |
| 37 | 15.533 | 466.0 | thunk | dull hit; mat = wood / stone / earth / flesh / hollow / metal {"mat": "metal", "size": 0.7} | -12 | -18.0 | -32.0 | +0.00 |
| 38 | 16.200 | 486.0 | clink | small bright metal/glass tap | -9 | -15.0 | -29.0 | +0.00 |
| 39 | 16.200 | 486.0 | thunk | dull hit; mat = wood / stone / earth / flesh / hollow / metal {"mat": "metal", "size": 0.7} | -12 | -18.0 | -32.0 | +0.00 |
| 40 | 16.833 | 505.0 | creak | stick-slip creak: f0 pitch, rough | -17 | -23.0 | -37.0 | +0.00 |
| 41 | 17.667 | 530.0 | chime | soft ascending chime (glockenspiel) | -10 | -16.0 | -30.0 | +0.00 |
| 42 | 18.667 | 560.0 | whoosh | air sweep: dir up / down / none | -10 | -16.0 | -30.0 | +0.00 |
| 43 | 18.933 | 568.0 | debris | small stones tumbling | -13 | -19.0 | -33.0 | +0.00 |
| 44 | 19.000 | 570.0 | thunk | dull hit; mat = wood / stone / earth / flesh / hollow / metal {"mat": "stone", "size": 0.5} | -14 | -20.0 | -34.0 | +0.00 |
| 45 | 19.167 | 575.0 | thunk | dull hit; mat = wood / stone / earth / flesh / hollow / metal {"mat": "stone", "size": 0.5} | -14 | -20.0 | -34.0 | +0.00 |
| 46 | 19.333 | 580.0 | thunk | dull hit; mat = wood / stone / earth / flesh / hollow / metal {"mat": "stone", "size": 0.5} | -14 | -20.0 | -34.0 | +0.00 |
| 47 | 19.500 | 585.0 | thunk | dull hit; mat = wood / stone / earth / flesh / hollow / metal {"mat": "stone", "size": 0.5} | -14 | -20.0 | -34.0 | +0.00 |
| 48 | 19.667 | 590.0 | thunk | dull hit; mat = wood / stone / earth / flesh / hollow / metal {"mat": "stone", "size": 0.5} | -14 | -20.0 | -34.0 | +0.00 |
| 49 | 19.833 | 595.0 | thunk | dull hit; mat = wood / stone / earth / flesh / hollow / metal {"mat": "stone", "size": 0.5} | -14 | -20.0 | -34.0 | +0.00 |
| 50 | 20.000 | 600.0 | thunk | dull hit; mat = wood / stone / earth / flesh / hollow / metal {"mat": "stone", "size": 0.5} | -14 | -20.0 | -34.0 | +0.00 |
| 51 | 20.167 | 605.0 | thunk | dull hit; mat = wood / stone / earth / flesh / hollow / metal {"mat": "stone", "size": 0.5} | -14 | -20.0 | -34.0 | +0.00 |
| 52 | 20.400 | 612.0 | fire (bed, integrated) | BED: fire roar and crackles | -15 | -15.0 | -29.0 | +0.00 |
| 53 | 20.733 | 622.0 | sting_hit | bright orchestral stab (surprise) | -13 | -19.0 | -33.0 | +0.00 |
| 54 | 21.867 | 656.0 | whoosh | air sweep: dir up / down / none | -10 | -16.0 | -30.0 | +0.00 |
| 55 | 22.000 | 660.0 | zip | cartoon zip: fast rising whoosh with a tone | -16 | -22.0 | -36.0 | +0.00 |
| 56 | 22.467 | 674.0 | clang | struck metal plate: f = pitch, size {"d": 0.3, "f": 700} | -13 | -19.0 | -33.0 | +0.00 |
| 57 | 22.733 | 682.0 | clang | struck metal plate: f = pitch, size {"d": 0.3, "f": 760} | -13 | -19.0 | -33.0 | +0.00 |
| 58 | 23.000 | 690.0 | clang | struck metal plate: f = pitch, size {"d": 0.3, "f": 820} | -13 | -19.0 | -33.0 | +0.00 |
| 59 | 23.267 | 698.0 | clang | struck metal plate: f = pitch, size {"d": 0.3, "f": 880} | -13 | -19.0 | -33.0 | +0.00 |
| 60 | 23.333 | 700.0 | slide_whistle | slide whistle f0 -> f1 {"f0": 400, "f1": 900} | -14 | -20.0 | -34.0 | +0.00 |
| 61 | 24.533 | 736.0 | chime | soft ascending chime (glockenspiel) | -10 | -16.0 | -30.0 | +0.00 |
| 62 | 25.567 | 767.0 | riser | tension build, pitch and noise rise to the end {"d": 0.8} | -20 | -26.0 | -40.0 | +0.00 |
| 63 | 26.067 | 782.0 | clock_tick | n clock ticks alternating tick / tock {"n": 8, "gap": 0.13} | -10 | -16.0 | -30.0 | +0.00 |
| 64 | 27.000 | 810.0 | riser | tension build, pitch and noise rise to the end {"d": 1.2} | -18 | -24.0 | -38.0 | +0.00 |
| 65 | 27.533 | 826.0 | fire (bed, integrated) | BED: fire roar and crackles | -22 | -22.0 | -36.0 | +0.00 |
| 66 | 28.267 | 848.0 | splat | wet splat | -13 | -19.0 | -33.0 | +0.00 |
| 67 | 28.333 | 850.0 | sting_hit | bright orchestral stab (surprise) | -14 | -20.0 | -34.0 | +0.00 |
| 68 | 28.400 | 852.0 | steam_hiss | steam release | -14 | -20.0 | -34.0 | +0.00 |
| 69 | 30.400 | 912.0 | whoosh | air sweep: dir up / down / none | -10 | -16.0 | -30.0 | +0.00 |
| 70 | 31.133 | 934.0 | thunk | dull hit; mat = wood / stone / earth / flesh / hollow / metal {"mat": "wood", "size": 0.9} | -8 | -14.0 | -28.0 | +0.00 |
| 71 | 31.400 | 942.0 | sparkle | random high twinkles | -12 | -18.0 | -32.0 | +0.00 |
| 72 | 31.933 | 958.0 | creak | stick-slip creak: f0 pitch, rough | -18 | -24.0 | -38.0 | +0.00 |
| 73 | 32.867 | 986.0 | chime | soft ascending chime (glockenspiel) | -10 | -16.0 | -30.0 | +0.00 |
| 74 | 33.933 | 1018.0 | whoosh | air sweep: dir up / down / none | -10 | -16.0 | -30.0 | +0.00 |
| 75 | 34.333 | 1030.0 | debris | small stones tumbling | -18 | -24.0 | -38.0 | +0.00 |
| 76 | 35.667 | 1070.0 | downer | falling pitch and noise (collapse, loss) | -18 | -24.0 | -38.0 | +0.00 |
| 77 | 37.067 | 1112.0 | swish | short high swing (sword, arrow, tail) | -12 | -18.0 | -32.0 | +0.00 |
| 78 | 38.000 | 1140.0 | clink | small bright metal/glass tap | -11 | -17.0 | -31.0 | +0.00 |
| 79 | 38.933 | 1168.0 | knock | n knocks on wood, gap seconds apart {"n": 1} | -15 | -21.0 | -35.0 | +0.00 |
| 80 | 39.067 | 1172.0 | knock | n knocks on wood, gap seconds apart {"n": 1} | -15 | -21.0 | -35.0 | +0.00 |
| 81 | 39.200 | 1176.0 | knock | n knocks on wood, gap seconds apart {"n": 1} | -15 | -21.0 | -35.0 | +0.00 |
| 82 | 39.333 | 1180.0 | knock | n knocks on wood, gap seconds apart {"n": 1} | -15 | -21.0 | -35.0 | +0.00 |
| 83 | 39.467 | 1184.0 | knock | n knocks on wood, gap seconds apart {"n": 1} | -15 | -21.0 | -35.0 | +0.00 |
| 84 | 39.600 | 1188.0 | knock | n knocks on wood, gap seconds apart {"n": 1} | -15 | -21.0 | -35.0 | +0.00 |
| 85 | 39.733 | 1192.0 | debris | small stones tumbling | -14 | -20.0 | -34.0 | +0.00 |
| 86 | 39.733 | 1192.0 | knock | n knocks on wood, gap seconds apart {"n": 1} | -15 | -21.0 | -35.0 | +0.00 |
| 87 | 41.133 | 1234.0 | clang | struck metal plate: f = pitch, size {"d": 0.4, "f": 520} | -13 | -19.0 | -33.0 | +0.00 |
| 88 | 42.467 | 1274.0 | chime | soft ascending chime (glockenspiel) | -10 | -16.0 | -30.0 | +0.00 |
| 89 | 43.700 | 1311.0 | whoosh | air sweep: dir up / down / none | -10 | -16.0 | -30.0 | +0.00 |
| 90 | 43.733 | 1312.0 | fire (bed, integrated) | BED: fire roar and crackles | -20 | -20.0 | -34.0 | +0.00 |
| 91 | 45.333 | 1360.0 | thunk | dull hit; mat = wood / stone / earth / flesh / hollow / metal {"mat": "metal", "size": 1.2} | -8 | -14.0 | -28.0 | +0.00 |
| 92 | 45.533 | 1366.0 | steam_hiss | steam release | -15 | -21.0 | -35.0 | +0.00 |
| 93 | 46.000 | 1380.0 | sad_trombone | comedic failure: four falling wah notes {"d": 0.9} | -19 | -25.0 | -39.0 | +0.00 |
| 94 | 48.333 | 1450.0 | scrape | rough scrape (helmet lifted, metal on stone) | -15 | -21.0 | -35.0 | +0.00 |
| 95 | 48.600 | 1458.0 | scrape | rough scrape (helmet lifted, metal on stone) | -15 | -21.0 | -35.0 | +0.00 |
| 96 | 48.867 | 1466.0 | scrape | rough scrape (helmet lifted, metal on stone) | -15 | -21.0 | -35.0 | +0.00 |
| 97 | 49.433 | 1483.0 | scrape | rough scrape (helmet lifted, metal on stone) | -15 | -21.0 | -35.0 | +0.00 |
| 98 | 49.700 | 1491.0 | scrape | rough scrape (helmet lifted, metal on stone) | -15 | -21.0 | -35.0 | +0.00 |
| 99 | 49.967 | 1499.0 | scrape | rough scrape (helmet lifted, metal on stone) | -15 | -21.0 | -35.0 | +0.00 |
| 100 | 50.333 | 1510.0 | pop | pop | -10 | -16.0 | -30.0 | +0.00 |
| 101 | 51.067 | 1532.0 | pop | pop | -10 | -16.0 | -30.0 | +0.00 |
| 102 | 51.767 | 1553.0 | wind (bed, integrated) | BED: wind with gusts (stereo); whistle 0..1 | -24 | -24.0 | -38.0 | +0.00 |
| 103 | 51.867 | 1556.0 | clink | small bright metal/glass tap | -13 | -19.0 | -33.0 | +0.00 |
| 104 | 52.467 | 1574.0 | clink | small bright metal/glass tap | -13 | -19.0 | -33.0 | +0.00 |
| 105 | 52.933 | 1588.0 | chime | soft ascending chime (glockenspiel) | -10 | -16.0 | -30.0 | +0.00 |
| 106 | 54.267 | 1628.0 | whoosh | air sweep: dir up / down / none | -10 | -16.0 | -30.0 | +0.00 |
| 107 | 54.733 | 1642.0 | splat | wet splat | -11 | -17.0 | -31.0 | +0.00 |
| 108 | 54.900 | 1647.0 | splat | wet splat | -13 | -19.0 | -33.0 | +0.00 |
| 109 | 55.333 | 1660.0 | steam_hiss | steam release | -17 | -23.0 | -37.0 | +0.00 |
| 110 | 56.400 | 1692.0 | sad_trombone | comedic failure: four falling wah notes {"d": 0.9} | -18 | -24.0 | -38.0 | +0.00 |
| 111 | 57.933 | 1738.0 | clang | struck metal plate: f = pitch, size {"d": 0.3, "f": 600} | -15 | -21.0 | -35.0 | +0.00 |
| 112 | 58.400 | 1752.0 | clang | struck metal plate: f = pitch, size {"d": 0.3, "f": 660} | -15 | -21.0 | -35.0 | +0.00 |
| 113 | 59.067 | 1772.0 | clink | small bright metal/glass tap | -14 | -20.0 | -34.0 | +0.00 |
| 114 | 59.300 | 1779.0 | clink | small bright metal/glass tap | -14 | -20.0 | -34.0 | +0.00 |
| 115 | 59.533 | 1786.0 | clink | small bright metal/glass tap | -14 | -20.0 | -34.0 | +0.00 |
| 116 | 59.767 | 1793.0 | clink | small bright metal/glass tap | -14 | -20.0 | -34.0 | +0.00 |
| 117 | 60.000 | 1800.0 | clink | small bright metal/glass tap | -14 | -20.0 | -34.0 | +0.00 |
| 118 | 60.233 | 1807.0 | clink | small bright metal/glass tap | -14 | -20.0 | -34.0 | +0.00 |
| 119 | 60.467 | 1814.0 | clink | small bright metal/glass tap | -14 | -20.0 | -34.0 | +0.00 |
| 120 | 60.700 | 1821.0 | clink | small bright metal/glass tap | -14 | -20.0 | -34.0 | +0.00 |
| 121 | 60.933 | 1828.0 | clink | small bright metal/glass tap | -14 | -20.0 | -34.0 | +0.00 |
| 122 | 61.167 | 1835.0 | clink | small bright metal/glass tap | -14 | -20.0 | -34.0 | +0.00 |
| 123 | 61.900 | 1857.0 | chime | soft ascending chime (glockenspiel) | -10 | -16.0 | -30.0 | +0.00 |
| 124 | 62.200 | 1866.0 | splat | wet splat | -12 | -18.0 | -32.0 | +0.00 |
| 125 | 62.500 | 1875.0 | steam_hiss | steam release | -18 | -24.0 | -38.0 | +0.00 |
| 126 | 63.767 | 1913.0 | whoosh | air sweep: dir up / down / none | -10 | -16.0 | -30.0 | +0.00 |
| 127 | 64.500 | 1935.0 | scrape | rough scrape (helmet lifted, metal on stone) | -12 | -18.0 | -32.0 | +0.00 |
| 128 | 64.733 | 1942.0 | stomp | heavy stamp on the ground (spear butt, boot) | -16 | -22.0 | -36.0 | +0.00 |
| 129 | 65.000 | 1950.0 | scrape | rough scrape (helmet lifted, metal on stone) | -12 | -18.0 | -32.0 | +0.00 |
| 130 | 65.233 | 1957.0 | stomp | heavy stamp on the ground (spear butt, boot) | -16 | -22.0 | -36.0 | +0.00 |
| 131 | 65.500 | 1965.0 | scrape | rough scrape (helmet lifted, metal on stone) | -12 | -18.0 | -32.0 | +0.00 |
| 132 | 65.733 | 1972.0 | stomp | heavy stamp on the ground (spear butt, boot) | -16 | -22.0 | -36.0 | +0.00 |
| 133 | 66.000 | 1980.0 | scrape | rough scrape (helmet lifted, metal on stone) | -12 | -18.0 | -32.0 | +0.00 |
| 134 | 66.233 | 1987.0 | stomp | heavy stamp on the ground (spear butt, boot) | -16 | -22.0 | -36.0 | +0.00 |
| 135 | 66.500 | 1995.0 | scrape | rough scrape (helmet lifted, metal on stone) | -12 | -18.0 | -32.0 | +0.00 |
| 136 | 66.733 | 2002.0 | stomp | heavy stamp on the ground (spear butt, boot) | -16 | -22.0 | -36.0 | +0.00 |
| 137 | 67.000 | 2010.0 | scrape | rough scrape (helmet lifted, metal on stone) | -12 | -18.0 | -32.0 | +0.00 |
| 138 | 67.233 | 2017.0 | stomp | heavy stamp on the ground (spear butt, boot) | -16 | -22.0 | -36.0 | +0.00 |
| 139 | 67.500 | 2025.0 | scrape | rough scrape (helmet lifted, metal on stone) | -12 | -18.0 | -32.0 | +0.00 |
| 140 | 67.733 | 2032.0 | stomp | heavy stamp on the ground (spear butt, boot) | -16 | -22.0 | -36.0 | +0.00 |
| 141 | 68.000 | 2040.0 | scrape | rough scrape (helmet lifted, metal on stone) | -12 | -18.0 | -32.0 | +0.00 |
| 142 | 68.233 | 2047.0 | stomp | heavy stamp on the ground (spear butt, boot) | -16 | -22.0 | -36.0 | +0.00 |
| 143 | 68.533 | 2056.0 | applause (bed, integrated) | BED: applause (stereo) | -20 | -20.0 | -34.0 | +0.00 |
| 144 | 69.867 | 2096.0 | clink | small bright metal/glass tap | -10 | -16.0 | -30.0 | +0.00 |
| 145 | 71.600 | 2148.0 | pop | pop | -9 | -15.0 | -29.0 | +0.00 |
| 146 | 72.133 | 2164.0 | pop | pop | -9 | -15.0 | -29.0 | +0.00 |
| 147 | 72.867 | 2186.0 | chime | soft ascending chime (glockenspiel) | -10 | -16.0 | -30.0 | +0.00 |
| 148 | 72.933 | 2188.0 | slide_whistle | slide whistle f0 -> f1 {"f0": 500, "f1": 1100} | -14 | -20.0 | -34.0 | +0.00 |
| 149 | 73.933 | 2218.0 | sting_hit | bright orchestral stab (surprise) | -17 | -23.0 | -37.0 | +0.00 |
| 150 | 75.167 | 2255.0 | clink | small bright metal/glass tap | -13 | -19.0 | -33.0 | +0.00 |
| 151 | 75.733 | 2272.0 | clink | small bright metal/glass tap | -13 | -19.0 | -33.0 | +0.00 |
| 152 | 76.333 | 2290.0 | clink | small bright metal/glass tap | -13 | -19.0 | -33.0 | +0.00 |
| 153 | 76.867 | 2306.0 | clink | small bright metal/glass tap | -13 | -19.0 | -33.0 | +0.00 |
| 154 | 77.667 | 2330.0 | thunk | dull hit; mat = wood / stone / earth / flesh / hollow / metal {"mat": "wood", "size": 0.9} | -9 | -15.0 | -29.0 | +0.00 |
| 155 | 78.233 | 2347.0 | thunk | dull hit; mat = wood / stone / earth / flesh / hollow / metal {"mat": "wood", "size": 0.9} | -9 | -15.0 | -29.0 | +0.00 |
| 156 | 78.800 | 2364.0 | thunk | dull hit; mat = wood / stone / earth / flesh / hollow / metal {"mat": "wood", "size": 0.9} | -9 | -15.0 | -29.0 | +0.00 |
| 157 | 79.467 | 2384.0 | chime | soft ascending chime (glockenspiel) | -10 | -16.0 | -30.0 | +0.00 |
| 158 | 79.733 | 2392.0 | clink | small bright metal/glass tap | -12 | -18.0 | -32.0 | +0.00 |
| 159 | 80.167 | 2405.0 | riser | tension build, pitch and noise rise to the end {"d": 0.7} | -22 | -28.0 | -42.0 | +0.00 |
| 160 | 83.533 | 2506.0 | pop | pop | -11 | -17.0 | -31.0 | +0.00 |
| 161 | 83.833 | 2515.0 | pop | pop | -11 | -17.0 | -31.0 | +0.00 |
| 162 | 84.133 | 2524.0 | pop | pop | -11 | -17.0 | -31.0 | +0.00 |
| 163 | 85.533 | 2566.0 | crumple | paper crumple | -10 | -16.0 | -30.0 | +0.00 |
| 164 | 86.600 | 2598.0 | splat | wet splat | -12 | -18.0 | -32.0 | +0.00 |
| 165 | 88.267 | 2648.0 | scrape | rough scrape (helmet lifted, metal on stone) | -15 | -21.0 | -35.0 | +0.00 |
| 166 | 88.533 | 2656.0 | scrape | rough scrape (helmet lifted, metal on stone) | -15 | -21.0 | -35.0 | +0.00 |
| 167 | 88.800 | 2664.0 | scrape | rough scrape (helmet lifted, metal on stone) | -15 | -21.0 | -35.0 | +0.00 |
| 168 | 89.067 | 2672.0 | scrape | rough scrape (helmet lifted, metal on stone) | -15 | -21.0 | -35.0 | +0.00 |
| 169 | 89.800 | 2694.0 | powerup | rising arpeggio sparkle | -13 | -19.0 | -33.0 | +0.00 |
| 170 | 90.733 | 2722.0 | whoosh | air sweep: dir up / down / none | -10 | -16.0 | -30.0 | +0.00 |
| 171 | 91.467 | 2744.0 | riser | tension build, pitch and noise rise to the end {"d": 1.6} | -21 | -27.0 | -41.0 | +0.00 |
| 172 | 92.000 | 2760.0 | creak | stick-slip creak: f0 pitch, rough | -20 | -26.0 | -40.0 | +0.00 |
| 173 | 92.200 | 2766.0 | ting | bright glint / ting for a detail catching the light | -14 | -20.0 | -34.0 | +0.00 |
| 174 | 93.000 | 2790.0 | ting | bright glint / ting for a detail catching the light | -14 | -20.0 | -34.0 | +0.00 |
| 175 | 93.800 | 2814.0 | ting | bright glint / ting for a detail catching the light | -13 | -19.0 | -33.0 | +0.00 |
| 176 | 94.300 | 2829.0 | whoosh | air sweep: dir up / down / none | -10 | -16.0 | -30.0 | +0.00 |
| 177 | 94.667 | 2840.0 | sting_hit | bright orchestral stab (surprise) | -18 | -24.0 | -38.0 | +0.00 |
| 178 | 95.067 | 2852.0 | clink | small bright metal/glass tap | -11 | -17.0 | -31.0 | +0.00 |
| 179 | 95.533 | 2866.0 | chime | soft ascending chime (glockenspiel) | -16 | -22.0 | -36.0 | +0.00 |
| 180 | 96.600 | 2898.0 | slide_whistle | slide whistle f0 -> f1 {"f0": 900, "f1": 400} | -17 | -23.0 | -37.0 | +0.00 |
| 181 | 97.500 | 2925.0 | clink | small bright metal/glass tap | -11 | -17.0 | -31.0 | +0.00 |
| 182 | 98.133 | 2944.0 | chime | soft ascending chime (glockenspiel) | -10 | -16.0 | -30.0 | +0.00 |
| 183 | 99.367 | 2981.0 | whoosh | air sweep: dir up / down / none | -10 | -16.0 | -30.0 | +0.00 |
| 184 | 99.567 | 2987.0 | sting_dread | dark orchestral sting: sub hit + brass cluster | -19 | -25.0 | -39.0 | +0.00 |
| 185 | 101.400 | 3042.0 | bonk | cartoon bonk | -9 | -15.0 | -29.0 | +0.00 |
| 186 | 102.533 | 3076.0 | bonk | cartoon bonk | -9 | -15.0 | -29.0 | +0.00 |
| 187 | 103.467 | 3104.0 | chime | soft ascending chime (glockenspiel) | -9 | -15.0 | -29.0 | +0.00 |
| 188 | 103.533 | 3106.0 | sparkle | random high twinkles | -12 | -18.0 | -32.0 | +0.00 |
