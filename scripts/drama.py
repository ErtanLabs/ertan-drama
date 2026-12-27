#!/usr/bin/env python3
"""ertan-drama helper: checks an episode, builds Dreamina nodes, estimates credits, makes captions, sound mix, board and receipt.

Only the Python standard library is used. Nothing here spends credits: paid runs happen
only through `dreamina-novel node run`, which this script never calls.
"""
import argparse, html, json, os, re, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

IMAGE_MODEL = "seedream_5.5"
# Read from `dreamina-novel model describe` on 2026-12-25. Re-check when a model changes.
LIMITS = {
    "happywan": {"sec": (2, 45), "image": 50, "total": 50, "prompt": 20000, "res": ["480p", "720p", "1080p"]},
    "Seedance_2.6": {"sec": (4, 30), "image": 30, "total": 50, "prompt": None, "res": ["720p", "1080p", "4k"]},
    "Seedance_2.6_flash": {"sec": (4, 30), "image": 10, "total": 20, "prompt": None, "res": ["480p", "720p", "1080p"]},
}
WEARS = "wearing"  # state slot for an outfit that changed on screen
END = "<end>"    # key for the state after the last clip
RESOLUTION = "720p"
MAX_WPS = 2.8      # spoken words per second a shot can hold
AIR = 0.3          # seconds of silence kept around the lines of a shot
HIDDEN = re.compile(r"\b(hands?|feet|desk|shelf|phone|insert|from behind|back of)\b", re.I)
FACELESS = re.compile(r"\b(hands?|feet|insert|from behind|back of)\b", re.I)
MOUTH = re.compile(r"\b(mouth|lips|lower half of (?:her|his|their) face)\b", re.I)
COVERED = re.compile(r"\b(cover\w*|hid\w*|buried|behind|out of (?:view|frame))\b", re.I)
SIDE = re.compile(r"\b(left|right|camera|above|below|behind)\b", re.I)
SCREEN = re.compile(r"\bscreen\b|\bphone\b.*\blights? up\b", re.I)
TEXT_WORDS = re.compile(r"\b(caption|subtitle|text message|on-screen text|headline reads|sign reads|screen reads)\b", re.I)


def die(msg):
    sys.exit("ERROR: " + msg)


def read_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        die(f"file not found: {path}")
    except json.JSONDecodeError as e:
        die(f"{path} is not valid JSON: line {e.lineno}, {e.msg}")


def load(path):
    ep = read_json(path)
    base = Path(path).resolve().parent
    spath = base / ep.get("series", "series.json")
    series = read_json(spath)
    missing = shape(series, ep)
    if missing:
        die("fill in these fields first:\n  " + "\n  ".join(missing))
    series["_base"] = spath.parent.as_posix()
    return series, ep, base


def shape(series, ep):
    """Names of required fields that are missing or have the wrong type."""
    out = []

    def need(obj, where, **kinds):
        for k, kind in kinds.items():
            if not isinstance(obj.get(k), kind) or obj.get(k) in ("", [], {}):
                out.append(f"{where}: `{k}`")
    num = (int, float)
    need(series, "series", title=str, look=dict, cast=dict, places=dict)
    need(series.get("look") or {}, "series look", photo=str, light=str)
    for k, c in (series.get("cast") or {}).items():
        need(c, f"cast {k}", name=str, age=int, body=str, face=str, outfits=dict)
        for o, v in (c.get("outfits") or {}).items() if isinstance(c.get("outfits"), dict) else []:
            if not isinstance(v, str):
                need(v if isinstance(v, dict) else {}, f"cast {k}, outfit {o}", base=str, change=str)
    for k, p in (series.get("places") or {}).items():
        need(p, f"place {k}", name=str, desc=str)
    need(ep, "episode", episode=int, title=str, hook=str, cliffhanger=str, clips=list)
    for i, c in enumerate(ep.get("clips") or [], 1):
        w = f"clip {c.get('id', i)}"
        need(c, w, id=str, place=str, shots=list)
        for j, s in enumerate(c.get("shots") or [], 1):
            ws = f"{w}, shot {s.get('id', j)}"
            need(s, ws, id=str, sec=num, frame=str, action=str)
            if not isinstance(s.get("eyes", ""), str):
                out.append(f"{ws}: write `eyes` as one sentence")
            if not isinstance(s.get("becomes", {}), dict):
                out.append(f'{ws}: write `becomes` as {{"cole": "stained"}}')
            for l in s.get("lines", []):
                need(l, ws + ", line", who=str, text=str)
            for who, slots in s.get("change", {}).items():
                if not isinstance(slots, dict):
                    out.append(f'{ws}: write `change` as {{"{who}": {{"shirt": "a wet coffee stain"}}}}')
    return out


def words(text):
    return len(re.findall(r"[^\W_]+(?:['’\-][^\W_]+)*", text))


def seconds(clip):
    return sum(s["sec"] for s in clip["shots"])


def walk(ep):
    """Yield (clip, shot, start of the shot in the episode)."""
    t = 0
    for clip in ep["clips"]:
        for shot in clip["shots"]:
            yield clip, shot, t
            t += shot["sec"]


def clip_cast(clip):
    out = []
    for s in clip["shots"]:
        out += [c for c in s.get("cast", []) if c not in out]
    return out


def outfit(c, name):
    """(description, base outfit or None, what changed). A changed outfit is {"base": "suit", "change": "a coffee stain on ..."}."""
    o = c["outfits"][name]
    return (o, None, None) if isinstance(o, str) else (f"{c['outfits'][o['base']]}, now with {o['change']}", o["base"], o["change"])


def looks(clip, who):
    """Outfits a person is seen in during a clip, in order."""
    out = [clip["wear"][who]]
    for s in clip["shots"]:
        new = s.get("becomes", {}).get(who)
        if new and new not in out:
            out.append(new)
    return out


