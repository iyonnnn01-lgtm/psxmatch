# Soundtrack cue sheet

Music: own score (`music.py`), played by: FluidSynth + FluidR3_GM.sf2 (recorded instruments; FluidR3 GM is MIT licensed).
SFX: synthesized from code (`sfx.py` + `sfxlib.py` + `story_sfx.py`), no recordings or samples.
Voice = `voice/voice.wav`, gain only (no EQ, no compression, no pitch).

## Files
| file | content |
|---|---|
| `mix.wav` | final mix, 48 kHz, stereo, 24-bit, 1,920,000 samples = 40.000 s |
| `stem_voice.wav` / `stem_music.wav` / `stem_sfx.wav` | stems at mix gain (they sum to the mix before the master limiter) |

## Master loudness (own BS.1770-4 meter)
- Integrated **-14.0 LUFS**, true peak **-2.0 dBTP**, LRA 4.1 LU, max momentary -10.5 LUFS, max short-term -11.3 LUFS
- Stems: voice -99.0 LUFS, music -15.8 LUFS, sfx -16.4 LUFS (voice gain +19.40 dB, same gain on every stem)
- Master limiter (4x oversampled look-ahead, ceiling -2.0 dBTP): max gain reduction 8.84 dB, active (>0.1 dB) on 18.54 % of samples, >0.5 dB on 9.00 %

ffmpeg ebur128 cross-check:
```
Summary:
  Integrated loudness:
    I:         -14.0 LUFS
    Threshold: -24.0 LUFS
  Loudness range:
    LRA:         4.1 LU
    Threshold: -34.0 LUFS
    LRA low:   -15.7 LUFS
    LRA high:  -11.5 LUFS
  True peak:
    Peak:       -1.9 dBFS
```

## Voice on top: per-section loudness (LUFS, integrated per stem, at mix gain)
bed = music + sfx. margin = voice - bed (integrated over the section). speech median / p10 = median and 10th percentile of the 400 ms momentary margin (voice - bed) over windows centred on spoken words.

| section (shots) | time s | voice | music | sfx | bed | margin LU | speech median LU | speech p10 LU |
|---|---|---|---|---|---|---|---|---|
| dataran (1) | 0.00-5.00 | - | -16.6 | -18.1 | -14.4 | -84.6 | nan | nan |
| tambang (2) | 5.00-14.00 | - | -15.6 | -15.2 | -13.1 | -85.9 | nan | nan |
| jalur (3) | 14.00-24.00 | - | -16.7 | -18.5 | -14.7 | -84.3 | nan | nan |
| tanjakan (4) | 24.00-40.00 | - | -15.3 | -15.7 | -12.9 | -86.1 | nan | nan |

## Music map (the mood score, audio/score.json)
Music target per section, LU under the voice (after a -3 dB speech duck keyed from words.json): pembuka -13.0, tambang -12.0, pasir_kering -13.5, pasir_basah -12.5, tanjakan -12.0, jadi -11.0. Applied section gains (dB): pembuka -16.9, tambang -15.4, pasir_kering -17.4, pasir_basah -16.6, tanjakan -16.3, jadi -16.8.

Rides (music only, dB): none

- player: FluidSynth + FluidR3_GM.sf2 (recorded instruments; FluidR3 GM is MIT licensed)
- **pembuka** (curious) 0.00-5.00 s, key D major, 112 bpm, 4/4, chords I IV I V, intensity 0.65, level -11.0 LU; layers: bass:upright, pulse:pizz, perc:curious, melody:clarinet, fill:xylophone
- **tambang** (playful) 5.00-14.00 s, key D major, 112 bpm, 4/4, chords I IV V I, intensity 0.70, level -10.0 LU; layers: bass:upright, strum:ukulele, perc:kids, melody:xylophone, fill:glock
- **pasir_kering** (puzzle) 14.00-20.33 s, key D minor, 112 bpm, 4/4, chords i iv i V, intensity 0.55, level -11.5 LU; layers: bass:tuba, pulse:pizz, perc:tick, melody:bassoon, fill:marimba
- **pasir_basah** (discover) 20.33-24.00 s, key D major, 112 bpm, 4/4, chords I V IV V, intensity 0.75, level -10.5 LU; layers: bass:upright, strum:ukulele, arp:harp, perc:soft8, melody:glock, fill:xylophone
- **tanjakan** (playful) 24.00-34.73 s, key D major, 112 bpm, 4/4, chords I IV V I, intensity 0.85, level -10.0 LU; layers: bass:upright, strum:ukulele, perc:kids, melody:marimba, fill:glock, arp:glock
- **jadi** (celebrate) 34.73-40.00 s, key D major, 112 bpm, 4/4, chords I IV V I, intensity 0.90, level -9.0 LU; layers: bass:upright, strum:ukulele, perc:kids_full, melody:trumpet, arp:glock, brass:hits, pad:strings
- 39.02 s (frame 1171): final chord (resolve) rings out

