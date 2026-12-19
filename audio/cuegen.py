"""Scaffold the story's sound plan from the PICTURE and the VOICE (run in the project folder after timing.py and the story layer):
   python3 audio/cuegen.py
writes  audio/cues.suggested.json   one cue per shot change / time jump / key word of the narration (edit it, then save as audio/cues.json)
        audio/score.suggested.json  one music section per run of shots with the same light (set each mood by the story's feeling)
        audio/cues.table.md         shots and words with times and frames, to read next to the script
It only suggests. The real plan is yours: read the script, watch what each shot SHOWS (docs/audio.md), and write cues for what happens on screen."""
import json
import os
import re
import sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import timeline as T

ROOT = os.path.dirname(HERE)
# word stem -> (recipe, params, kind, dur, level). Indonesian and English. A stem matches a word that starts with it.
KEY = {
    "hujan": ("rain", {}, "bed", 6, -30), "rain": ("rain", {}, "bed", 6, -30), "angin": ("wind", {}, "bed", 5, -31), "wind": ("wind", {}, "bed", 5, -31),
    "api": ("fire", {}, "bed", 5, -30), "fire": ("fire", {}, "bed", 5, -30), "sungai": ("stream", {}, "bed", 6, -31), "river": ("stream", {}, "bed", 6, -31),
    "air": ("stream", {}, "bed", 4, -32), "water": ("stream", {}, "bed", 4, -32), "laut": ("waves", {}, "bed", 8, -31), "ombak": ("waves", {}, "bed", 8, -31), "sea": ("waves", {}, "bed", 8, -31),
    "burung": ("birds", {}, "bed", 5, -32), "bird": ("birds", {}, "bed", 5, -32), "jangkrik": ("crickets", {}, "bed", 6, -33), "pasar": ("crowd", {}, "bed", 6, -31),
    "keramaian": ("crowd", {}, "bed", 6, -31), "crowd": ("crowd", {}, "bed", 6, -31), "market": ("crowd", {}, "bed", 6, -31),
    "ketuk": ("knock", {}, "event", None, -12), "knock": ("knock", {}, "event", None, -12), "pintu": ("slam", {}, "event", None, -11), "door": ("slam", {}, "event", None, -11),
    "jatuh": ("thunk", {"mat": "earth", "size": 1.4}, "event", None, -12), "fall": ("thunk", {"mat": "earth", "size": 1.4}, "event", None, -12),
    "patah": ("snap", {}, "event", None, -9), "snap": ("snap", {}, "event", None, -9), "break": ("snap", {}, "event", None, -9),
    "runtuh": ("crash", {}, "event", None, -11), "roboh": ("crash", {}, "event", None, -11), "hancur": ("crash", {}, "event", None, -11), "collaps": ("crash", {}, "event", None, -11),
    "meledak": ("explosion", {}, "event", None, -9), "ledak": ("explosion", {}, "event", None, -9), "bom": ("explosion", {}, "event", None, -9), "explo": ("explosion", {}, "event", None, -9),
    "petir": ("thunder", {}, "event", None, -11), "guntur": ("thunder", {}, "event", None, -11), "thunder": ("thunder", {}, "event", None, -11),
    "kuda": ("hooves", {"n": 8}, "event", None, -16), "horse": ("hooves", {"n": 8}, "event", None, -16), "kereta": ("chuff", {"n": 6}, "event", None, -17), "train": ("chuff", {"n": 6}, "event", None, -17),
    "peluit": ("train_whistle", {}, "event", None, -14), "whistle": ("train_whistle", {}, "event", None, -14), "lonceng": ("bell", {}, "event", None, -15), "bell": ("bell", {}, "event", None, -15),
    "jam": ("clock_tick", {"n": 4}, "event", None, -20), "clock": ("clock_tick", {"n": 4}, "event", None, -20),
    "langkah": ("step", {"n": 4, "mat": "stone"}, "event", None, -18), "jalan": ("step", {"n": 4, "mat": "stone"}, "event", None, -18), "walk": ("step", {"n": 4, "mat": "stone"}, "event", None, -18),
    "tidur": ("snore", {"n": 2}, "event", None, -22), "sleep": ("snore", {"n": 2}, "event", None, -22), "dengkur": ("snore", {"n": 2}, "event", None, -22),
    "pedang": ("sword_clash", {}, "event", None, -11), "sword": ("sword_clash", {}, "event", None, -11), "tombak": ("stomp", {}, "event", None, -10), "spear": ("stomp", {}, "event", None, -10),
    "koin": ("coin", {}, "event", None, -17), "coin": ("coin", {}, "event", None, -17), "uang": ("coin", {}, "event", None, -17), "kaca": ("glass_break", {}, "event", None, -12), "glass": ("glass_break", {}, "event", None, -12),
    "jantung": ("heartbeat", {"n": 4}, "event", None, -20), "heart": ("heartbeat", {"n": 4}, "event", None, -20), "berkilau": ("ting", {}, "event", None, -17), "shine": ("ting", {}, "event", None, -17),
    "ajaib": ("chime", {}, "event", None, -17), "sihir": ("chime", {}, "event", None, -17), "magic": ("chime", {}, "event", None, -17), "tepuk": ("applause", {}, "event", None, -20), "applau": ("applause", {}, "event", None, -20),
    "rantai": ("chain", {}, "event", None, -16), "chain": ("chain", {}, "event", None, -16), "tali": ("creak", {"f0": 160}, "event", None, -14), "rope": ("creak", {"f0": 160}, "event", None, -14),
    "jembatan": ("creak", {"f0": 100}, "event", None, -14), "bridge": ("creak", {"f0": 100}, "event", None, -14), "ternyata": ("sparkle", {}, "event", None, -22), "suddenly": ("swish", {}, "event", None, -18),
}
MOOD_BY_LIGHT = {"day": "cheerful", "golden": "warm", "night": "mystery"}


