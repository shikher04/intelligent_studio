"""Channel tools added to the pipeline: script reviews, subtitles, topics, analytics, Reels and the export check.
pipeline.py calls register() and hands over its own helpers as P. Standard library only."""
import csv, datetime, json, math, os, re, shutil, subprocess, sys, tempfile
from types import SimpleNamespace

P = None


# ---------- stage 1: hooks and language ----------
def words(t):
    return re.findall(r"\w+", re.sub(r"\[[^\]]*\]", " ", t.lower()))

def script_reviews(ep):
    """Openings scored by the hook-judge, and a native reader's check. Each is a different agent from the writer.
    Turn either off with script_reviews in studio.json. The fact check is separate and cannot be turned off."""
    out, on = [], P.CFG["script_reviews"]
    h = P.load(ep.p("reviews", "hooks.json"), {}); hooks = h.get("hooks", [])
    if "hooks" not in on:
        pass
    elif not 3 <= len(hooks) <= 5:
        out.append("hooks: write 3 to 5 openings and have the hook-judge score them (reviews/hooks.json)")
    else:
        pick = next((x for x in hooks if x.get("id") == h.get("pick")), None)
        if not pick or any(not isinstance(x.get("score"), (int, float)) for x in hooks):
            out.append("hooks: every opening needs a score, and one must be the pick")
        elif pick.get("honest") is not True:
            out.append("hooks: the pick must be marked honest (true, and kept by the episode)")
        elif os.path.exists(ep.p("02-script-en.md")):
            m = re.search(r"\[SCENE 1\].*?\[VOICEOVER\]\W*(.*?)(?=\n\s*\[(?:ON-SCREEN|SCENE)|\Z)", open(ep.p("02-script-en.md"), encoding="utf-8").read(), re.S)
            if not m or words(pick.get("text", ""))[:5] != words(m.group(1))[:5]:
                out.append("hooks: Scene 1 of the English script does not open with the picked hook")
    lang = ep.m["language"]
    if lang != "en" and "language" in on:
        r = P.load(ep.p("reviews", "language.json"), {})
        if r.get("verdict") not in ("pass", "changes"):
            out.append(f"language: no review yet. Run the language-polisher agent on 02-script-{lang}.md")
        out += [f"language: scene {x.get('scene')} not done yet: {x.get('now', '')[:60]}" for x in r.get("lines", []) if not x.get("done")]
    return out


# ---------- subtitles ----------
def cue_texts(text, limit=84):
    """Cut narration into subtitle-sized pieces: at tags and sentence ends first, then at commas, then between words."""
    out = []
    for part in re.split(r"\[[^\]]*\]", text):
        for sent in re.findall(r"[^।?!.。！？؟]+[।?!.。！？؟]+[\"”']?|[^।?!.。！？؟]+$", part.strip()):
            sent = sent.strip()
            while len(sent) > limit:
                n = math.ceil(len(sent) / limit); goal = len(sent) / n
                spots = [m.end() for m in re.finditer(r"[,;:،、，]\s?", sent)]
                near = [i for i in spots if 0.6 * goal <= i <= limit]
                if not near:
                    near = [m.end() for m in re.finditer(r"\s", sent) if m.end() <= limit]
                if not near:  # a language written without spaces
                    near = [limit]
                cut = min(near, key=lambda i: abs(i - goal))
                out.append(sent[:cut].strip()); sent = sent[cut:].strip()
            if sent:
                out.append(sent)
    merged = []
    for s in out:
        if merged and len(merged[-1]) < 14 and len(merged[-1]) + len(s) < limit:
            merged[-1] += " " + s
        else:
            merged.append(s)
    return merged

def two_lines(t, width=42):
    if len(t) <= width:
        return t
    mid = min((m.start() for m in re.finditer(r"\s", t)), key=lambda i: abs(i - len(t) / 2), default=None)
    return t if mid is None else t[:mid] + "\n" + t[mid + 1:]

def quiet(path, length):
    r = subprocess.run(["ffmpeg", "-nostats", "-i", path, "-af", "silencedetect=n=-35dB:d=0.2", "-f", "null", "-"], capture_output=True, text=True).stderr
    s = [max(float(x), 0) for x in re.findall(r"silence_start: (-?[\d.]+)", r)]
    e = [min(float(x), length) for x in re.findall(r"silence_end: ([\d.]+)", r)]
    return [(a, b) for a, b in zip(s, e + [length] * (len(s) - len(e))) if b > a]

