#!/usr/bin/env python3
"""Narration -> ACTIONS: what everybody DOES on each word.

Usage:  python3 acts.py [--work work/] [--fps 30] [--lead 3] [--density 1.2]
Reads work/words.json + work/phrases.json (tools/timing.py), writes work/acts.md (read it) and work/acts.json.

For every phrase it lists the ACTION verbs of the narration (walk, run, take, hand over, point, look, type, hammer, sweep, laugh, jump, ask ...) with
the frame they must START (`--lead` frames before the word), the CharSpec fields that draw them (docs/staging.md: `walk`, `poses`, `faces`,
`hold`, `look` in engine/character.ts) and a camera ANGLE that suits the verb (engine/camera.ts: follow / profile / lead / over / two / low / high /
close / pov / orbit / wide). The angle changes with the words: two neighbouring cues never share an angle.

A phrase without any action verb is not allowed to be a still picture: the table gives an `INVENT` line (what the figure on screen can do while the
sentence is spoken: react, move to the thing it talks about, hold and show it). The check at the end counts beats per second against `--density`
(default one beat per 1.2 s of speech) and lists the phrases that fall short.
"""
import argparse, json, os, re, sys

# verb stem -> (action tag, beat that draws it, angles that suit it in order of preference)
ID = [
    # v25 ACTIONS (engine/actions.ts): a window of frames in which the body DOES the thing; the face need not be visible; the lens FOLLOWS (engine/followcam.ts actBeats)
    (r"^(me)?manjat|mendaki|menaiki|menuruni|merayap|bergelantung", "CLIMB", "acts: [{kind:'climb', from, to, rise: metres}] + facing the ladder (the back to the lens), hold: nothing", ["follow", "low", "profile"]),
    (r"^(meng)?emudi|menyetir|mengendarai|membawa (mobil|motor|truk|bus|perahu|kapal)|naik (mobil|motor|truk|bus)|berkendara", "DRIVE", "acts: [{kind:'drive', from, to}] + walk (the vehicle's path), the vehicle moves as figureAt() does", ["follow", "profile", "lead"]),
    (r"^(me)?nembak|menembakkan|membidik|menodongkan|mengokang|menarik pelatuk|berburu", "SHOOT", "acts: [{kind:'shoot', from, to, shots:[frames]}] + hold: [rifle()], sound cue + recoil on every shot", ["over", "profile", "pov"]),
    (r"^(men|me)dorong|menarik gerobak|menyeret", "PUSH", "acts: [{kind:'push', from, to}] (+ walk when the load moves)", ["profile", "follow", "low"]),
    (r"^(meng)?gali|mencangkul|menyekop|menanam|menyiangi", "DIG", "acts: [{kind:'dig', from, to}] + hold: [shovel()]", ["profile", "low", "lock"]),
    (r"^(me)?lempar|melemparkan|menimpuk|melontarkan|membanting", "THROW", "acts: [{kind:'throw', from, to, shots:[release frames]}]", ["profile", "follow", "over"]),
    (r"^(meny)?apu|menyapu|mengepel|menyikat|membersihkan", "SWEEP", "acts: [{kind:'sweep', from, to}] + hold: [broom()]", ["profile", "follow", "slide"]),
    (r"^(me)?(ukul|alu)|memukul|menempa|menebang|mengapak|menghantam", "HAMMER", "acts: [{kind:'hammer', from, to}] + hold: [hammer()]", ["profile", "low", "lock"]),
    (r"^(ber)?lari|berlari|kabur|melarikan|bergegas|buru|mengejar|menyusul", "RUN", "acts: [{kind:'run', from, to}] + walk {from,to,start,end} at 3+ m/s", ["follow", "profile", "slide"]),
    (r"^(ber)?jalan|pergi|menuju|menghampiri|mendekat|datang|masuk|keluar|kembali|pulang|naik|turun|menyeberang|melangkah|menyusuri|berangkat", "WALK", "walk {from,to,start,end} at 1-1.6 m/s", ["follow", "profile", "lead"]),
    (r"^(meng)?ambil|memungut|menerima|membawa|bawa|mengangkat|menggendong|memanggul|menenteng|mengantar", "CARRY", "walk + hold: [prop]", ["lock", "profile", "over"]),
    (r"^(meny|mem)?beri|menyerahkan|memberikan|mengulurkan|menawarkan|menunjukkan|memperlihatkan|menyodorkan", "HAND OVER", "poses: offer + hold: [prop], look: taker", ["over", "two", "lock"]),
    (r"^(menaruh|meletakkan|menyimpan|melempar|membuang|menjatuhkan|menendang)", "PUT / THROW", "poses: offer | water + hold {from,to}", ["two", "lock", "low"]),
    (r"^(me)?nunjuk|menunjuk|mengarahkan", "POINT", "poses: point, look: target", ["over", "pov", "two"]),
    (r"^(me)?lihat|menatap|memandang|mengintip|menoleh|mencari|mengamati|memeriksa|mengecek|membaca|menonton", "LOOK", "look: thing, poses: lookUp | lookDown | holdUp", ["pov", "over", "close"]),
    (r"^(meng)?ketik|menulis|mencatat|menggambar|mengisi|menghitung", "TYPE / WRITE", "poses: holdUp | think (eyes on the work), talk ranges off", ["lock", "close", "over"]),
    (r"^(mem)?(ukul|alu)|memperbaiki|membetulkan|memasang|membongkar|memutar|mengencangkan|mengelas|mengebor", "HAMMER / FIX", "wear.right: 'wrench', poses: explain | point every ~12 f, energy 1.3", ["lock", "low", "two"]),
    (r"^(meny)?apu|membersihkan|mengepel|mengelap|mengaduk|menuang|memasak|mencuci|mengecat|menggosok|memotong|menggali|menanam|memeras", "SWING / WORK", "wear.right: 'broom', poses: water | offer every ~12 f", ["slide", "two", "high"]),
    (r"^(ter)?tawa|tertawa|tersenyum|bersorak|berteriak|teriak|menjerit|bersenang|bergembira|menari|bernyanyi|bertepuk|memuji", "CHEER / LAUGH", "poses: celebrate | clap | jump, faces: happy | proud", ["low", "close", "wide"]),
    (r"^(me)?lompat|loncat|melonjak|terlonjak|tersentak|kaget|terkejut|panik|gemetar|ketakutan|menghindar|bersembunyi", "JUMP / STARTLE", "poses: jump | cower, faces: shocked | scared", ["punch", "low", "high"]),
    (r"^(ber)?bingung|ragu|mikir|berpikir|memikirkan|menimbang|bertanya-tanya|penasaran|menggaruk", "THINK / SHRUG", "poses: think | shrug, faces: thinking | confused", ["punch", "over", "pov"]),
    (r"^(ber)?(kata|bilang|tanya|jawab)|bertanya|menjawab|menjelaskan|berbicara|bicara|memanggil|memerintah|menyuruh|memarahi|mengeluh|menyapa|melapor|mengumumkan|memberitahu|berbisik|bercerita|ngomong", "SPEAK", "talk: [[from,to]] while the voice says it, poses: explain | point | shrug, look: listener", ["over", "two", "punch"]),
    (r"^(duduk|berdiri|bangun|bangkit|jatuh|tersandung|terpeleset|tidur|berbaring|berlutut|membungkuk|bersandar)", "SIT / RISE / FALL", "sit(seat) / rise()", ["wide", "high", "two"]),
    (r"^(meng)?(buka(?!n)|tutup|tekan|tarik|dorong|tendang|ketuk|mengetuk|memencet|menyalakan|mematikan|menyentuh|memegang|memeluk|menangkap|menahan|menggenggam|menggoyang|mengguncang)", "USE / TOUCH", "poses: offer | point + hold: [prop], look: thing", ["lock", "over", "two"]),
]
EN = [
    (r"^(climb|scale|scramble|clamber|ascend)", "CLIMB", "acts: [{kind:'climb', from, to, rise: metres}] + facing the ladder (the back to the lens)", ["follow", "low", "profile"]),
    (r"^(driv|steer|ride|rode|motor)", "DRIVE", "acts: [{kind:'drive', from, to}] + walk (the vehicle's path)", ["follow", "profile", "lead"]),
    (r"^(shoot|shot|fire|aim|fir(ed|ing))", "SHOOT", "acts: [{kind:'shoot', from, to, shots:[frames]}] + hold: [rifle()], recoil on every shot", ["over", "profile", "pov"]),
    (r"^(push|shov|drag)", "PUSH", "acts: [{kind:'push', from, to}] (+ walk when the load moves)", ["profile", "follow", "low"]),
    (r"^(dig|dug|shovel|plant)", "DIG", "acts: [{kind:'dig', from, to}] + hold: [shovel()]", ["profile", "low", "lock"]),
    (r"^(throw|threw|toss|hurl|fling)", "THROW", "acts: [{kind:'throw', from, to, shots:[release frames]}]", ["profile", "follow", "over"]),
    (r"^(sweep|swept|mop|scrub|brush)", "SWEEP", "acts: [{kind:'sweep', from, to}] + hold: [broom()]", ["profile", "follow", "slide"]),
    (r"^(hammer|chop|smash|forge|pound)", "HAMMER", "acts: [{kind:'hammer', from, to}] + hold: [hammer()]", ["profile", "low", "lock"]),
    (r"^(run|ran|runs|running|rush|rushed|flee|fled|race|raced|chase|chased|sprint)", "RUN", "walk {from,to,start,end} at 2+ m/s, energy 1.3", ["follow", "profile", "lead"]),
    (r"^(walk|walked|walks|walking|go|goes|went|going|come|came|comes|enter|entered|leave|left|arrive|arrived|head|headed|climb|climbed|step|stepped|cross|crossed|return|returned|march|marched)", "WALK", "walk {from,to,start,end} at 1-1.6 m/s", ["follow", "slide", "profile"]),
    (r"^(take|took|takes|grab|grabbed|carry|carried|carries|bring|brought|lift|lifted|pick|picked|haul|hauled|fetch|fetched|deliver|delivered)", "CARRY", "walk + hold: [prop]", ["lock", "profile", "over"]),
    (r"^(give|gave|gives|hand|handed|offer|offered|show|showed|shows|pass|passed|present|presented|offer)", "HAND OVER", "poses: offer + hold: [prop], look: taker", ["over", "two", "lock"]),
    (r"^(put|puts|place|placed|drop|dropped|throw|threw|toss|tossed|kick|kicked|dump|dumped|set)", "PUT / THROW", "poses: offer | water + hold {from,to}", ["two", "lock", "low"]),
    (r"^(point|pointed|points|aim|aimed|gesture|gestured)", "POINT", "poses: point, look: target", ["over", "pov", "two"]),
    (r"^(look|looked|looks|looking|stare|stared|watch|watched|peek|peeked|search|searched|spot|spotted|notice|noticed|check|checked|read|reads|inspect|inspected|glance|glanced)", "LOOK", "look: thing, poses: lookUp | lookDown | holdUp", ["pov", "over", "close"]),
    (r"^(type|typed|typing|write|wrote|writes|writing|draw|drew|fill|filled|count|counted|sign|signed)", "TYPE / WRITE", "poses: holdUp | think (eyes on the work), talk ranges off", ["lock", "close", "over"]),
    (r"^(hammer|hammered|fix|fixed|repair|repaired|build|built|bolt|bolted|weld|welded|tighten|tightened|drill|drilled|assemble|assembled)", "HAMMER / FIX", "wear.right: 'wrench', poses: explain | point every ~12 f, energy 1.3", ["lock", "low", "two"]),
    (r"^(sweep|swept|clean|cleaned|mop|mopped|wipe|wiped|stir|stirred|pour|poured|cook|cooked|wash|washed|paint|painted|cut|dig|dug|plant|planted|scrub|scrubbed)", "SWING / WORK", "wear.right: 'broom', poses: water | offer every ~12 f", ["slide", "two", "high"]),
    (r"^(laugh|laughed|laughs|smile|smiled|cheer|cheered|shout|shouted|scream|screamed|yell|yelled|dance|danced|sing|sang|clap|clapped|celebrate|celebrated|giggle|giggled)", "CHEER / LAUGH", "poses: celebrate | clap | jump, faces: happy | proud", ["low", "close", "wide"]),
    (r"^(jump|jumped|jumps|leap|leapt|startle|startled|gasp|gasped|panic|panicked|freeze|froze|flinch|flinched|duck|ducked|hide|hid|shake|shook|tremble|trembled)", "JUMP / STARTLE", "poses: jump | cower, faces: shocked | scared", ["punch", "low", "high"]),
    (r"^(think|thought|wonder|wondered|doubt|doubted|hesitate|hesitated|shrug|shrugged|scratch|scratched|ponder|pondered|puzzle|puzzled|confus)", "THINK / SHRUG", "poses: think | shrug, faces: thinking | confused", ["punch", "over", "pov"]),
    (r"^(say|said|says|ask|asked|asks|answer|answered|tell|told|tells|explain|explained|call|called|order|ordered|complain|complained|announce|announced|whisper|whispered|report|reported|yell|greet|greeted|talk|talked)", "SPEAK", "talk: [[from,to]] while the voice says it, poses: explain | point | shrug, look: listener", ["over", "two", "punch"]),
    (r"^(sit|sat|sits|stand|stood|stands|rise|rose|fall|fell|falls|trip|tripped|slip|slipped|sleep|slept|lie|lay|kneel|knelt|bend|bent|lean|leaned)", "SIT / RISE / FALL", "sit(seat) / rise()", ["wide", "high", "two"]),
    (r"^(open|opened|opens|close|closed|press|pressed|pull|pulled|push|pushed|knock|knocked|switch|switched|touch|touched|hold|held|catch|caught|hug|hugged|grip|gripped|shake|turn|turned|flip|flipped)", "USE / TOUCH", "poses: offer | point + hold: [prop], look: thing", ["lock", "over", "two"]),
]
LEX = {"id": ID, "en": EN}
ANGLE_NOTE = {
    "follow": "behind and beside the mover, tracks it (coverage `follow`)", "profile": "square to the walk, the mover crosses the picture in side view (`profile`)",
    "lead": "ahead of the mover, it walks toward the lens (`lead`)", "over": "over the shoulder of the actor toward the one it acts on (`over`)",
    "two": "side-on two-shot that holds actor and target (`two`)", "low": "worm's eye, the figure towers (`low`)", "high": "high angle, the whole floor plan (`high`)",
    "close": "chest-up close, arms and face (`close`)", "punch": "snap punch-in: medium -> close-up in 7 frames, fast-in / slow-out (`punch`; a cue AFTER a setup framing, or there is nothing to glide from)", "lock": "action tracking: glides onto the hands / the object in 10 frames, then cut to the reaction (`lock`; also a cue after a setup framing)", "slide": "parallax slide: the lens trucks past a foreground prop (`slide`)", "kinetic": "kinetic orbit: 30-60 deg around the subject while pushing in (`kinetic`)", "pov": "from behind the head: sees what the figure sees (`pov`)", "insert": "the object, hands as edges (`insert`)",
    "orbit": "a slow orbit around the figure (`orbit`)", "wide": "wide room, pans with the figure (`wide`)",
}
STOP = {"id": {"yang", "dan", "itu", "ini", "di", "ke", "dari", "untuk", "dengan", "saya", "dia", "kami", "kita", "mereka", "akan", "sudah", "lagi", "juga", "pun", "bisa"}, "en": set()}