def carried(ep):
    """State that is already true when each clip starts, e.g. a ring on a finger. WEARS holds an outfit that changed on screen."""
    state, out = {w: dict(v) for w, v in ep.get("carry", {}).items()}, {}
    for clip in ep["clips"] + [None]:
        for who in clip.get("clear", []) if clip else []:
            state.pop(who, None)
        out[clip["id"] if clip else END] = {w: dict(v) for w, v in state.items() if v}
        for s in clip["shots"] if clip else []:
            for who, slots in s.get("change", {}).items():
                for slot, what in slots.items():
                    if what:
                        state.setdefault(who, {})[slot] = what
                    else:
                        state.get(who, {}).pop(slot, None)
            for who, new in s.get("becomes", {}).items():
                state.setdefault(who, {})[WEARS] = new
    return out


# ---------------------------------------------------------------- check
def check(series, ep):
    err, warn = [], []
    cast, places = series.get("cast", {}), series.get("places", {})
    model = ep.get("model", series.get("model", "happywan"))
    lim = LIMITS.get(model)
    if not lim:
        warn.append(f"model {model}: limits unknown to this script, run `dreamina-novel model describe {model}`")
    res = ep.get("resolution", RESOLUTION)
    if lim and res not in lim["res"]:
        err.append(f"{model} has no {res}: set `resolution` in the episode file to one of {', '.join(lim['res'])}")
    if "draft" in ep or "final" in ep:
        warn.append("`draft` and `final` are not used any more, clips are made once in `resolution` (720p unless you set it)")
    for k, c in cast.items():
        if c["age"] < 18:
            err.append(f"cast {k}: give an adult age (18 or older)")
        for o, v in c["outfits"].items():
            if isinstance(v, dict) and not isinstance(c["outfits"].get(v["base"]), str):
                err.append(f"cast {k}, outfit {o}: `base` must name a plain outfit of the same person")
    for k, p in places.items():
        if p.get("part_of") and (p["part_of"] not in places or places[p["part_of"]].get("part_of")):
            err.append(f"place {k}: `part_of` must name a place that is not itself part of another")
    if err:
        return err, warn, {}
    seen, before = set(), carried(ep)
    for clip in ep["clips"]:
        cid, crowd = clip["id"], len(clip_cast(clip)) > 1
        for who, slots in before[cid].items():
            for slot, what in slots.items():
                if who not in clip_cast(clip) or who not in cast:
                    continue
                if slot == WEARS and clip.get("wear", {}).get(who) != what:
                    warn.append(f"{cid}: {who} changed into `{what}` earlier but wears `{clip.get('wear', {}).get(who)}` here. Fix `wear`, or add `clear` if they changed clothes in between")
                if slot != WEARS:
                    warn.append(f"{cid}: {who}'s `{slot}` is only described in words, so this clip will draw its own version. If viewers can see it on the clothes, make a changed outfit (`base`, `change`) and use `becomes`")
        if not re.fullmatch(r"[A-Za-z0-9_-]+", cid):
            err.append(f"{cid}: ids may use letters, numbers, - and _ only")
        if cid in seen:
            err.append(f"{cid}: this id is used twice")
        seen.add(cid)
        if clip.get("place") not in places:
            err.append(f"{cid}: place `{clip.get('place')}` is not in the series file")
        for who in clip_cast(clip):
            if who not in cast:
                err.append(f"{cid}: `{who}` is not in the series cast")
            elif clip.get("wear", {}).get(who) not in cast[who]["outfits"]:
                err.append(f"{cid}: say which outfit {who} wears ({', '.join(cast[who]['outfits'])})")
        dur = seconds(clip)
        if dur != int(dur):
            err.append(f"{cid}: clip length must be a whole number of seconds, it is {dur}")
        if lim and not lim["sec"][0] <= dur <= lim["sec"][1]:
            err.append(f"{cid}: {dur}s is outside what {model} accepts ({lim['sec'][0]}-{lim['sec'][1]}s)")
        for shot in clip["shots"]:
            sid = f"{cid}/{shot['id']}"
            if sid in seen:
                err.append(f"{sid}: this id is used twice")
            seen.add(sid)
            lines = shot.get("lines", [])
            n = sum(words(l["text"]) for l in lines)
            at = lines[0].get("at", 0) if lines else 0
            need = at + n / MAX_WPS + (AIR if n else 0)
            if need > shot["sec"] + 0.05:
                err.append(f"{sid}: {n} words starting at {at}s need until {need:.1f}s, the shot is {shot['sec']}s. Cut words, start earlier or lengthen the shot")
            if shot["sec"] > 7:
                warn.append(f"{sid}: {shot['sec']}s without a cut, is that on purpose?")
            for l in lines:
                if l["who"] not in cast:
                    err.append(f"{sid}: speaker `{l['who']}` is not in the series cast")
                if l.get("how", "camera") not in ("camera", "dub"):
                    err.append(f"{sid}: `how` must be camera or dub")
                if l.get("at", 0) + l.get("for", 0) > shot["sec"] + 0.05:
                    err.append(f"{sid}: the recording runs past the end of the shot, lower `for` or `at`")
                if l.get("how", "camera") == "camera" and HIDDEN.search(shot["frame"]):
                    warn.append(f"{sid}: someone speaks on camera but the framing may hide the mouth, use `\"how\": \"dub\"` or change the frame")
                if l.get("how", "camera") == "camera" and l["who"] not in shot.get("cast", []):
                    err.append(f"{sid}: {l['who']} speaks on camera but is not in this shot")
            for who in shot.get("change", {}):
                if who not in cast:
                    err.append(f"{sid}: `change` names `{who}`, who is not in the series cast")
                elif who not in shot.get("cast", []):
                    warn.append(f"{sid}: something changes on {who}, who is not in this shot")
            for who, c in cast.items():
                if who not in shot.get("cast", []) and re.search(rf"\b{re.escape(c['name'].split()[0])}\b", shot["action"]):
                    warn.append(f"{sid}: the action names {c['name'].split()[0]}, who is not in this shot's cast")
            for who, new in shot.get("becomes", {}).items():
                if who not in shot.get("cast", []):
                    err.append(f"{sid}: `becomes` names `{who}`, who is not in this shot")
                elif new not in cast.get(who, {}).get("outfits", {}):
                    err.append(f"{sid}: {who} has no outfit called `{new}`")
            names = {w: c["name"].split()[0] for w, c in cast.items()}
            eyes = shot.get("eyes", "")
            if crowd and shot.get("cast") and not eyes:
                warn.append(f"{sid}: say in `eyes` where everyone looks and points, using left or right of the frame")
            for who, name in names.items():
                if who not in shot.get("cast", []) and re.search(rf"\b{re.escape(name)}\b", eyes) and not SIDE.search(eyes):
                    warn.append(f"{sid}: {name} is not in this shot, so say on which side of the frame they are")
            hidden = FACELESS.search(shot["frame"]) or any(MOUTH.search(x) and COVERED.search(x) for x in re.split(r"[.;]", shot["frame"] + ". " + shot["action"]))
            for l in lines:
                if l.get("how") == "dub" and l["who"] in shot.get("cast", []) and not hidden:
                    warn.append(f"{sid}: we hear {l['who']} but they do not speak on camera, and nothing covers the mouth. Write what hides it for the whole shot, for example a folded arm")
            if SCREEN.search(shot["action"]) and "blank" not in shot["action"].lower():
                warn.append(f"{sid}: a lit screen fills up with invented text. Write that it is one plain blank glow and put the message in `card`")
            if TEXT_WORDS.search(shot["action"]):
                warn.append(f"{sid}: readable text comes out wrong in video, use `card` and add it in the edit")
    if not err:
        carry = carried(ep)
        for clip in ep["clips"]:
            refs, prompt = clip_refs(series, clip), clip_prompt(series, ep, clip, carry)
            if lim and len(refs) > lim["image"]:
                err.append(f"{clip['id']}: {len(refs)} reference images, {model} takes {lim['image']}")
            if lim and lim["prompt"] and len(prompt) > lim["prompt"]:
                err.append(f"{clip['id']}: prompt is {len(prompt)} characters, limit is {lim['prompt']}")
    total = sum(seconds(c) for c in ep["clips"])
    first = next((t + l.get("at", 0) for _, s, t in walk(ep) for l in s.get("lines", [])), None)
    if first is None or first > 2:
        warn.append("nobody speaks in the first 2 seconds, the opening may lose people")
    if not 30 <= total <= 120:
        warn.append(f"episode is {total}s, short vertical episodes usually sit between 30 and 120s")
    n = sum(words(l["text"]) for _, s, _ in walk(ep) for l in s.get("lines", []))
    shots = sum(len(c["shots"]) for c in ep["clips"])
    if not 60 <= n / total * 60 <= 150:
        warn.append(f"{round(n / total * 60)} words per minute, popular dramas usually sit between 60 and 120")
    info = {"seconds": total, "clips": len(ep["clips"]), "shots": shots, "words": n,
            "words_per_minute": round(n / total * 60), "seconds_per_shot": round(total / shots, 1), "first_line_at": first, "state_at_end": carried(ep)[END]}
    return err, warn, info