def place(texts, path, length):
    """Give each piece its time inside the scene. Its length in letters says how long it should take; the cuts between
    pieces are moved together so that they fall on the real pauses in the voice."""
    gaps = [g for g in quiet(path, length)]; first = gaps[0][1] if gaps and gaps[0][0] < 0.05 else 0.0
    last = gaps[-1][0] if gaps and gaps[-1][1] > length - 0.05 else length
    inner = [g for g in gaps if g[0] > first and g[1] < last]
    def spoken(a, b):
        return b - a - sum(max(0, min(b, y) - max(a, x)) for x, y in inner)
    rate = spoken(first, last) / sum(map(len, texts))
    spots = [(a, b, -1.5 * min(b - a, 1.5)) for a, b in inner]
    t = first + 0.4
    while t < last - 0.3:  # places without a pause are allowed, at a price
        if not any(a - 0.1 <= t <= b + 0.1 for a, b in inner):
            spots.append((t, t, 0.5))
        t += 0.2
    spots.sort()
    def cost(d, n):
        want = n * rate
        return (d - want) ** 2 / (0.25 * want + 0.2) + (5 if d < 0.5 else 0)
    state = {(-1): (0.0, [])}
    for n in map(len, texts[:-1]):
        new = {}
        for k, (a, b, price) in enumerate(spots):
            best = min(((c + cost(spoken(spots[p][1] if p >= 0 else first, a), n) + price, way) for p, (c, way) in state.items() if p < k), key=lambda x: x[0], default=None)
            if best:
                new[k] = (best[0], best[1] + [k])
        state = new or state
    if texts[1:] and state and -1 not in state:
        _, way = min(((c + cost(spoken(spots[p][1], last), len(texts[-1])), way) for p, (c, way) in state.items()), key=lambda x: x[0])
        ends = [spots[k][:2] for k in way]
    else:
        ends = []
    if len(ends) != len(texts) - 1:  # too short to place: share the time evenly
        step = (last - first) / len(texts); ends = [(first + step * i, first + step * i) for i in range(1, len(texts))]
    starts = [first] + [b for _, b in ends]
    return list(zip(starts, [a for a, _ in ends] + [last], texts))

def stamp(t):
    ms = round(t * 1000)
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"

def srt_name(lang):
    return f"final/subtitles_{lang}.srt"

def cmd_subtitles(a):
    """Subtitle files for YouTube from the approved script, timed to the voice."""
    ep = P.Episode(a.episode); t = P.load(ep.p("audio", "voice-timings.json"))
    if not shutil.which("ffmpeg"):
        P.die(f"ffmpeg is not installed: {P.install_hint()}")
    for lang in dict.fromkeys([ep.m["language"], "en"]):
        real = ep.m["language"]; ep.m["language"] = lang
        scenes = {s["scene"]: s for s in P.parse_script(ep)}; ep.m["language"] = real
        rows = []
        for sc in t["scenes"]:
            if sc["scene"] not in scenes:
                P.die(f"02-script-{lang}.md has no scene {sc['scene']}")
            rows += [(sc["start"] + x, sc["start"] + y, s) for x, y, s in place(cue_texts(scenes[sc["scene"]]["text"]), ep.p(sc["file"]), sc["audio"])]
        with open(ep.p(srt_name(lang)), "w", encoding="utf-8") as f:
            f.writelines(f"{i}\n{stamp(x)} --> {stamp(y)}\n{two_lines(s)}\n\n" for i, (x, y, s) in enumerate(rows, 1))
        fast = sum(1 for x, y, s in rows if len(s) / (y - x) > 25)
        print(f"Wrote {srt_name(lang)}: {len(rows)} lines, last ends at {stamp(rows[-1][1])[3:8]}" + (f"; {fast} are quick to read" if fast else ""))
    end = ep.p("final", "Episode.mp4")
    if os.path.exists(end) and abs(P.probe(end) - t["total"]) > 0.7:
        print(f"  WARNING: Episode.mp4 runs {P.probe(end):.1f}s but the voice plan is {t['total']:.1f}s. Editing moved the timing, so check the subtitles")

def seo_problems(ep):
    if not shutil.which("ffmpeg"):
        return []
    return [f"{srt_name(l)} is missing. Run: subtitles {ep.name}" for l in dict.fromkeys([ep.m["language"], "en"]) if not os.path.exists(ep.p(srt_name(l)))]