def stem(w):
    return re.sub(r"^[^\w]+|[^\w]+$", "", w.lower())


def find_acts(words, lang):
    out = []
    for w in words:
        t = stem(w["w"])
        if not t or t in STOP.get(lang, ()): continue
        for rx, tag, beat, angles in LEX.get(lang, EN):
            if re.match(rx, t):
                out.append({"word": w["w"], "s": w["s"], "tag": tag, "beat": beat, "angles": angles}); break
    return out


# three phases per verb (anticipation -> peak -> follow-through) and what the world does back (docs/staging.md section 6, "3 phases")
PHASES = {
    "RUN": ("lean forward, crouch, plant a foot", "sprint: arms pump, feet glued", "skid / hop at the end, bag or hair swings on", "dust rises, a door or paper flutters"),
    "WALK": ("shift weight, turn the shoulders", "stride toward the goal", "stop with a small step back, arms settle", "door swings, floor creaks, light changes"),
    "CARRY": ("bend, grip with both hands", "heave it up and go", "shift the load, shoulders drop", "box scrapes, dust, things on top wobble"),
    "HAND OVER": ("pull the object back, eyes on the other face", "thrust it out at arm's length", "other hand grabs, the giver steps back", "paper bends, the object swings in the other's grip"),
    "PUT / THROW": ("wind up, weight on the back foot", "release", "arm follows through, body turns after it", "object lands, bounces, slides, something falls over"),
    "POINT": ("raise the arm, lean toward the target", "jab the finger out", "freeze one beat, head nods once", "the target flinches, a paper flips"),
    "LOOK": ("head snaps toward the sound", "eyes lock, lean in", "brow drops, step closer", "what is looked at moves or lights up"),
    "TYPE / WRITE": ("pull the chair in, hands hover", "fast taps / strokes", "sit back, shoulders drop", "screen flickers, paper scratches"),
    "HAMMER / FIX": ("raise the tool, plant the feet", "strike / turn", "recoil, shake the hand", "sparks, a part shifts, dust"),
    "SWING / WORK": ("grip, rock the weight", "full sweep", "turn with the swing, step", "dust billows, water sloshes, paper flies"),
    "CHEER / LAUGH": ("crouch, fists tight", "jump, arms up", "land, bounce, clap", "things on the table jump, chairs rock"),
    "JUMP / STARTLE": ("freeze one frame", "jump back, hands up", "shoulders rise, step back", "dropped object, chair scrapes"),
    "THINK / SHRUG": ("head tilts, hand to chin", "shrug, palms up", "weight shifts, glance away", "(face-only is not enough: add a step or a hand)"),
    "SPEAK": ("breath, step toward the listener", "hand chops / points while the mouth moves", "other one nods or steps back", "papers shift, listener reacts"),
    "SIT / RISE / FALL": ("hand on the seat, bend", "drop / push up", "bounce, settle, grab the table", "chair rolls, cushion dents"),
    "USE / TOUCH": ("reach out, eyes on the thing", "grab / push / pull", "the thing gives, hand recoils or holds", "door swings, lever clicks, light changes"),
}
PASSIVE = [r"berdiri di depan kamera", r"menjelaskan (ke|kepada) penonton", r"hanya (melihat|menatap|memandang)", r"diam menunggu", r"menatap kamera",
           r"stands? (in front of|facing) the camera", r"explains? to the (viewer|audience)", r"just (looks|stands|waits|watches)", r"waits? silently", r"looks? (straight )?(at|into) the (camera|lens)"]


