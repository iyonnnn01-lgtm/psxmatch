# Soundtrack cue sheet

Music and SFX: synthesized from code (`music.py` + `instruments.py` + `voices.py`, `sfx.py` + `sfxlib.py` + `story_sfx.py`). No recordings, no samples: nothing to attribute, free for commercial use.
Voice = `voice/voice.wav`, gain only (no EQ, no compression, no pitch).

## Files
| file | content |
|---|---|
| `mix.wav` | final mix, 48 kHz, stereo, 24-bit, 1,680,000 samples = 35.000 s |
| `stem_voice.wav` / `stem_music.wav` / `stem_sfx.wav` | stems at mix gain (they sum to the mix before the master limiter) |

## Master loudness (own BS.1770-4 meter)
- Integrated **-14.0 LUFS**, true peak **-2.0 dBTP**, LRA 1.5 LU, max momentary -10.1 LUFS, max short-term -12.6 LUFS
- Stems: voice -99.0 LUFS, music -15.2 LUFS, sfx -18.8 LUFS (voice gain +19.41 dB, same gain on every stem)
- Master limiter (4x oversampled look-ahead, ceiling -2.0 dBTP): max gain reduction 2.26 dB, active (>0.1 dB) on 6.83 % of samples, >0.5 dB on 2.49 %

ffmpeg ebur128 cross-check:
```
Summary:
  Integrated loudness:
    I:         -14.0 LUFS
    Threshold: -24.0 LUFS
  Loudness range:
    LRA:         1.5 LU
    Threshold: -34.0 LUFS
    LRA low:   -14.6 LUFS
    LRA high:  -13.1 LUFS
  True peak:
    Peak:       -2.0 dBFS
```

## Voice on top: per-section loudness (LUFS, integrated per stem, at mix gain)
bed = music + sfx. margin = voice - bed (integrated over the section). speech median / p10 = median and 10th percentile of the 400 ms momentary margin (voice - bed) over windows centred on spoken words.

| section (shots) | time s | voice | music | sfx | bed | margin LU | speech median LU | speech p10 LU |
|---|---|---|---|---|---|---|---|---|
| office (1) | 0.00-8.73 | - | -15.6 | -19.0 | -14.3 | -84.7 | nan | nan |
| street_chase (2) | 8.73-15.67 | - | -15.4 | -19.3 | -13.9 | -85.1 | nan | nan |
| street_van (3) | 15.67-26.67 | - | -15.4 | -18.3 | -13.8 | -85.2 | nan | nan |
| office_end (4) | 26.67-35.00 | - | -14.6 | -18.3 | -13.7 | -85.3 | nan | nan |

## Music map (the mood score, audio/score.json)
Music target per section, LU under the voice (after a -3 dB speech duck keyed from words.json): tenggat -12.0, kejar -11.5, ujung jalan -12.0, selesai -11.0. Applied section gains (dB): tenggat -16.0, kejar -16.6, ujung jalan -17.3, selesai -16.5.

Rides (music only, dB): none

- **tenggat** (comedy) 0.00-8.70 s, key D minor, 112 bpm, 4/4, chords I vi ii V7, intensity 0.55, level -10.0 LU; layers: bass:pluck, perc:comedy, melody:marimba, pulse:stac
- **kejar** (chase) 8.70-16.30 s, key C minor, 150 bpm, 4/4, chords i VI VII i, intensity 0.85, level -9.5 LU; layers: bass:pluck, perc:driving, pulse:stac, pad:tremolo, brass:hits
- **ujung jalan** (cheerful) 16.30-26.70 s, key C major, 108 bpm, 4/4, chords I V vi IV, intensity 0.70, level -10.0 LU; layers: pad:warm, bass:pluck, perc:shuffle, melody:glock, arp:marimba
- **selesai** (triumph) 26.70-35.00 s, key C major, 116 bpm, 4/4, chords I IV V I, intensity 0.60, level -9.0 LU; layers: pad:strings, bass:tuba, perc:triumph, brass:hits, melody:horn
- 34.10 s (frame 1023): final chord (resolve) rings out