# ---------- export check ----------
def frame(path, t, fmt, size="32:18"):
    return subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{max(t, 0):.2f}", "-i", path, "-frames:v", "1", "-vf", f"scale={size},format={fmt}", "-f", "rawvideo", "-"], capture_output=True).stdout

def raw_yuv(path, t):
    """The clip's own Y, U and V as if they were red, green and blue: what a wrong export looks like."""
    b = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{max(t, 0):.2f}", "-i", path, "-frames:v", "1", "-vf", "scale=32:18:out_range=pc,format=yuv444p", "-f", "rawvideo", "-"], capture_output=True).stdout
    n = len(b) // 3
    return bytes(b[k * n + i] for i in range(n) for k in range(3))

def apart(a, b):
    return sum(abs(x - y) for x, y in zip(a, b)) / max(len(a), 1) if a and len(a) == len(b) else 999

def export_faults(ep, path):
    """Shots whose colours broke in the export, and shots that look unlike their clip."""
    broken, odd = [], []
    for s in ep.shots()["shots"]:
        clip = ep.p(P.media("clip", s)); mid = s["length"] / 2
        if not os.path.exists(clip):
            continue
        got = frame(path, s["start"] + mid, "rgb24"); right = apart(got, frame(clip, mid, "rgb24")); wrong = apart(got, raw_yuv(clip, mid))
        if wrong < right and wrong < 25 and right > 15:
            broken.append(s)
        elif right > 35:
            odd.append(s)
    return broken, odd

def clock(t):
    return f"{round(t) // 60}:{round(t) % 60:02d}"

def export_problems(ep):
    path = ep.p("final", "Episode.mp4")
    if not os.path.exists(path) or not shutil.which("ffmpeg"):
        return []
    broken, _ = export_faults(ep, path)
    return [f"wrong colours in the export at {clock(s['start'])}-{clock(s['start'] + s['length'])} (shot {s['id']}). Replace that clip in the editor and export again" for s in broken]

def cmd_check_export(a):
    """Compare every shot of the exported video with its clip."""
    ep = P.Episode(a.episode); path = ep.p("final", a.file)
    if not os.path.exists(path):
        P.die(f"final/{a.file} does not exist")
    plan, got = P.load(ep.p("audio", "voice-timings.json"))["total"], P.probe(path)
    broken, odd = export_faults(ep, path)
    print(f"  length {got:.1f}s, plan {plan:.1f}s" + ("" if abs(got - plan) < 0.7 else "  <- different, so editing moved the timing"))
    for s in broken:
        print(f"  WRONG COLOURS  {clock(s['start'])}-{clock(s['start'] + s['length'])}  shot {s['id']}")
    for s in odd:
        print(f"  look at        {clock(s['start'])}-{clock(s['start'] + s['length'])}  shot {s['id']}: unlike its clip, maybe on purpose")
    if broken:
        P.die(f"{len(broken)} shots have wrong colours. Replace those clips in the editor and export again")
    print("  colours ok")


# ---------- topics and calendar ----------
WEIGHTS = {"hook": 3, "demand": 3, "sources": 2, "visuals": 2}

def topics_path():
    return os.path.join(P.ROOT, "channel", "topics.json")

def topic_score(t):
    return round(100 * sum(t[k] * w for k, w in WEIGHTS.items()) / (5 * sum(WEIGHTS.values())))