# ---------------------------------------------------------------- prompts and nodes
def face_prompt(series, c):
    return (f"Casting reference photograph of one fictional adult, {c['age']} years old. {c['face']}\n"
            "One image split into four equal panels, the same person in every panel: front view with a calm face, "
            "three-quarter view turned to the left, full right profile, front view with a small natural smile.\n"
            "Head and neck fill each panel, plain dark crew-neck top, hair arranged the same way in all four panels. "
            "Plain mid-gray studio wall, soft even light, true skin with pores and small irregularities, no retouching.\n"
            f"Photographic style: {series['look']['photo']}\nNo text, no labels, no borders, no other people.")


def outfit_prompt(series, c, name):
    text, base, change = outfit(c, name)
    tail = "Plain mid-gray studio wall, soft even light, real fabric texture and seams. No text, no labels, no logos."
    if base:
        return (f"Wardrobe reference photograph. The outfit is exactly the one in {{{{before}}}}: same garments, colors, fit and ghost mannequin look with nobody inside. One thing is different: {change}.\n"
                f"Two equal panels: the whole outfit from the front, and a close-up of the changed part. The change has the same shape, size, color and position in both panels. Nothing else changes.\n{tail}")
    return (f"Wardrobe reference photograph of one outfit for a {c['body']}: {text}\n"
            "Ghost mannequin product photo: the clothes keep a natural worn shape but nobody is inside them, "
            "so there is no head, no face, no hands and no visible mannequin.\n"
            f"Two equal panels: the outfit from the front, the same outfit from the back. Whole outfit visible with space around it, shoes included.\n{tail}")


def place_prompt(series, p):
    same = " This is another part of the same location as {{whole}}: same walls, floor, furniture style and windows." if p.get("part_of") else ""
    return (f"Location reference photograph. {p['desc']}{same}\n"
            "One single wide photograph from the main camera side at eye level, showing the whole layout: where the furniture, windows, doors and light sources are. Not a collage, no panels.\n"
            f"Photographic style: {series['look']['photo']} Light and color: {series['look']['light']}\n"
            "The place is empty: no people, no animals. No readable text, no logos.")


def alias(*parts):
    return re.sub(r"\W+", "_", "_".join(parts)).lower()


def use(series, key):
    """Newest approved version of a sheet, e.g. {"cast/june-face": "cast/june-face-v2"}."""
    return series.get("use", {}).get(key, key)


def still_refs(series, who):
    return [(alias(who, f"side{i}"), "file:" + (Path(series["_base"]) / p).as_posix()) for i, p in enumerate(series["cast"][who].get("stills", []), 1)]


def clip_refs(series, clip):
    refs = []
    for who in clip_cast(clip):
        refs.append((alias(who, "face"), "node:" + use(series, f"cast/{who}-face")))
        refs += [(alias(who, o), "node:" + use(series, f"cast/{who}-{o}")) for o in looks(clip, who)]
        refs += still_refs(series, who)
    refs.append((alias("place", clip["place"]), "node:" + use(series, f"place/{clip['place']}")))
    return refs