def lint_passive(paths):
    """banned static phrases (docs/staging.md section 7): returns [(file, line_no, text)]"""
    hits = []
    for pth in paths:
        if not os.path.isfile(pth): continue
        for n, line in enumerate(open(pth, encoding="utf-8", errors="ignore"), 1):
            if any(re.search(rx, line, re.I) for rx in PASSIVE): hits.append((pth, n, line.strip()))
    return hits


INVENT = ["react to what was just said: turn to the speaker (look), explain / shrug / point", "walk to the thing the sentence names and put a hand on it",
          "hold the object up and show it (offer + hold), then walk away with it", "cross the room while talking (walk, then talk ranges), stop and point"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--work", default="work"); ap.add_argument("--fps", type=int, default=30); ap.add_argument("--lead", type=int, default=3)
    ap.add_argument("--density", type=float, default=1.2, help="seconds of speech per action beat (default 1.2)")
    a = ap.parse_args()
    words = json.load(open(os.path.join(a.work, "words.json"), encoding="utf-8"))
    ph = json.load(open(os.path.join(a.work, "phrases.json"), encoding="utf-8"))
    lang, phrases, fps = ph.get("lang", "en"), ph["phrases"], a.fps
    L = [f"# Actions from the narration ({lang})", "",
         "Every verb below is something a figure DOES on screen, starting `--lead` frames before the word. The beat column is the CharSpec fields that draw it "
         "(`engine/character.ts` CharSpec, docs/staging.md section 6). Camera: shots.py and docs/camera.md.", ""]
    cues, used_prev, short = [], None, []
    dur_total = phrases[-1]["e"] - phrases[0]["s"]
    for i, p in enumerate(phrases, 1):
        ws = [w for w in words if p["s"] - 1e-3 <= w["s"] <= p["e"] + 1e-3]
        acts = find_acts(ws, lang)
        f0, f1 = int(round(p["s"] * fps)), int(round(p["e"] * fps))
        L.append(f"## {i}. f{f0}-f{f1}  ({p['e'] - p['s']:.1f} s)"); L.append(f"> {p['text']}")
        need = max(1, int((p["e"] - p["s"]) / a.density))
        if not acts:
            L.append(f"- **no action verb** -> INVENT (needs about {need} beat{'s' if need > 1 else ''}): {INVENT[(i - 1) % len(INVENT)]}")
            ang = next((x for x in ["wide", "over", "close", "two", "pov"] if x != used_prev), "wide")
            pass
            cues.append({"f": f0 - a.lead, "tag": "INVENT", "phrase": i})
            if need > 1: short.append((i, p["text"], need, 1))
        for k, x in enumerate(acts):
            f = max(0, int(round(x["s"] * fps)) - a.lead)
            ang = next((g for g in x["angles"] if g != used_prev), x["angles"][0]); used_prev = ang
            L.append(f"- [f{f}] **{x['word']}** -> {x['tag']}: `{x['beat']}`")
            ph3 = PHASES.get(x["tag"])
            if ph3: L.append(f"  - 3 phases: **anticipate** {ph3[0]} -> **peak** {ph3[1]} -> **follow-through** {ph3[2]}; **world**: {ph3[3]}. If the framing changes by a cut, cut at the peak.")
            cues.append({"f": f, "tag": x["tag"], "word": x["word"], "beat": x["beat"], "phrase": i})
        if acts and len(acts) < need:
            L.append(f"- only {len(acts)} verb{'s' if len(acts) > 1 else ''} for {p['e'] - p['s']:.1f} s: add {need - len(acts)} more beat(s) from context (a reaction, a step toward the thing, a hand on it)")
            short.append((i, p["text"], need, len(acts)))
        L.append("")
    nb = len(cues)
    L += ["## Check", f"- {nb} cues for {dur_total:.0f} s of speech = one every {dur_total / max(nb, 1):.1f} s (target <= {a.density} s)."]
    if short: L += [f"- phrase {i} needs {n} beats, has {h}: \"{t}\"" for i, t, n, h in short]
    L += ["- Every framing holds at least ONE touch of an object (grab, push, pull, open, point at, tap, hold, throw, check) and three phases: anticipation -> peak -> follow-through; the world answers (dust, door, water, paper, light).",
          "- Nobody stands still for more than 0.7 s and the hands never hang at the sides (`node motion.mjs .` checks it); no cut on a held pose.",
          ""]
    hits = lint_passive([os.path.join(a.work, "PLAN.md"), os.path.join(a.work, "script.txt")] + [os.path.join("src", f) for f in (os.listdir("src") if os.path.isdir("src") else []) if f.endswith(".ts")])
    if hits: L += ["## Static phrases found (banned, docs/staging.md section 7): rewrite each as a kinetic verb with an object"] + [f"- {f}:{n}: {t}" for f, n, t in hits] + [""]
    open(os.path.join(a.work, "acts.md"), "w", encoding="utf-8").write("\n".join(L))
    json.dump({"fps": fps, "lang": lang, "cues": cues}, open(os.path.join(a.work, "acts.json"), "w", encoding="utf-8"), indent=1, ensure_ascii=False)
    print("\n".join(L)); print(f"-> {a.work}/acts.md, acts.json")


if __name__ == "__main__":
    main()