def cmd_topics(a):
    """The channel's ranked list of ideas and its posting calendar."""
    d = P.load(topics_path(), {"topics": []}); ts = d["topics"]
    today = datetime.date.today()
    def find():
        t = next((t for t in ts if str(t["id"]) == str(a.what)), None)
        return t or P.die(f"no topic {a.what}. See: topics list")
    if a.action == "add":
        if not a.what:
            P.die('usage: topics add "<title>" --hook 4 --demand 3 --sources 5 --visuals 4 --why "..."')
        if any(words(t["title"]) == words(a.what) for t in ts):
            P.die("that topic is already on the list")
        marks = {k: getattr(a, k) for k in WEIGHTS}
        if any(v is None for v in marks.values()):
            P.die("give all four marks from 1 to 5: --hook --demand --sources --visuals")
        t = dict(id=max([x["id"] for x in ts], default=0) + 1, title=a.what, playlist=a.playlist or "", status="idea", date="", why=a.why or "", added=str(today), **marks)
        ts.append(t); print(f"Added {t['id']}: {t['title']} ({topic_score(t)}/100)")
    elif a.action == "set":
        t = find()
        for k in list(WEIGHTS) + ["playlist", "why", "status", "date"]:
            v = getattr(a, k)
            if v is not None:
                if k == "date" and v:
                    try:
                        datetime.date.fromisoformat(v)
                    except ValueError:
                        P.die("--date is written 2027-01-14")
                t[k] = v
        print(f"{t['id']}: {t['title']} | {t['status']} | {t['date'] or 'no date'} | {topic_score(t)}/100")
    elif a.action == "plan":
        post = P.CFG["posting"]
        if not post["days"]:
            P.die("posting.days in studio.json is empty")
        taken = [datetime.date.fromisoformat(t["date"]) for t in ts if t["date"] and t["status"] != "dropped"]
        day = max([today] + [x + datetime.timedelta(days=post["every_days"] - 1) for x in taken])
        free = sorted((t for t in ts if t["status"] == "idea" and not t["date"]), key=topic_score, reverse=True)[:a.count]
        if not free:
            P.die("no ideas without a date. Add some first")
        for t in free:
            day += datetime.timedelta(days=1)
            while day.weekday() not in post["days"]:
                day += datetime.timedelta(days=1)
            t.update(date=str(day), status="planned"); day += datetime.timedelta(days=post["every_days"] - 1)
    if a.action != "list":
        P.save(topics_path(), d)
    if a.action in ("list", "plan"):
        when = [t for t in ts if t["date"] and t["status"] not in ("done", "dropped")]
        if when:
            print("Calendar" + (f" (posting time {P.CFG['posting']['time']})" if P.CFG["posting"]["time"] else ""))
            for t in sorted(when, key=lambda t: t["date"]):
                print(f"  {datetime.date.fromisoformat(t['date']):%a %d %b %Y}  {t['title']}  [{t['status']}]")
        ideas = sorted((t for t in ts if t["status"] == "idea" and not t["date"]), key=topic_score, reverse=True)
        print("Ideas, best first" if ideas else "No undated ideas")
        for t in ideas:
            print(f"  {t['id']:>3}  {topic_score(t):>3}/100  {t['title']}  (hook {t['hook']}, demand {t['demand']}, sources {t['sources']}, visuals {t['visuals']})")


# ---------- analytics ----------
def seconds(t):
    p = [float(x) for x in t.strip().split(":")]
    return sum(x * 60 ** i for i, x in enumerate(reversed(p)))

def cmd_retention(a):
    """Match the audience retention curve to the scenes and show where viewers leave."""
    ep = P.Episode(a.episode); t = P.load(ep.p("audio", "voice-timings.json")); pts = []
    if a.csv:
        with open(a.csv, encoding="utf-8-sig", newline="") as f:
            rows = list(csv.reader(f))
        head = next((i for i, r in enumerate(rows) if any("retention" in c.lower() for c in r)), None)
        if head is None:
            P.die("no 'audience retention' column in that file. Export it from YouTube Studio, or use --points 0:30=62,1:00=50")
        h = [c.lower() for c in rows[head]]
        pos = next((i for i, c in enumerate(h) if "position" in c or "time" in c), 0)
        ret = next((i for i, c in enumerate(h) if "absolute" in c and "retention" in c), next(i for i, c in enumerate(h) if "retention" in c))
        for r in rows[head + 1:]:
            try:
                x, y = r[pos].strip(), float(r[ret].strip().rstrip("%"))
                pts.append([seconds(x) if ":" in x else float(x.rstrip("%")), y, ":" in x])
            except (ValueError, IndexError):
                continue
        if pts and not pts[0][2]:
            scale = 1 if max(p[0] for p in pts) > 1.5 else 100
            pts = [[p[0] * scale / 100 * t["total"], p[1], True] for p in pts]
        if pts and max(p[1] for p in pts) <= 3:
            pts = [[p[0], p[1] * 100, True] for p in pts]
    elif a.points:
        try:
            pts = [[seconds(k), float(v.rstrip("%")), True] for k, v in (p.split("=") for p in a.points.split(","))]
        except ValueError:
            P.die("--points looks like 0:00=100,0:30=62,1:00=50")
    if len(pts) < 3:
        P.die("need at least 3 points of the curve: --csv <file> or --points 0:00=100,0:30=62,1:00=50")
    pts.sort()
    def at(x):
        if x <= pts[0][0]:
            return pts[0][1]
        for (x0, y0, _), (x1, y1, _) in zip(pts, pts[1:]):
            if x <= x1:
                return y0 + (y1 - y0) * (x - x0) / max(x1 - x0, 1e-6)
        return pts[-1][1]
    rows = []
    for s, title in zip(t["scenes"], [x["title"] for x in P.parse_script(ep)]):
        a0, a1 = at(s["start"]), at(s["start"] + s["length"])
        rows.append({"scene": s["scene"], "title": title, "start": s["start"], "from": round(a0, 1), "to": round(a1, 1), "lost": round(a0 - a1, 1),
                     "lost_per_10s": round((a0 - a1) / s["length"] * 10, 2)})
    out = {"at_30s": round(at(30), 1), "at_half": round(at(t["total"] / 2), 1), "at_end": round(at(t["total"]), 1), "scenes": rows}
    P.save(ep.p("reviews", "retention.json"), out)
    worst = {r["scene"] for r in sorted(rows[1:], key=lambda r: r["lost_per_10s"], reverse=True)[:2]}
    print(f"  still watching: {out['at_30s']}% at 0:30, {out['at_half']}% at half, {out['at_end']}% at the end")
    for r in rows:
        print(f"  scene {r['scene']:>2}  {clock(r['start']):>5}  {r['from']:>5.1f}% -> {r['to']:>5.1f}%  loses {r['lost_per_10s']:>5.2f} per 10 s  {r['title']}" + ("  <- weakest" if r["scene"] in worst else ""))