## SFX events
Level convention: every EVENT has a naive level (LU vs the voice stem, as the event's max momentary loudness); applied = naive - 6 dB (standard mix rule) + distance/intensity offsets. BEDS are integrated loudness, not reduced. 'mix LUFS' = the event's max momentary loudness in the final mix (voice stem = -3.6 LUFS integrated). 

| # | time s | frame | cue | what | naive LU | applied LU | mix LUFS | pan |
|---|---|---|---|---|---|---|---|---|
| 1 | 0.100 | 3.0 | camera_click | camera shutter | -10 | -16.0 | -19.6 | +0.00 |
| 2 | 2.000 | 60.0 | chime | soft ascending chime (glockenspiel) | -8 | -14.0 | -17.6 | +0.00 |
| 3 | 2.100 | 63.0 | cloth | cloth rustle | -16 | -22.0 | -25.6 | +0.00 |
| 4 | 3.650 | 109.5 | boing | cartoon spring | -6 | -12.0 | -15.6 | +0.00 |
| 5 | 3.800 | 114.0 | heartbeat | n heartbeats (lub-dub) {"n": 8} | -12 | -18.0 | -21.6 | +0.00 |
| 6 | 3.900 | 117.0 | step | n footsteps; mat = stone wood gravel grass sand snow mud metal carpet; gap seconds, weight {"n": 4, "mat": "carpet", "gap": 0.55, "weight": 0.9} | -14 | -20.0 | -23.6 | +0.70 |
| 7 | 5.800 | 174.0 | sting_hit | bright orchestral stab (surprise) | -5 | -11.0 | -14.6 | +0.00 |
| 8 | 6.670 | 200.1 | ting | bright glint / ting for a detail catching the light | -9 | -15.0 | -18.6 | +0.00 |
| 9 | 7.800 | 234.0 | riser | tension build, pitch and noise rise to the end | -10 | -16.0 | -19.6 | +0.00 |
| 10 | 9.430 | 282.9 | impact | cinematic boom: sub drop + body + tail | -8 | -14.0 | -17.6 | +0.00 |
| 11 | 9.430 | 282.9 | whoosh | air sweep: dir up / down / none {"dir": "down"} | -4 | -10.0 | -13.6 | +0.00 |
| 12 | 9.600 | 288.0 | alarm | alarm bell: rapid ringing | -18 | -24.0 | -27.6 | +0.00 |
| 13 | 9.600 | 288.0 | step | n footsteps; mat = stone wood gravel grass sand snow mud metal carpet; gap seconds, weight {"n": 34, "mat": "stone", "gap": 0.17, "weight": 1.0} | -13 | -19.0 | -22.6 | +0.00 |
| 14 | 10.100 | 303.0 | engine_hum (bed, integrated) | BED: engine hum; rpm = speed {"rpm": 1.3} | -27 | -27.0 | -30.6 | +0.00 |
| 15 | 10.200 | 306.0 | step | n footsteps; mat = stone wood gravel grass sand snow mud metal carpet; gap seconds, weight {"n": 30, "mat": "stone", "gap": 0.17, "weight": 1.0} | -14 | -20.0 | -23.6 | -0.30 |
| 16 | 16.200 | 486.0 | swish | short high swing (sword, arrow, tail) | -5 | -11.0 | -14.6 | +0.00 |
| 17 | 16.300 | 489.0 | whoosh | air sweep: dir up / down / none {"dir": "none"} | -5 | -11.0 | -14.6 | +0.00 |
| 18 | 17.000 | 510.0 | step | n footsteps; mat = stone wood gravel grass sand snow mud metal carpet; gap seconds, weight {"n": 14, "mat": "stone", "gap": 0.18, "weight": 1.0} | -13 | -19.0 | -22.6 | +0.00 |
| 19 | 18.700 | 561.0 | slide_whistle | slide whistle f0 -> f1 | -6 | -12.0 | -15.6 | +0.00 |
| 20 | 18.900 | 567.0 | boing | cartoon spring | -8 | -14.0 | -17.6 | +0.00 |
| 21 | 19.500 | 585.0 | sting_hit | bright orchestral stab (surprise) | -5 | -11.0 | -14.6 | +0.00 |
| 22 | 21.400 | 642.0 | coin | coin ring | -7 | -13.0 | -16.6 | +0.00 |
| 23 | 21.500 | 645.0 | sparkle | random high twinkles | -12 | -18.0 | -21.6 | +0.00 |
| 24 | 23.400 | 702.0 | sad_trombone | comedic failure: four falling wah notes | -9 | -15.0 | -18.6 | +0.00 |
| 25 | 26.200 | 786.0 | time_warp | time jump: reverse swell + chime + low thud | -6 | -12.0 | -15.6 | +0.00 |
| 26 | 27.330 | 819.9 | impact | cinematic boom: sub drop + body + tail | -7 | -13.0 | -16.6 | +0.00 |
| 27 | 27.400 | 822.0 | ting | bright glint / ting for a detail catching the light | -10 | -16.0 | -19.6 | +0.00 |
| 28 | 32.000 | 960.0 | applause (bed, integrated) | BED: applause (stereo) | -16 | -16.0 | -19.6 | +0.00 |
| 29 | 32.000 | 960.0 | powerup | rising arpeggio sparkle | -8 | -14.0 | -17.6 | +0.00 |
