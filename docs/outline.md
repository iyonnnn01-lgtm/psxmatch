# Intake, ideas, script, shot plan

## 1. Intake (always first)
If audio is attached, skip to the shot plan (§4); a script given with it is used for timing.
Otherwise ask one question: **"Where are you starting from?"**
- **Voiceover ready:** ask for the upload (plus script text if they have it: exact timing).
- **Script, need voiceover:** tighten it (§3), give recording tips, ask for the upload.
- **Need ideas and a script:** go to §2.
Also ask the target length if unsaid: default 55-75 s (`docs/story.md`). If the user gives no preference, use the defaults and say so.
**Language:** everything (ideas, script, shot plan, captions) follows the language the voiceover is or will be in; if unsaid, the language the user writes in. Supported: Indonesian and English. Pass it to the timing tool with `--lang id|en`.

## 2. Ten ideas
Exactly 10, numbered, one reply; ask for a number (or "more"). Each: **title** (5-8 words), **hook line** (first spoken sentence, a paradox stated as fact), **twist** (one line), **why it animates** (2-3 big visual moments; name the visual mode where one makes the mechanism visible, e.g. CUTAWAY or MICRO_FLOW), **true / disputed / legend** (say it plainly).
- One surprising story with a physical cause and effect you can show; a clear everyman; escalating stakes; a twist in the last line.
- The place must be buildable from simple 3D shapes + painted textures (towns, bridges, ships, castles, deserts, labs, palaces).
- Mix eras and themes (ancient, medieval, 1800s, modern, science, animals, inventions, accidents).
- Verify the key facts with a web search before offering anything as true; mark folklore as "legend says". Nothing graphic, nothing political, no living people as the butt of a joke.

## 3. Script (after they pick)
Narration only, ~3.7 words/s in English (30 s ≈ 110 words, 60 s ≈ 220, 90 s ≈ 330); Indonesian words are longer, about 2.8 words/s (2.6-3.0; 30 s ≈ 85 words, 60 s ≈ 170, 90 s ≈ 250; same figure as SKILL.md and docs/story.md, an estimate: read the script aloud and time it). Beats:
1. **Hook** (sentence 1, no setup): the absurd fact.
2. **Setting** in 1-2 lines: year, place, a concrete detail.
3. **Escalation** (4-6 beats, each bigger); others doubt or mock; one exaggeration joke.
4. **Snap / pivot:** the moment it breaks, or "You see," into the real mechanism with an everyday analogy.
5. **Consequence**, then a **callback twist** as the last words.
Plain spoken language of the voiceover, sentences of 8-15 words, numbers as words (timing is exact only then). English: contractions. Indonesian: everyday spoken Indonesian (bahasa lisan sehari-hari, not formal report style), short active sentences, no hard-to-say abbreviations (write "kilometer", not "km"; "persen", not "%"), foreign names spelled the way they are pronounced. Never describe what the viewer already sees. Jokes are researched facts.  Facts with their source first, then the script.
Reply with the script in a copyable block, word count and estimated length, a one-paragraph visual plan, recording tips (one steady warm narrator, no music, pauses at sentence ends), and the ask: **"Upload the voiceover when it's ready and I'll make the full video."** Keep the final text: it drives timing.

## 4. Cast table (before the shot plan)
One row per character: name | role in the story | wardrobe name + what changes (`wear`) | one recognisable thing | main colours. The cast must match the story's setting and period: pick every person from ONE era of `engine/wardrobe.ts` (`docs/characters.md` section 1: 53 names from present day, Indonesia, kingdoms, trades, tales, East Asia and Rome) and change pieces with `wear` (body colour, hat, hair, glasses, a held item). Keep each character identical in every shot (write it once in `src/outfits.ts`) and give each role a distinct body colour and hat. If no name fits, build a `Wear` by hand or add an entry to `wardrobe.ts`. The shot plan's "who is on screen" column refers to these names.
Add one more column, **action per beat**: for every beat of the script where the character is on screen, the thing they DO because of the story (walks, hammers, waves, listens to X, waits for Y, looks at Z, hands over W). "Stands there" is not an action. Beats where the character only listens or waits get a nod or a face change AND a `look` toward the speaker; real actions are poses, faces and held props (`pose`, `face`, `hold`, `look`; vocabulary in `docs/staging.md`). Write each cell as: who or what the figure looks at + pose / prop + face (e.g. `looks at clerk, offer + paper, smug`). Frontal only for a marked reaction close-up. `alive` runs under every pose. **The cell is a list of moves, not one pose**: a new pose or face about every 1.2-2 s of speech (`python3 acts.py` writes them from the narration).

## 5. Shot plan (`work/PLAN.md`, before any code)
One row per shot: frames, words, place, light (`day` | `golden`), camera key(s), who is on screen (pose, expression), foreground prop, effects, **camera job (`ESTABLISH` | `ACTION` | `INSERT` | `REACTION` | `MECHANISM` | `PAYOFF`, `docs/staging.md`)**, **faces + gesture per visible figure**, **visual mode (MODE | target or anchor | frames | why, see `docs/visual-modes.md`; none is fine)**, SFX cue.
- **Locations first:** list the places before the shots: at least 1 per 10 s of film (60 s = 6), each on screen 3 s or more in total, each a different set (`docs/locations.md`). Put the place name on every row.
- Frame 0 is already the hook image. Run `python3 shots.py` after `timing.py` and start from `work/shots.md` (`docs/camera.md`).
- Illustrate every sentence literally; props carry the jokes.
- Run the visual-mode trigger pass (`docs/visual-modes.md`) over the script before locking the plan: inside / invisible / culprit / feeling / hugeness / countdown in the narration pick CUTAWAY / MICRO_FLOW / HIGHLIGHT / PERCEPTION_FX / SCALE / TIMELAPSE (words, prices and verdicts are never a mode: they are said in the narration and shown by the captions). Max about 1 per 10 s of film (except the mechanism beat below; `docs/visual-modes.md`), never cut a human body. Do not ask the user.
- **Mark the pivot sentence** ("You see," / the real cause) and give it at least one mode shot with camera job `MECHANISM`; 2-3 in a row are fine there. Never draw the mechanism as people standing in a room (`docs/staging.md` section 3).
- **Give every shot one camera job** and let the camera follow the noun of each phrase (`work/match.md`): `ESTABLISH` -> `ACTION` -> `INSERT` (object named in the narration) -> `REACTION` (the only frontal close-up) -> ... -> `MECHANISM` -> `PAYOFF`. Neighbouring shots differ in job and size. Check against `docs/staging.md` section 2 and 4 before the code.
- Vary sizes: hook MS -> wide reveal -> two-shot -> insert on the key object -> reaction CU -> environment move for the payoff.
- Light carries mood: `day` normal, `golden` for decline or drama. A place or time change = 6-8 frame crossfade (`XFADE`); a time jump after the hook = 4-frame white flash (`FLASH_AT`).
- The twist line gets a sting (music stops, low hit, push-in with roll). The last physical payoff lands on the final word.
- Depth of field is automatic on close and medium framings (`docs/look.md`).

## Framing plan
One row per framing (about 2.1 s): words, subject, size, how the camera gets there, landing frame, place, light (`docs/camera.md`).