def main():
    words = []
    wp = os.path.join(ROOT, "work", "words.json")
    if os.path.exists(wp):
        words = json.load(open(wp, encoding="utf-8"))
    else:
        print("note: work/words.json not found (run tools/timing.py first): only shot cues are suggested")
    cues, rows = [], []
    for i in sorted(T.SHOTS):
        a, b = T.shot_t(i)
        rows.append(f"| shot {i} | {a:.2f}-{b:.2f} s | frames {T.SHOTS[i][0]}-{T.SHOTS[i][1]} | {T.SHOTS[i][2]} | {T.SHOTS[i][3]} |")
        if i != min(T.SHOTS):
            prev_light = T.SHOTS[i - 1][2] if i - 1 in T.SHOTS else None
            if T.FLASH is not None and abs(a - T.FLASH) < 0.2:
                cues.append({"t": round(a, 3), "sfx": "time_warp", "anchor": "end", "level": -16, "note": f"shot {i}: time jump (flash)"})
            else:
                cues.append({"t": round(max(0, a - 0.1), 3), "sfx": "whoosh", "level": -22, "note": f"shot {i}: change of place ({T.SHOTS[i][3]})"})
    used = {}
    for w in words:
        s = re.sub(r"[^\w-]", "", str(w["w"]).lower())
        for stem, (name, params, kind, dur, level) in KEY.items():
            if s.startswith(stem):
                if used.get(name, -9) > float(w["s"]) - 3.0:        # one cue of a kind per 3 s
                    break
                used[name] = float(w["s"])
                c = {"t": round(float(w["s"]), 3), "sfx": name, "level": level, "note": f"word '{w['w']}' (check what the picture shows at this moment)"}
                if params:
                    c["params"] = params
                if kind == "bed":
                    c.update(kind="bed", dur=dur)
                cues.append(c)
                break
    cues.sort(key=lambda c: c["t"])
    json.dump(cues, open(os.path.join(HERE, "cues.suggested.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    secs = []
    for i in sorted(T.SHOTS):
        a, b = T.shot_t(i)
        mood = MOOD_BY_LIGHT.get(T.SHOTS[i][2], "explainer")
        if secs and secs[-1]["mood"] == mood:
            secs[-1]["t1"] = round(b, 3)
        else:
            secs.append({"t0": round(a, 3), "t1": round(b, 3), "mood": mood, "name": T.SHOTS[i][3]})
    json.dump({"sections": secs, "ending": "resolve"}, open(os.path.join(HERE, "score.suggested.json"), "w"), indent=1)
    with open(os.path.join(HERE, "cues.table.md"), "w", encoding="utf-8") as f:
        f.write("| shot | time | frames | light | scene |\n|---|---|---|---|---|\n" + "\n".join(rows) + "\n\n")
        f.write("| time s | frame | word |\n|---|---|---|\n" + "\n".join(f"| {float(w['s']):.2f} | {int(round(float(w['s']) * 30))} | {w['w']} |" for w in words) + "\n")
    print(f"audio/cues.suggested.json ({len(cues)} cues), audio/score.suggested.json ({len(secs)} sections), audio/cues.table.md")
    print("moods: python3 audio/music.py --moods     sounds: python3 audio/sfx.py --list")


if __name__ == "__main__":
    main()
