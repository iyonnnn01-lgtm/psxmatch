# Starting from only a voice recording and a script

When the person gives only audio and narration, everything else (cast, outfits, places, camera, music, effects) is chosen by the skill. Before a long render, check the following; each point comes from how the pipeline works.

**What the person should give:** the audio file and the script text exactly as read (timing and captions are matched against it). Optional, 3-4 lines: era and place of each part, who the main character is (age, job), what to avoid.

**What the pipeline does NOT fix**
- Noise, echo or music in the recording: the mix is gain-only (no denoise, no EQ) and the same noise makes word timing worse. Ask for a quiet room, one narrator, a steady pace, a pause after each sentence; clean the file elsewhere first if needed.
- Abstract scripts (opinion, tips, lists, advice) have nothing to draw: every sentence needs an object or an action.
- Words read differently from the text ("km", "%", digits): captions and timing drift. Numbers as words, no abbreviations.
- Whisper failing: `tools/timing.py` now prints a WARNING with the reason and falls back to estimated times (silence-align). Do not render on estimated times without telling the person.
- Nobody can listen to the result here: ask the person to listen to the final audio and give notes.

**Before the full render**
1. Show the place table (`docs/locations.md`, section "When the narration happens in one room") and wait for approval.
2. Make the stills sheet at phone size (`tools/sheet.py`) and let the person judge faces, captions and place changes.
3. Only then the full render (hours; use the GitHub render, `docs/ci.md`).

**Ask once, if not already said:** platform and goal, tone and audience, narrator voice, music mood, things to avoid, whether the outfits stay the same across videos, what to deliver besides the MP4 (title, description, hashtags are not produced by the skill), and whether a GitHub repo and token exist.