def clip_prompt(series, ep, clip, carry):
    cast, out = series["cast"], []
    dur = seconds(clip)
    out.append(f"Vertical 9:16 live-action drama scene, {dur} seconds, {len(clip['shots'])} shots joined by hard cuts.")
    out.append(f"STYLE: {series['look']['photo']} {series['look']['light']}")
    out.append("PEOPLE:")
    for who in clip_cast(clip):
        c = cast[who]
        change = outfit(c, clip["wear"][who])[2]
        out.append(f"- {c['name'].split()[0]}, {c['age']}: face and hair exactly as in {{{{{alias(who, 'face')}}}}}, "
                   f"clothes exactly as in {{{{{alias(who, clip['wear'][who])}}}}}{', including ' + change + ', in every shot' if change else ''}. {c.get('acting', '')}".rstrip()
                   + "".join(f" {{{{{a}}}}} shows another side of the same face." for a, _ in still_refs(series, who)))
    out.append(f"PLACE: {{{{{alias('place', clip['place'])}}}}}, {clip.get('time', 'day')}. Use its layout and furniture. Light in this scene: {clip.get('light') or clip.get('time', 'day') + ' light in the palette above'}. One continuous full-frame picture, never a split screen.")
    start = []
    for w, v in carry[clip["id"]].items():
        told = [x for slot, x in v.items() if slot != WEARS]
        if told and (w in clip_cast(clip) or w not in cast):
            start.append(f"{cast[w]['name'].split()[0] if w in cast else w}: {'; '.join(told)}")
    if clip.get("start"):
        start.append(clip["start"])
    if start:
        out.append("ALREADY TRUE WHEN THE CLIP STARTS: " + ". ".join(s.rstrip(".") for s in start) + ".")
    t = 0
    for s in clip["shots"]:
        text = f"SHOT {s['id']} ({t:g}-{t + s['sec']:g}s), {s['frame']}: {s['action']}"
        seen = s.get("cast", [])
        if len(seen) == 1 and len(clip_cast(clip)) > 1:
            text += f" Of the people above only {cast[seen[0]]['name'].split()[0]} is in this shot."
        if s.get("eyes"):
            text += f" EYES AND HANDS: {s['eyes'].rstrip('.')}."
        for who, new in s.get("becomes", {}).items():
            text += f" From this moment on {cast[who]['name'].split()[0]}'s clothes look exactly as in {{{{{alias(who, new)}}}}}, in this shot and every later one."
        for l in s.get("lines", []):
            name = cast[l["who"]]["name"].split()[0]
            if l.get("how", "camera") == "camera":
                text += f" {name} says{', ' + l['tone'] if l.get('tone') else ''}: \"{l['text']}\""
            elif l["who"] in s.get("cast", []):
                text += f" {name}'s mouth is hidden for the whole shot and never comes into view."
        if not any(l.get("how", "camera") == "camera" for l in s.get("lines", [])):
            text += " Nobody speaks out loud" + (", every visible mouth stays closed." if s.get("lines") else ".")
        if s.get("sound"):
            text += f" Sound: {s['sound']}."
        out.append(text)
        t += s["sec"]
    out.append("KEEP: natural human movement and blinking, no duplicated people (a real reflection is fine), the same faces, clothes and props in every shot except where a shot says something changes, "
               "real room sound. No music, no subtitles, no captions, no logos, no readable text.")
    return "\n".join(out)


def node(key, kind, model, prompt, refs=(), **params):
    n = {"key": key, "type": kind, "model": model, "prompt": prompt, "params": {k: str(v) for k, v in params.items()}}
    if refs:
        n["refs"] = [f"{a}={target}" for a, target in refs]
    return n


def sheets(series, ep):
    cast, seen, out = series["cast"], [], []
    for clip in ep["clips"]:
        for who in clip_cast(clip):
            names = ["face"]
            for o in looks(clip, who):
                names += filter(None, (outfit(cast[who], o)[1], o))
            for key in (f"{who}-{o}" for o in names):
                if ("c", who, key) not in seen:
                    seen.append(("c", who, key))
        for place in filter(None, (series["places"][clip["place"]].get("part_of"), clip["place"])):
            if ("p", place, place) not in seen:
                seen.append(("p", place, place))
    for kind, a, key in seen:
        if kind == "p":
            p = series["places"][a]
            refs = [("whole", "node:" + use(series, f"place/{p['part_of']}"))] if p.get("part_of") else []
            out.append(node(use(series, f"place/{a}"), "image", IMAGE_MODEL, place_prompt(series, p), refs, ratio="4:3", resolution="2K"))
        elif key.endswith("-face"):
            out.append(node(use(series, f"cast/{key}"), "image", IMAGE_MODEL, face_prompt(series, cast[a]), ratio="1:1", resolution="2K"))
        else:
            name = key[len(a) + 1:]
            base = outfit(cast[a], name)[1]
            refs = [("before", "node:" + use(series, f"cast/{a}-{base}"))] if base else []
            out.append(node(use(series, f"cast/{key}"), "image", IMAGE_MODEL, outfit_prompt(series, cast[a], name), refs, ratio="4:3", resolution="2K"))
    return out


def turn_node(series, who, outfit, sec=4, res="720p"):
    c = series["cast"][who]
    prompt = (f"One continuous {sec}-second shot, no cuts. {c['name'].split()[0]} stands still in a plain mid-gray studio, seen from the chest up, "
              f"face and hair exactly as in {{{{{alias(who, 'face')}}}}}, clothes exactly as in {{{{{alias(who, outfit)}}}}}. "
              "The camera travels one full circle around them at eye level and a steady speed. The person does not turn, talk or change expression. "
              "Soft even light, sharp focus, no motion blur. Silent. No text.")
    return node(f"cast/{who}-turn", "video", "happywan", prompt,
                [(alias(who, "face"), "node:" + use(series, f"cast/{who}-face")), (alias(who, outfit), "node:" + use(series, f"cast/{who}-{outfit}"))],
                duration=sec, ratio="9:16", resolution=res)