## SFX events
Level convention: every EVENT has a naive level (LU vs the voice stem, as the event's max momentary loudness); applied = naive - 6 dB (standard mix rule) + distance/intensity offsets. BEDS are integrated loudness, not reduced. 'mix LUFS' = the event's max momentary loudness in the final mix (voice stem = -3.6 LUFS integrated). 

| # | time s | frame | cue | what | naive LU | applied LU | mix LUFS | pan |
|---|---|---|---|---|---|---|---|---|
| 1 | 0.000 | 0.0 | wind (bed, integrated) | BED: wind with gusts (stereo); whistle 0..1 | -31 | -31.0 | -34.6 | +0.00 |
| 2 | 0.067 | 2.0 | slide_whistle | slide whistle f0 -> f1 {"f0": 500, "f1": 1400} | -12 | -18.0 | -21.6 | +0.00 |
| 3 | 1.133 | 34.0 | powerup | rising arpeggio sparkle | -14 | -20.0 | -23.6 | +0.00 |
| 4 | 2.067 | 62.0 | bonk | cartoon bonk | -5 | -11.0 | -14.6 | +0.00 |
| 5 | 2.133 | 64.0 | sad_trombone | comedic failure: four falling wah notes {"d": 1.2} | -12 | -18.0 | -21.6 | +0.00 |
| 6 | 2.933 | 88.0 | zip | cartoon zip: fast rising whoosh with a tone | -8 | -14.0 | -17.6 | +0.00 |
| 7 | 2.970 | 89.1 | pop | pop | -10 | -16.0 | -19.6 | +0.00 |
| 8 | 3.130 | 93.9 | pop | pop | -10 | -16.0 | -19.6 | +0.00 |
| 9 | 3.300 | 99.0 | pop | pop | -10 | -16.0 | -19.6 | +0.00 |
| 10 | 3.470 | 104.1 | pop | pop | -10 | -16.0 | -19.6 | +0.00 |
| 11 | 3.800 | 114.0 | chime | soft ascending chime (glockenspiel) | -8 | -14.0 | -17.6 | +0.00 |
| 12 | 5.000 | 150.0 | whoosh | air sweep: dir up / down / none | -6 | -12.0 | -15.6 | +0.00 |
| 13 | 5.733 | 172.0 | pop | pop | -8 | -14.0 | -17.6 | +0.00 |
| 14 | 6.667 | 200.0 | clang | struck metal plate: f = pitch, size {"d": 0.5, "f": 880} | -15 | -21.0 | -24.6 | +0.00 |
| 15 | 6.667 | 200.0 | thunk | dull hit; mat = wood / stone / earth / flesh / hollow / metal {"mat": "stone", "size": 1.3} | -3 | -9.0 | -12.6 | +0.00 |
| 16 | 7.733 | 232.0 | clang | struck metal plate: f = pitch, size {"d": 0.5, "f": 880} | -15 | -21.0 | -24.6 | +0.00 |
| 17 | 7.733 | 232.0 | thunk | dull hit; mat = wood / stone / earth / flesh / hollow / metal {"mat": "stone", "size": 1.3} | -3 | -9.0 | -12.6 | +0.00 |
| 18 | 8.800 | 264.0 | clang | struck metal plate: f = pitch, size {"d": 0.5, "f": 880} | -15 | -21.0 | -24.6 | +0.00 |
| 19 | 8.800 | 264.0 | thunk | dull hit; mat = wood / stone / earth / flesh / hollow / metal {"mat": "stone", "size": 1.3} | -3 | -9.0 | -12.6 | +0.00 |
| 20 | 8.933 | 268.0 | snap | wood snap / beam breaking, with splinter ticks | -7 | -13.0 | -16.6 | +0.00 |
| 21 | 9.333 | 280.0 | stomp | heavy stamp on the ground (spear butt, boot) {"size": 2.0} | -3 | -9.0 | -12.6 | +0.00 |
| 22 | 9.367 | 281.0 | debris | small stones tumbling | -12 | -18.0 | -21.6 | +0.00 |
| 23 | 10.133 | 304.0 | swish | short high swing (sword, arrow, tail) | -8 | -14.0 | -17.6 | +0.00 |
| 24 | 11.200 | 336.0 | thunk | dull hit; mat = wood / stone / earth / flesh / hollow / metal {"mat": "wood", "size": 1.8} | -4 | -10.0 | -13.6 | +0.00 |
| 25 | 11.333 | 340.0 | creak | stick-slip creak: f0 pitch, rough | -12 | -18.0 | -21.6 | +0.00 |
| 26 | 11.867 | 356.0 | boing | cartoon spring | -9 | -15.0 | -18.6 | +0.00 |
| 27 | 11.867 | 356.0 | thunk | dull hit; mat = wood / stone / earth / flesh / hollow / metal {"mat": "metal"} | -6 | -12.0 | -15.6 | +0.00 |
| 28 | 12.467 | 374.0 | boing | cartoon spring | -9 | -15.0 | -18.6 | +0.00 |
| 29 | 12.467 | 374.0 | thunk | dull hit; mat = wood / stone / earth / flesh / hollow / metal {"mat": "metal"} | -6 | -12.0 | -15.6 | +0.00 |
| 30 | 13.133 | 394.0 | chime | soft ascending chime (glockenspiel) | -8 | -14.0 | -17.6 | +0.00 |
| 31 | 14.000 | 420.0 | whoosh | air sweep: dir up / down / none | -5 | -11.0 | -14.6 | +0.00 |
| 32 | 14.267 | 428.0 | creak | stick-slip creak: f0 pitch, rough | -10 | -16.0 | -19.6 | +0.00 |
| 33 | 15.067 | 452.0 | scrape | rough scrape (helmet lifted, metal on stone) {"d": 2.0} | -11 | -17.0 | -20.6 | +0.00 |
| 34 | 15.600 | 468.0 | sad_trombone | comedic failure: four falling wah notes {"d": 1.6} | -10 | -16.0 | -19.6 | +0.00 |
| 35 | 18.200 | 546.0 | pop | pop | -8 | -14.0 | -17.6 | +0.00 |
| 36 | 18.500 | 555.0 | water_pour | water poured {"d": 1.6} | -5 | -11.0 | -14.6 | +0.00 |
| 37 | 20.000 | 600.0 | splash | water splash (size) {"size": 0.6} | -12 | -18.0 | -21.6 | +0.00 |
| 38 | 20.333 | 610.0 | slide_whistle | slide whistle f0 -> f1 {"f0": 400, "f1": 1200} | -10 | -16.0 | -19.6 | +0.00 |
| 39 | 20.467 | 614.0 | scrape | rough scrape (helmet lifted, metal on stone) {"d": 2.4, "rough": 6.0} | -14 | -20.0 | -23.6 | +0.00 |
| 40 | 21.333 | 640.0 | powerup | rising arpeggio sparkle | -9 | -15.0 | -18.6 | +0.00 |
| 41 | 24.000 | 720.0 | whoosh | air sweep: dir up / down / none | -6 | -12.0 | -15.6 | +0.00 |
| 42 | 24.533 | 736.0 | clink | small bright metal/glass tap {"f": 1400} | -13 | -19.0 | -22.6 | +0.00 |
| 43 | 24.533 | 736.0 | pop | pop | -10 | -16.0 | -19.6 | +0.00 |
| 44 | 24.767 | 743.0 | clink | small bright metal/glass tap {"f": 1660} | -13 | -19.0 | -22.6 | +0.00 |
| 45 | 24.933 | 748.0 | chime | soft ascending chime (glockenspiel) | -10 | -16.0 | -19.6 | +0.00 |
| 46 | 25.000 | 750.0 | clink | small bright metal/glass tap {"f": 1920} | -13 | -19.0 | -22.6 | +0.00 |
| 47 | 25.000 | 750.0 | scrape | rough scrape (helmet lifted, metal on stone) {"d": 3.0, "rough": 9.0} | -15 | -21.0 | -24.6 | +0.00 |
| 48 | 25.233 | 757.0 | clink | small bright metal/glass tap {"f": 2180} | -13 | -19.0 | -22.6 | +0.00 |
| 49 | 25.467 | 764.0 | clink | small bright metal/glass tap {"f": 2440} | -13 | -19.0 | -22.6 | +0.00 |
| 50 | 28.867 | 866.0 | swish | short high swing (sword, arrow, tail) | -10 | -16.0 | -19.6 | +0.00 |
| 51 | 30.167 | 905.0 | stomp | heavy stamp on the ground (spear butt, boot) {"size": 2.0} | -4 | -10.0 | -13.6 | +0.00 |
| 52 | 30.167 | 905.0 | thunk | dull hit; mat = wood / stone / earth / flesh / hollow / metal {"mat": "stone", "pitch": 0.8} | -7 | -13.0 | -16.6 | +0.00 |
| 53 | 31.167 | 935.0 | stomp | heavy stamp on the ground (spear butt, boot) {"size": 1.8} | -4 | -10.0 | -13.6 | +0.00 |
| 54 | 31.167 | 935.0 | thunk | dull hit; mat = wood / stone / earth / flesh / hollow / metal {"mat": "stone", "pitch": 0.92} | -7 | -13.0 | -16.6 | +0.00 |
| 55 | 32.067 | 962.0 | stomp | heavy stamp on the ground (spear butt, boot) {"size": 1.6} | -4 | -10.0 | -13.6 | +0.00 |
| 56 | 32.067 | 962.0 | thunk | dull hit; mat = wood / stone / earth / flesh / hollow / metal {"mat": "stone", "pitch": 1.04} | -7 | -13.0 | -16.6 | +0.00 |
| 57 | 32.867 | 986.0 | stomp | heavy stamp on the ground (spear butt, boot) {"size": 1.4} | -4 | -10.0 | -13.6 | +0.00 |
| 58 | 32.867 | 986.0 | thunk | dull hit; mat = wood / stone / earth / flesh / hollow / metal {"mat": "stone", "pitch": 1.1600000000000001} | -7 | -13.0 | -16.6 | +0.00 |
| 59 | 33.600 | 1008.0 | stomp | heavy stamp on the ground (spear butt, boot) {"size": 1.2} | -4 | -10.0 | -13.6 | +0.00 |
| 60 | 33.600 | 1008.0 | thunk | dull hit; mat = wood / stone / earth / flesh / hollow / metal {"mat": "stone", "pitch": 1.28} | -7 | -13.0 | -16.6 | +0.00 |
| 61 | 34.067 | 1022.0 | riser | tension build, pitch and noise rise to the end {"d": 0.65} | -14 | -20.0 | -23.6 | +0.00 |
| 62 | 34.733 | 1042.0 | impact | cinematic boom: sub drop + body + tail | -4 | -10.0 | -13.6 | +0.00 |
| 63 | 34.767 | 1043.0 | cymbal | cymbal crash | -9 | -15.0 | -18.6 | +0.00 |
| 64 | 34.867 | 1046.0 | sparkle | random high twinkles | -9 | -15.0 | -18.6 | +0.00 |
| 65 | 35.000 | 1050.0 | applause (bed, integrated) | BED: applause (stereo) | -13 | -13.0 | -16.6 | +0.00 |
| 66 | 36.400 | 1092.0 | fanfare | short brass fanfare (midi notes, beats) | -9 | -15.0 | -18.6 | +0.00 |
| 67 | 36.833 | 1105.0 | slide_whistle | slide whistle f0 -> f1 {"f0": 900, "f1": 1500} | -14 | -20.0 | -23.6 | +0.00 |
| 68 | 37.500 | 1125.0 | sparkle | random high twinkles | -12 | -18.0 | -21.6 | +0.00 |
| 69 | 38.000 | 1140.0 | chime | soft ascending chime (glockenspiel) | -9 | -15.0 | -18.6 | +0.00 |
| 70 | 39.333 | 1180.0 | zip | cartoon zip: fast rising whoosh with a tone | -12 | -18.0 | -21.6 | +0.00 |