# ---------- Reels ----------
def group(scenes, parts):
    """Split the scenes into parts of even length, always on a scene boundary."""
    n = len(scenes); goal = sum(s["length"] for s in scenes) / parts; best = {(0, 0): (0, None)}
    for k in range(1, parts + 1):
        for j in range(k, n + 1):
            best[(k, j)] = min(((best[(k - 1, i)][0] + (sum(s["length"] for s in scenes[i:j]) - goal) ** 2, i) for i in range(k - 1, j) if (k - 1, i) in best), default=(1e18, None))
    cuts, j = [], n
    for k in range(parts, 0, -1):
        i = best[(k, j)][1]; cuts.append(scenes[i:j]); j = i
    return cuts[::-1]

def cmd_reels_plan(a):
    ep = P.Episode(a.episode); sc = P.load(ep.p("audio", "voice-timings.json"))["scenes"]; total = sum(s["length"] for s in sc)
    n = a.parts or max(1, round(total / 60))
    if not 1 <= n <= len(sc):
        P.die(f"--parts is 1 to {len(sc)}")
    rows = [{"part": i, "scenes": [g[0]["scene"], g[-1]["scene"]], "start": g[0]["start"], "end": round(g[-1]["start"] + g[-1]["length"], 3),
             "title": a.title or ep.m["title"], "label": f"Part {i}" if n > 1 else ""} for i, g in enumerate(group(sc, n), 1)]
    P.save(ep.p("final", "reels_plan.json"), {"parts": rows})
    for r in rows:
        print(f"  part {r['part']}  scenes {r['scenes'][0]}-{r['scenes'][1]}  {clock(r['start'])}-{clock(r['end'])}  {r['end'] - r['start']:.0f}s  \"{r['title']}\" {r['label']}")
    print("Wrote final/reels_plan.json. Titles may be changed there; then run cut-reels.")

def picture_python():
    """A Python that has Pillow, for drawing titles. Uses the free voice's environment so nothing else on the computer changes."""
    has = lambda p: os.path.exists(p) and not subprocess.run([p, "-c", "import PIL"], capture_output=True).returncode
    env = os.path.join(P.free_home(), "env"); py = P.free_python()
    if has(sys.executable):
        return sys.executable
    if not os.path.exists(py) and subprocess.run([sys.executable, "-m", "venv", env]).returncode:
        P.die("could not make a Python environment for the titles")
    if not has(py):
        print("installing Pillow for the titles", flush=True)
        if subprocess.run([py, "-m", "pip", "install", "-q", "--disable-pip-version-check", "pillow"]).returncode:
            P.die("could not install Pillow")
    return py