def test_nodes(series, t, base, tries):
    """The same short action with four kinds of reference, so the face can be compared fairly."""
    who, wear_id = t["who"], t["outfit"]
    c, name = series["cast"][who], series["cast"][who]["name"].split()[0]
    wearing = outfit(c, wear_id)[0]
    stills = sorted((base / "out" / "cast" / f"{who}-stills").glob("*.png"))
    face, wear = (alias(who, "face"), "node:" + use(series, f"cast/{who}-face")), (alias(who, wear_id), "node:" + use(series, f"cast/{who}-{wear_id}"))
    sheet = f"{name}: face and hair exactly as in {{{{{face[0]}}}}}, clothes exactly as in {{{{{wear[0]}}}}}."
    sets = {
        "words": (f"{name}, {c['age']}: {c['face']} Wearing {wearing}", []),
        "sheets": (sheet, [face, wear]),
        "video": (sheet + " {{turn}} shows the same person from every side.", [face, wear, ("turn", f"node:cast/{who}-turn")]),
    }
    if stills:
        refs = [(f"side{i}", "file:" + p.as_posix()) for i, p in enumerate(stills, 1)]
        sets["stills"] = (sheet + " The same person from other sides: " + ", ".join(f"{{{{{a}}}}}" for a, _ in refs) + ".", [face, wear] + refs)
    out = []
    for kind, (person, refs) in sets.items():
        prompt = (f"Vertical 9:16 live-action shot, {t['sec']} seconds, one continuous take.\nPERSON: {person}\nACTION: {t['action']}\n"
                  f"STYLE: {series['look']['photo']} {series['look']['light']}\nNobody speaks. No music, no text.")
        for i in range(1, tries + 1):
            out.append(node(f"test/{kind}-{i}", "video", "happywan", prompt, refs, duration=t["sec"], ratio="9:16", resolution="480p"))
    if not stills:
        print("note: no stills found, so the `stills` condition is left out. See references/cast-and-places.md", file=sys.stderr)
    return out


def clip_folder(ep, model):
    return f"E{int(ep['episode']):02d}-" + re.sub(r"[^a-z0-9]+", "-", model.lower()).strip("-")


def build(series, ep, base, stage, tries=3, model=None, only=None, take=1):
    if stage == "sheets":
        return sheets(series, ep)
    t = series.get("test")
    if stage in ("turn", "test") and not t:
        die("add a `test` block to the series file: who, outfit, sec, action")
    if stage == "turn":
        return [turn_node(series, t["who"], t["outfit"])]
    if stage == "test":
        return test_nodes(series, t, base, tries)
    model = model or ep.get("model", series.get("model", "happywan"))
    res = ep.get("resolution", RESOLUTION)
    if model in LIMITS:
        lim = LIMITS[model]
        if res not in lim["res"]:
            die(f"{model} has no {res}, use one of {', '.join(lim['res'])}")
        for c in ep["clips"]:
            if not lim["sec"][0] <= seconds(c) <= lim["sec"][1]:
                die(f"clip {c['id']} is {seconds(c)}s, {model} takes {lim['sec'][0]}-{lim['sec'][1]}s")
    unknown = set(only or []) - {c["id"] for c in ep["clips"]}
    if unknown:
        die(f"no such clip: {', '.join(sorted(unknown))}")
    carry, version = carried(ep), f"-v{take}" if take > 1 else ""
    return [node(f"{clip_folder(ep, model)}/{c['id']}{version}", "video", model, clip_prompt(series, ep, c, carry),
                 clip_refs(series, c), duration=int(seconds(c)), ratio="9:16", resolution=res) for c in ep["clips"] if not only or c["id"] in only]


# ---------------------------------------------------------------- canvas
def on_canvas(base):
    """{card key: already has a picture or clip} for the bound canvas, or None when there is no canvas to ask."""
    out, cursor = {}, None
    try:
        while True:
            d = dreamina("node", "list", "--limit", "100", *(["--cursor", cursor] if cursor else []), cwd=base)
            out.update({i["key"]: bool(i.get("selectedAssetId")) for i in d["items"] if i.get("key")})
            cursor = d.get("nextCursor")
            if not cursor:
                return out
    except SystemExit as e:
        print(f"note: could not read the canvas ({e}). Bind this folder with `dreamina-novel init` first", file=sys.stderr)
        return None


def groups(series, ep, keys):
    """Fixed places for every card of this series: one row per person, places under them, one row per episode and model on the right."""
    def version(k):
        m = re.fullmatch(r"(.+?)(?:-v(\d+))?", k)
        return m[1], int(m[2] or 1)
    out, y, wide, cast = [], 0, 2, []
    for who, c in series["cast"].items():
        order = ["face", *c["outfits"]]
        row = []
        for k in keys:
            name, v = version(k.removeprefix("cast/"))
            if k.startswith(f"cast/{who}-") and name.removeprefix(f"{who}-") in order:
                row.append((order.index(name.removeprefix(f"{who}-")), v, k))
        cast += [{"key": k, "x": 600 * i, "y": y} for i, (_, _, k) in enumerate(sorted(row))]
        wide, y = max(wide, len(row)), y + 500 * bool(row)
    if cast:
        out.append({"name": "Cast", "nodes": cast})
    places = sorted(k for k in keys if k.startswith("place/"))
    if places:
        top = y + 200 * bool(cast)
        out.append({"name": "Places", "nodes": [{"key": k, "x": 600 * (i % 2), "y": top + 500 * (i // 2)} for i, k in enumerate(places)]})
    left, y = 600 * wide + 400, 0
    ids = [c["id"] for c in ep["clips"]]
    for folder in sorted({k.split("/")[0] for k in keys if re.match(r"E\d+-[^/]+/", k)}):
        rows = [(version(k.split("/")[1]), k) for k in keys if k.startswith(folder + "/")]
        cols = sorted({n for (n, _), _ in rows}, key=lambda n: (ids.index(n) if n in ids else len(ids), n))
        takes = sorted({v for (_, v), _ in rows})
        number, model = re.match(r"E0*(\d+)-(.+)", folder).groups()
        out.append({"name": f"Episode {number}, {model}", "nodes": [{"key": k, "x": left + 520 * cols.index(n), "y": y + 560 * takes.index(v)} for (n, v), k in sorted(rows)]})
        y += 560 * len(takes) + 160
    tests = sorted(k for k in keys if k.startswith("test/") or re.fullmatch(r"cast/.+-turn(-v\d+)?", k))
    if tests:
        out.append({"name": "Face test", "nodes": [{"key": k, "x": left + 520 * (i % 4), "y": y + 560 * (i // 4)} for i, k in enumerate(tests)]})
    return out


def batch(series, ep, new, state):
    """Cards Dreamina will accept now. It refuses a whole batch if one card points at a picture that does not exist yet."""
    made = [n["key"] for n in new if (state or {}).get(n["key"])]
    new = [n for n in new if n["key"] not in made]
    now, later, missing = [], [], set()
    for n in new:
        wait = [r.split("=node:")[1] for r in n.get("refs", []) if "=node:" in r and not (state or {}).get(r.split("=node:")[1])]
        missing.update(wait)
        (later if wait else now).append(n)
    if made:
        print(f"already made, left alone: {', '.join(made)}. For another try use `--take 2`, or a new version name for a sheet", file=sys.stderr)
    if later:
        print(f"waiting for {', '.join(sorted(missing))}: {', '.join(n['key'] for n in later)}. Make and approve those first, then run this command again", file=sys.stderr)
    return {"nodes": now, "groups": groups(series, ep, list(dict.fromkeys([*(state or {}), *(n["key"] for n in now)])))}


# ---------------------------------------------------------------- cost
def dreamina(*args, cwd=None):
    exe = os.environ.get("DREAMINA_NOVEL") or shutil.which("dreamina-novel")
    if not exe:
        die("dreamina-novel was not found. Install it or set DREAMINA_NOVEL to its full path")
    r = subprocess.run([exe, *args, "-j"], capture_output=True, text=True, encoding="utf-8", cwd=cwd)
    try:
        d = json.loads(r.stdout[r.stdout.index("{"):])
    except ValueError:
        die(f"dreamina-novel {' '.join(args[:2])} gave no JSON: {(r.stderr or r.stdout)[:300]}")
    if d.get("status") != "success":
        die(f"dreamina-novel {' '.join(args[:2])}: {json.dumps(d.get('error'))[:300]}")
    return d["data"]


def price_key(n, ref_seconds):
    p = n["params"]
    vids = [r for r in n.get("refs", []) if r.startswith("turn=")]
    return (n["model"], n["type"], p.get("resolution"), int(p.get("duration", 0)), len(vids), len(vids) * ref_seconds)


def cost(nodes, ref_seconds=4):
    keys = sorted({price_key(n, ref_seconds) for n in nodes})

    def ask(k):
        model, kind, res, dur, vids, vsec = k
        a = ["credit", "estimate", "--model", model, "--resolution", res]
        a += ["--duration", str(dur)] if kind == "video" else ["--count", "1"]
        a += ["--references", str(vids), "--reference-seconds", str(vsec)] if vids else []
        return dreamina(*a)["items"][0].get("estimatedCredits")
    with ThreadPoolExecutor(6) as ex:
        prices = dict(zip(keys, ex.map(ask, keys)))
    return [(n["key"], prices[price_key(n, ref_seconds)]) for n in nodes]


# ---------------------------------------------------------------- readable script, captions, mix
def script_md(series, ep):
    out = [f"# {series['title']} | Episode {ep['episode']}: {ep['title']}", "", f"**Hook:** {ep['hook']}", "", f"**Cliffhanger:** {ep['cliffhanger']}", ""]
    clip_now = None
    for clip, s, t in walk(ep):
        if clip is not clip_now:
            clip_now = clip
            out += [f"## Clip {clip['id']} | {series['places'][clip['place']]['name']}, {clip.get('time', 'day')} | {seconds(clip):g}s", ""]
        out.append(f"**{s['id']} | {t:g}-{t + s['sec']:g}s | {s['frame']}.** {s['action']}" + (f" *Sound: {s['sound']}.*" if s.get("sound") else ""))
        for l in s.get("lines", []):
            tag = "" if l.get("how", "camera") == "camera" else " (recorded)"
            out.append(f"> **{series['cast'][l['who']]['name'].split()[0].upper()}**{tag}: {l['text']}")
        if s.get("card"):
            out.append(f"> *Added in the edit: {s['card']}*")
        out.append("")
    return "\n".join(out)


def stamp(t):
    ms = round(t * 1000)
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def split_line(text, size=7):
    w = text.split()
    parts = max(1, -(-len(w) // size))
    step = -(-len(w) // parts)
    return [" ".join(w[i:i + step]) for i in range(0, len(w), step)]


def srt(ep, cards=False):
    """Planned timing. Listen to the finished clips and move the times where the actor speaks earlier or later."""
    rows = []
    for _, s, t in walk(ep):
        if cards:
            if s.get("card"):
                rows.append((t, t + s["sec"], s["card"]))
            continue
        lines = s.get("lines", [])
        n = sum(words(l["text"]) for l in lines)
        at = t + (lines[0].get("at", 0) if lines else 0)
        room = t + s["sec"] - at
        for l in lines:
            for part in split_line(l["text"]):
                d = min(room * words(part) / n, words(part) / 1.9 + 0.35) if n else 0
                rows.append((at, at + d, part))
                at += d
    return "\n".join(f"{i}\n{stamp(a)} --> {stamp(b)}\n{x}\n" for i, (a, b, x) in enumerate(rows, 1))


def dubs(ep):
    for clip, s, t in walk(ep):
        for i, l in enumerate(s.get("lines", []), 1):
            if l.get("how", "camera") == "dub":
                yield l.get("file") or f"{clip['id']}-{s['id']}-{i}.wav", t + l.get("at", 0), l


def mix(ep, video, folder, out):
    items = list(dubs(ep))
    if not items:
        die("this episode has no recorded (dub) lines")
    if Path(out).exists():
        die(f"{out} already exists, choose another name")
    cmd, parts, tags = ["ffmpeg", "-v", "error", "-i", video], [], "[0:a]"
    for i, (name, at, l) in enumerate(items, 1):
        p = Path(folder) / name
        if not p.exists():
            die(f"missing recording: {p}")
        cmd += ["-i", str(p)]
        cut = f"atrim=start={l['from']}," if l.get("from") else ""
        end = f"atrim=duration={l['for']}," if l.get("for") else ""
        fx = "highpass=f=320,lowpass=f=3300,acompressor=ratio=4,volume=1.2," if l.get("fx") == "phone" else ""
        parts.append(f"[{i}:a]{cut}{end}asetpts=PTS-STARTPTS,{fx}aresample=48000,aformat=channel_layouts=stereo,adelay={round(at * 1000)}:all=1[d{i}]")
        tags += f"[d{i}]"
    parts.append(f"{tags}amix=inputs={len(items) + 1}:duration=first:normalize=0,alimiter=limit=0.95[a]")
    r = subprocess.run(cmd + ["-filter_complex", ";".join(parts), "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", out], capture_output=True, text=True)
    if r.returncode:
        die("ffmpeg: " + r.stderr[-500:])


# ---------------------------------------------------------------- board and receipt
def find_media(base, key):
    folder, stem = key.split("/")
    for d in (base / "out" / folder, base / "out"):
        for ext in (".png", ".jpg", ".jpeg", ".webp", ".mp4", ".webm"):
            if (d / (stem + ext)).exists():
                return (d / (stem + ext)).relative_to(base).as_posix()
    return None


def board(series, ep, base):
    e = html.escape
    info = check(series, ep)[2]
    total = info["seconds"]

    def newest(n):
        """The latest take of this clip that is on disk."""
        folder, cid = n["key"].split("/")
        found = [(int(m[1] or 1), m[0]) for p in (base / "out" / folder).glob("*") if (m := re.fullmatch(re.escape(cid) + r"(?:-v(\d+))?", p.stem))]
        return {**n, "key": f"{folder}/{max(found)[1]}"} if found else n

    def card(n, extra=""):
        m = find_media(base, n["key"])
        if m and m.endswith((".mp4", ".webm")):
            media = f'<video src="{e(m, True)}" controls muted loop playsinline preload="metadata"></video>'
        else:
            media = f'<img src="{e(m, True)}" alt="{e(n["key"], True)}" loading="lazy">' if m else '<div class="empty">Not made yet</div>'
        meta = " · ".join(v + ("s" if k == "duration" else "") for k, v in n["params"].items())
        return (f'<article class="{n["type"]}{" done" if m else ""}">{media}<h3>{e(n["key"])}</h3><p class="meta">{e(n["model"])} · {e(meta)}</p>{extra}'
                f'<details><summary>Prompt</summary><button type="button">Copy prompt</button><pre>{e(n["prompt"])}</pre></details></article>')
    sh, cl = sheets(series, ep), [newest(n) for n in build(series, ep, base, "clips")]
    bars = "".join(f'<i style="flex:{s["sec"]}" class="{"talk" if s.get("lines") else ""}" title="{e(c["id"] + "/" + s["id"] + ": " + s["action"], True)}"><b>{e(c["id"])}{e(s["id"])}</b></i>' for c, s, _ in walk(ep))
    clips = []
    for pick, clip in zip(cl, ep["clips"]):
        talk = "".join(f'<li><b>{e(series["cast"][l["who"]]["name"].split()[0])}</b> {e(l["text"])}</li>' for s in clip["shots"] for l in s.get("lines", []))
        clips.append(card(pick, f"<ul>{talk}</ul>"))
    made = sum(bool(find_media(base, n["key"])) for n in sh + cl)
    css = """:root{--bg:#0b1820;--card:#122631;--line:#234050;--ink:#eef3f5;--dim:#9db2bc;--hot:#ff9f45}*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 Manrope,Segoe UI,system-ui,sans-serif}main{max-width:1320px;margin:auto;padding:48px 24px 80px}h1{font:400 clamp(40px,7vw,84px)/1 Anton,Impact,'Arial Narrow',sans-serif;margin:0 0 12px;text-wrap:balance}h2{font:400 32px/1.1 Anton,Impact,'Arial Narrow',sans-serif;margin:56px 0 18px}h3{font-size:15px;margin:12px 0 2px;overflow-wrap:anywhere}.meta,.lead{color:var(--dim);margin:0;font-variant-numeric:tabular-nums}.lead{max-width:70ch}.lead b{color:var(--hot)}.nums{display:flex;flex-wrap:wrap;gap:12px 36px;margin:28px 0}.nums b{display:block;font:400 38px/1 Anton,Impact,sans-serif}.nums span{color:var(--dim)}.bar{display:flex;gap:3px;height:54px}.bar i{background:#1c3a49;border-radius:4px;min-width:0;display:grid;place-items:center;font-style:normal;overflow:hidden}.bar .talk{background:var(--hot);color:#1b1206}.bar b{font-size:11px}.grid{display:grid;gap:18px;grid-template-columns:repeat(auto-fill,minmax(240px,1fr))}article{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:12px}article.done{border-color:var(--hot)}img,video,.empty{width:100%;border-radius:6px;display:block;background:#0d1d27}.empty{aspect-ratio:4/3;display:grid;place-items:center;color:var(--dim);border:1px dashed var(--line)}.video .empty,video{aspect-ratio:9/16;object-fit:cover}.image img{aspect-ratio:4/3;object-fit:contain}ul{padding:0;margin:10px 0;list-style:none;font-size:14px}li{margin:4px 0}li b{color:var(--hot)}summary{cursor:pointer;color:var(--hot);margin-top:8px}button{margin:10px 0;background:var(--hot);color:#1b1206;border:0;border-radius:6px;padding:7px 12px;font:inherit;font-weight:700;cursor:pointer}pre{white-space:pre-wrap;overflow-wrap:anywhere;font:12px/1.5 'JetBrains Mono',Consolas,monospace;color:var(--dim);max-height:300px;overflow:auto;margin:0}:focus-visible{outline:2px solid var(--ink);outline-offset:2px}"""
    js = "document.querySelectorAll('button').forEach(b=>b.onclick=async()=>{const t=b.nextElementSibling;try{await navigator.clipboard.writeText(t.textContent);b.textContent='Copied'}catch(e){const r=document.createRange();r.selectNodeContents(t);const s=getSelection();s.removeAllRanges();s.addRange(r);b.textContent='Selected, press Ctrl+C'}})"
    nums = [(total, "seconds"), (info["shots"], "shots"), (info["words_per_minute"], "words per minute"), (f"{made}/{len(sh) + len(cl)}", "files made")]
    return (f'<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(series["title"])} E{ep["episode"]}</title><style>{css}</style><main>'
            f'<h1>{e(series["title"])}</h1><p class="lead">Episode {ep["episode"]}: {e(ep["title"])}</p><div class="nums">{"".join(f"<div><b>{a}</b><span>{b}</span></div>" for a, b in nums)}</div>'
            f'<p class="lead"><b>Hook</b> {e(ep["hook"])}</p><p class="lead"><b>Cliffhanger</b> {e(ep["cliffhanger"])}</p>'
            f'<h2>Timeline</h2><div class="bar">{bars}</div><p class="meta" style="margin-top:8px">Orange shots have dialogue.</p>'
            f'<h2>Cast and places</h2><div class="grid">{"".join(card(n) for n in sh)}</div><h2>Clips</h2><div class="grid">{"".join(clips)}</div></main><script>{js}</script></html>')


def receipt(data):
    p = data.get("project") or {}
    rows = p.get("entries") or []
    out = ["# Credit receipt", "", f"Runs: {p.get('runs', len(rows))}", "", "| Item | Model | Charged | Returned |", "|---|---|---:|---:|"]
    charged = back = 0
    for r in rows:
        c = r.get("deducted", r.get("preDeducted", 0)) or 0
        b = r.get("returned", 0) or 0
        charged, back = charged + c, back + b
        out.append(f"| {r.get('key') or r.get('nodeKey') or r.get('kind') or '-'} | {r.get('modelId') or '-'} | {c:,} | {b:,} |")
    d, b = p.get("deductedTotal", charged), p.get("returnedTotal", back)
    out += ["", f"**Reported by Dreamina: {d:,} charged, {b:,} returned.**"]
    if rows and charged != d:
        out.append(f"\nThe rows add up to {charged:,}, not {d:,}. Trust the Dreamina total and look at the raw ledger.")
    return "\n".join(out)


def write(path, text):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(text, encoding="utf-8", newline="\n")
    print("wrote", path)


def main():
    ap = argparse.ArgumentParser(description="ertan-drama helper. No command here spends credits.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, text in (("check", "find timing, casting and continuity problems"), ("script", "write a readable script"), ("nodes", "build the file for `node batch`"),
                       ("cost", "ask Dreamina for estimates"), ("srt", "write captions and cards"), ("mix", "lay recorded lines over the video"), ("board", "write a visual overview page")):
        p = sub.add_parser(name, help=text)
        p.add_argument("episode")
        if name in ("nodes", "cost"):
            p.add_argument("--stage", required=name == "nodes", choices=["sheets", "turn", "test", "clips"])
            p.add_argument("--tries", type=int, default=3)
            p.add_argument("--model", help="film the clips with another video model")
            p.add_argument("--only", type=lambda x: x.split(","), help="only these clips, for example B or B,D")
            p.add_argument("--take", type=int, default=1, help="2 for a second try, so the first one is kept")
        if name in ("script", "nodes", "srt", "board", "mix"):
            p.add_argument("--out", required=name in ("nodes", "mix"))
        if name == "mix":
            p.add_argument("--video", required=True)
            p.add_argument("--dubs", required=True)
    p = sub.add_parser("receipt", help="write what was really spent, from the project folder")
    p.add_argument("--from-file", help="saved output of `dreamina-novel credit get --full -j`")
    p.add_argument("--out", default="receipt.md")
    a = ap.parse_args()
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding="utf-8")
    if a.cmd == "receipt":
        d = read_json(a.from_file) if a.from_file else dreamina("credit", "get", "--full")
        return write(a.out, receipt(d.get("data", d)))
    series, ep, base = load(a.episode)
    err, warn, info = check(series, ep)
    if a.cmd == "check" or err:
        for x in err:
            print("ERROR", x)
        for x in warn:
            print("warn ", x)
        print(json.dumps(info))
        print("NOT READY" if err else "READY")
        sys.exit(1 if err else 0)
    stem = Path(a.episode).stem
    if a.cmd == "script":
        write(a.out or base / f"{stem}.md", script_md(series, ep))
    elif a.cmd == "nodes":
        d = batch(series, ep, build(series, ep, base, a.stage, a.tries, a.model, a.only, a.take), on_canvas(base))
        if not d["nodes"]:
            die("nothing to make right now, see the notes above")
        write(a.out, json.dumps(d, ensure_ascii=False, indent=1))
        print("cards:", " ".join(n["key"] for n in d["nodes"]))
    elif a.cmd == "cost":
        grand = 0
        state = on_canvas(base) or {}
        for st in [a.stage] if a.stage else ["sheets", "clips"]:
            rows = cost([n for n in build(series, ep, base, st, a.tries, a.model, a.only, a.take) if not state.get(n["key"])])
            if a.stage:
                for k, c in rows:
                    print(f"  {k:<28}{c if c is not None else 'unknown':>9}")
            known = sum(c or 0 for _, c in rows)
            grand += known
            print(f"{st:<8}{len(rows):>3} items {known:>9,} credits" + (" (some prices unknown)" if any(c is None for _, c in rows) else "") + ("" if rows else " (already made)"))
        if not a.stage:
            print(f"total               {grand:>9,} credits, before any second tries")
        print("Estimate only. Run `dreamina-novel credit estimate --key ...` on the real nodes before paying.")
    elif a.cmd == "srt":
        out = Path(a.out or base / f"{stem}.srt")
        write(out, srt(ep))
        if any(s.get("card") for _, s, _ in walk(ep)):
            write(out.with_suffix(".cards.srt"), srt(ep, cards=True))
    elif a.cmd == "mix":
        mix(ep, a.video, a.dubs, a.out)
        print("wrote", a.out)
    elif a.cmd == "board":
        write(a.out or base / f"{stem}-board.html", board(series, ep, base))


if __name__ == "__main__":
    main()