def cmd_cut_reels(a):
    """Cut the finished video into vertical 1080x1920 parts with a title. The 16:9 video is only read."""
    if not shutil.which("ffmpeg"):
        P.die(f"ffmpeg is not installed: {P.install_hint()}")
    ep = P.Episode(a.episode); plan = P.load(ep.p("final", "reels_plan.json"))["parts"]
    name = {"final": "Episode.mp4", "rough": "rough_cut.mp4"}[a.source]; src = ep.p("final", name)
    if a.source == "final":
        ep.require_open("reels")
    if not os.path.exists(src):
        P.die(f"final/{name} does not exist")
    total = P.load(ep.p("audio", "voice-timings.json"))["total"]
    if abs(P.probe(src) - total) > 0.7:
        P.die(f"{name} runs {P.probe(src):.1f}s but the voice plan is {total:.1f}s, so the cuts would miss. Correct start and end in final/reels_plan.json is not enough; cut this one in your editor")
    if a.source == "final" and export_problems(ep):
        P.die("the exported video has wrong colours. Run check-export, fix it and export again first")
    look = P.CFG["reels"]; layout = a.layout or ("wide" if a.source == "final" else "square")
    box = "1080:608" if layout == "wide" else "1080:1080"; y = 656 if layout == "wide" else 420
    shape = "scale=1080:608" if layout == "wide" else "crop=ih:ih,scale=1080:1080"
    os.makedirs(ep.p("final", "reels"), exist_ok=True); py = picture_python()
    for r in plan:
        if a.only and r["part"] != a.only:
            continue
        length = r["end"] - r["start"]; out = ep.p("final", "reels", f"Reel_{r['part']}.mp4")
        with tempfile.TemporaryDirectory() as tmp:
            png = os.path.join(tmp, "title.png")
            job = {"out": png, "title": r["title"], "label": r.get("label", ""), "colour": look["colour"], "bottom": y - 40, "top": 200, "fonts": look["fonts"]}
            t = subprocess.run([py, os.path.join(P.STUDIO, "reel_title.py")], input=json.dumps(job), capture_output=True, text=True)
            if t.returncode:
                P.die("the title could not be drawn: " + t.stderr.strip()[-300:])
            fc = (f"[0:v]split[a][b];[a]scale=270:480:force_original_aspect_ratio=increase,crop=270:480,boxblur=12:2,eq=brightness=-0.12,scale=1080:1920,setsar=1[bg];"
                  f"[b]{shape},setsar=1[fg];[bg][fg]overlay=0:{y}[c];[c][1:v]overlay=0:0,fade=t=out:st={length - 0.3:.3f}:d=0.3,scale=out_range=tv,format=yuv420p[v];"
                  f"[0:a]afade=t=in:d=0.1,afade=t=out:st={length - 0.8:.3f}:d=0.8[a]")
            P.run_ff(["-ss", f"{r['start']:.3f}", "-t", f"{length:.3f}", "-i", src, "-i", png, "-filter_complex", fc, "-map", "[v]", "-map", "[a]", "-r", "30",
                      "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-color_range", "tv", "-c:a", "aac", "-b:a", "160k", "-t", f"{length:.3f}", "-movflags", "+faststart", out])
        print(f"saved final/reels/Reel_{r['part']}.mp4  {P.probe(out):.0f}s", flush=True)


def register(add, ns):
    global P
    P = SimpleNamespace(**ns)
    E = (("episode",), {})
    add("subtitles", cmd_subtitles, E, help="subtitle files in the voiceover language and English, timed to the voice")
    add("check-export", cmd_check_export, E, (("--file",), {"default": "Episode.mp4"}), help="find shots whose colours broke in the export")
    five = {"type": int, "choices": [1, 2, 3, 4, 5]}
    add("topics", cmd_topics, (("action",), {"nargs": "?", "default": "list", "choices": ["list", "add", "set", "plan"]}), (("what",), {"nargs": "?"}),
        (("--hook",), five), (("--demand",), five), (("--sources",), five), (("--visuals",), five), (("--playlist",), {}), (("--why",), {}),
        (("--status",), {"choices": ["idea", "planned", "making", "done", "dropped"]}), (("--date",), {}), (("--count",), {"type": int, "default": 4}), help="ranked ideas and the posting calendar")
    add("retention", cmd_retention, E, (("--csv",), {}), (("--points",), {}), help="where viewers leave, scene by scene")
    add("reels-plan", cmd_reels_plan, E, (("--parts",), {"type": int}), (("--title",), {}), help="split the episode into Reels on scene boundaries")
    add("cut-reels", cmd_cut_reels, E, (("--only",), {"type": int}), (("--source",), {"choices": ["final", "rough"], "default": "final"}),
        (("--layout",), {"choices": ["wide", "square"]}), help="make the vertical parts with a title")
