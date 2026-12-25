#!/usr/bin/env python3
"""Episode Studio pipeline engine. Python 3.8+ standard library only. Works on macOS, Windows and Linux.

Keeps the state of every episode in episodes/<episode>/manifest.json, enforces the approval gates,
does the timing and cost arithmetic, and prepares generation requests for whatever voice and picture
tools the channel uses. It never spends credits itself, and it works with any AI agent (Claude, Codex,
Cursor, Gemini, Copilot ...) or with a person typing the commands.

First time:   python3 studio/pipeline.py setup
Every time:   python3 studio/pipeline.py status
All commands: python3 studio/pipeline.py -h
"""
import argparse, contextlib, copy, datetime, glob, json, math, os, re, shutil, subprocess, sys, tempfile
import urllib.request
from urllib.parse import urlparse

STUDIO = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(STUDIO)
EPISODES = os.path.join(ROOT, "episodes")
CFG_PATH = os.path.join(ROOT, "studio.json")
EXAMPLES = os.path.join(ROOT, "examples")
FPS = 30
BLOCKS = r"SCENE|VOICEOVER|ON-SCREEN TEXT|VISUAL|MUSIC|SFX"
PY = "python" if os.name == "nt" else "python3"
CMD = f"{PY} studio/pipeline.py"


def die(msg):
    sys.exit("STOP: " + msg)

def load(path, default=None):
    if not os.path.exists(path):
        if default is not None:
            return default
        die(f"{os.path.relpath(path, ROOT)} does not exist yet.")
    with open(path, encoding="utf-8") as f:
        try:
            return json.load(f)
        except json.JSONDecodeError as e:
            die(f"{os.path.relpath(path, ROOT)} is not valid JSON: {e}")

def save(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, path)

def now():
    return datetime.datetime.now().astimezone().isoformat(timespec="seconds")

def install_hint(tool="ffmpeg"):
    if sys.platform == "darwin":
        return f"brew install {tool}"
    if os.name == "nt":
        return "winget install Gyan.FFmpeg"
    return f"sudo apt install {tool}"


# ---------- configuration ----------
DEFAULTS = {
    "channel": {"name": "My Channel", "tagline": "", "niche": "", "owner": "the owner", "audience": "",
                "tone": "", "voice_language": "en", "text_language": "en", "platforms": ["youtube"]},
    "brand": {"art_style": "", "on_screen_text": "", "thumbnail": {}},
    "content_rules": [],
    "visual_rules": [],
    "visual_mode": "clips",
    "stages": {"disabled": []},
    "voice": {"provider": "manual", "tool": "", "website": "", "voice_name": "", "voice_id": "", "model_id": "",
              "generations_count": 1, "monthly_characters": 0, "spell_out_numbers": False},
    "image": {"provider": "manual", "tool": "", "website": "", "model": "", "width": 1344, "height": 768,
              "style_id": "", "style_name": "", "prompt_prefix": "",
              "prompt_suffix": "Full-frame 16:9 picture, no text, no letters, no logos.",
              "cost_quoted": 0, "cost_expected": 0},
    "clip": {"provider": "manual", "tool": "", "website": "", "model": "", "width": 1344, "height": 768,
             "min_seconds": 5, "max_seconds": 10, "cost_per_second": 0, "prompt_suffix": "Keep the same style. No text.",
             "camera_styles": {"Static": "", "Dolly In": "", "Dolly Out": "", "Pan Left": "", "Pan Right": "", "Tilt Up": ""}},
    "editor": {"provider": "ffmpeg"},
    "thumbnail": {"provider": "manual", "width": 1280, "height": 720},
    "sound": {"licences": ["Pixabay Content License", "YouTube Audio Library", "CC0", "Supplied by owner"],
              "sites": ["pixabay.com", "studio.youtube.com", "freesound.org"]},
    "batch_size": 6,
    "default_shot_seconds": 6,
    "auto_remakes_per_episode": 20,
    "download_hosts": [],
}
PROVIDERS = {"voice": ("elevenlabs", "manual", "other"), "image": ("leonardo", "manual", "other"),
             "clip": ("leonardo", "manual", "other"), "editor": ("ffmpeg", "instagram-edits", "manual"),
             "thumbnail": ("canva", "manual", "other")}
LEGACY = {"image": {"credits_quoted": "cost_quoted", "credits_seen": "cost_expected"},
          "clip": {"credits_per_second": "cost_per_second"}}

def merge(base, over):
    out = copy.deepcopy(base)
    for k, v in (over or {}).items():
        out[k] = merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out

def read_config():
    """studio.json merged over the defaults. An older studio/config.json still works."""
    raw = load(CFG_PATH, {})
    if not raw and os.path.exists(os.path.join(STUDIO, "config.json")):
        raw = load(os.path.join(STUDIO, "config.json"))
    for sec, names in LEGACY.items():
        for old, new in names.items():
            if old in raw.get(sec, {}) and new not in raw[sec]:
                raw[sec][new] = raw[sec][old]
    if raw.get("voice", {}).get("service", "").lower().startswith("elevenlabs") and "provider" not in raw["voice"]:
        raw["voice"]["provider"] = "elevenlabs"
    cfg = merge(DEFAULTS, raw)
    cfg["_exists"] = bool(raw)
    return cfg

CFG = read_config()
STEPS = load(os.path.join(STUDIO, "stages.json"))["steps"]
BY_ID = {s["id"]: s for s in STEPS}
OWNER = CFG["channel"].get("owner") or "the owner"
OWNER_UP = OWNER.upper()
STILLS = CFG.get("visual_mode") == "stills"

def disabled():
    off = set(CFG["stages"].get("disabled", []))
    if STILLS:
        off.add("clips")
    return off

DISABLED = disabled()

def need_config():
    if not CFG["_exists"]:
        die(f"this studio is not set up yet. Run: {CMD} setup")

def is_ai(shot):
    return shot.get("source") in ("ai", "leonardo")


class Episode:
    def __init__(self, name):
        if name != os.path.basename(name) or name in (".", ".."):
            die("give the episode folder name only")
        self.name, self.dir = name, os.path.join(EPISODES, name)
        self.mpath = os.path.join(self.dir, "manifest.json")
        if not os.path.exists(self.mpath):
            have = ", ".join(episode_names()) or "none"
            die(f"no episode called {name}. Existing: {have}")
        self.m = load(self.mpath)

    def p(self, *parts):
        return os.path.join(self.dir, *parts)

    def save(self):
        save(self.mpath, self.m)

    def state(self, sid):
        if sid in DISABLED:
            return {"status": "skipped"}
        return self.m["steps"].setdefault(sid, {"status": "not_started"})

    def blockers(self, sid):
        return [n for n in BY_ID[sid]["needs"] if n in BY_ID and self.state(n)["status"] not in ("approved", "skipped")]

    def require_open(self, sid):
        if sid in DISABLED:
            die(f"'{sid}' is turned off for this channel (studio.json).")
        b = self.blockers(sid)
        if b:
            die(f"'{sid}' is locked. {OWNER} has not approved: {', '.join(b)}")

    def files(self, sid):
        return [w.replace("{lang}", self.m["language"]) for w in BY_ID[sid]["writes"]]

    def gens(self):
        return load(self.p("generations.json"), {"items": {}})

    def shots(self):
        return load(self.p("03-shot-list.json"))


def episode_names():
    if not os.path.isdir(EPISODES):
        return []
    return sorted(d for d in os.listdir(EPISODES) if os.path.exists(os.path.join(EPISODES, d, "manifest.json")))

def step(sid):
    if sid not in BY_ID:
        die(f"unknown step '{sid}'. Steps: {', '.join(BY_ID)}")
    return BY_ID[sid]


# ---------- setup and configuration ----------
def presets():
    return sorted(os.path.basename(p)[:-5] for p in glob.glob(os.path.join(glob.escape(EXAMPLES), "*.json")))

def ask(q, default="", choices=None):
    hint = f" [{default}]" if default else ""
    if choices:
        hint = f" ({'/'.join(choices)})" + hint
    while True:
        try:
            v = input(f"{q}{hint}: ").strip()
        except EOFError:
            v = ""
        v = v or default
        if not choices or v in choices:
            return v
        print("  Please type one of:", ", ".join(choices))

def yes(q, default=True):
    return ask(q, "y" if default else "n", ["y", "n"]) == "y"

def cmd_setup(a):
    """Write studio.json, from a preset and a few plain questions."""
    if os.path.exists(CFG_PATH) and not a.force:
        die(f"studio.json already exists. Change single values with: {CMD} config set <key> <value>  (or rerun setup --force)")
    names = presets()
    if a.preset:
        if a.preset not in names:
            die(f"no preset '{a.preset}'. Presets: {', '.join(names)}")
        cfg = load(os.path.join(EXAMPLES, a.preset + ".json"))
        if a.yes:
            save(CFG_PATH, cfg)
            print(f"Wrote studio.json from the '{a.preset}' preset. Change anything with: {CMD} config set <key> <value>")
            return
    else:
        print("Welcome. A few questions set up your studio. Press Enter to keep the suggestion in [brackets].\n")
        print("Starting points:", ", ".join(f"{i + 1}) {n}" for i, n in enumerate(names)) or "none")
        pick = ask("Pick a starting point by number, or press Enter for a blank one", "")
        cfg = load(os.path.join(EXAMPLES, names[int(pick) - 1] + ".json")) if pick.isdigit() and 0 < int(pick) <= len(names) else {}
    cfg = merge(DEFAULTS, cfg)
    ch = cfg["channel"]
    ch["name"] = ask("Channel name", ch["name"])
    ch["owner"] = ask("Your first name (the person who approves every step)", ch["owner"] if ch["owner"] != "the owner" else "")
    ch["niche"] = ask("What is the channel about?", ch["niche"])
    ch["audience"] = ask("Who watches it?", ch["audience"])
    ch["tone"] = ask("Storytelling tone", ch["tone"] or "warm, simple, curious")
    ch["voice_language"] = ask("Voiceover language, two letters (en, hi, es, ...)", ch["voice_language"])
    ch["text_language"] = ask("On-screen text language, two letters", ch["text_language"])
    cfg["voice"]["spell_out_numbers"] = ch["voice_language"] != "en" and yes("Should the script write numbers as words (helps many voices)?", ch["voice_language"] == "hi")
    cfg["voice"]["provider"] = ask("Voice tool: elevenlabs, or manual (you make audio yourself on any website)", cfg["voice"]["provider"], ["elevenlabs", "manual", "other"])
    if cfg["voice"]["provider"] == "elevenlabs":
        cfg["voice"]["voice_name"] = ask("ElevenLabs voice name", cfg["voice"]["voice_name"])
        cfg["voice"]["voice_id"] = ask("ElevenLabs voice ID (leave empty and your AI agent will look it up)", cfg["voice"]["voice_id"])
        n = ask("Characters per month on your plan", str(cfg["voice"]["monthly_characters"] or 10000))
        cfg["voice"]["monthly_characters"] = int(n) if n.isdigit() else 10000
    pic = ask("Picture tool: leonardo, or manual (you make pictures yourself on any website)", cfg["image"]["provider"], ["leonardo", "manual", "other"])
    cfg["image"]["provider"] = cfg["clip"]["provider"] = pic
    cfg["brand"]["art_style"] = ask("Art style for every picture", cfg["brand"]["art_style"] or "Cinematic digital illustration, soft light")
    cfg["image"]["prompt_prefix"] = cfg["brand"]["art_style"].rstrip(".") + "."
    cfg["visual_mode"] = ask("Moving clips (costlier) or still pictures with a slow zoom (cheaper)?", cfg["visual_mode"], ["clips", "stills"])
    cfg["editor"]["provider"] = ask("Editing: ffmpeg (automatic), instagram-edits (Mac + Claude Code), or manual", cfg["editor"]["provider"], ["ffmpeg", "instagram-edits", "manual"])
    off = []
    for sid, q in (("sound", "music and sound effects"), ("thumbnail", "thumbnail"), ("seo", "YouTube title, description and tags"), ("reels", "short vertical clips (Reels/Shorts)")):
        if not yes(f"Include the {q} step?", sid not in cfg["stages"]["disabled"]):
            off.append(sid)
    cfg["stages"]["disabled"] = off
    save(CFG_PATH, cfg)
    print(f"\nDone. Wrote studio.json.\nNext: open this folder in your AI app and say: Start a new episode about <your topic>.\n"
          f"Or check everything first with: {CMD} doctor")

def dig(cfg, key, create=False):
    parts = key.split(".")
    node = cfg
    for p in parts[:-1]:
        if p not in node:
            if not create:
                die(f"no setting '{key}'")
            node[p] = {}
        node = node[p]
    return node, parts[-1]

def cmd_config(a):
    if a.action == "show":
        cfg = dict(CFG); cfg.pop("_exists", None)
        if a.key:
            node, last = dig(cfg, a.key)
            if last not in node:
                die(f"no setting '{a.key}'")
            print(json.dumps(node[last], indent=2, ensure_ascii=False))
        else:
            print(json.dumps(cfg, indent=2, ensure_ascii=False))
        return
    need_config()
    if not a.key or a.value is None:
        die(f"usage: {CMD} config set <key> <value>, for example: config set channel.name \"Money Made Simple\"")
    raw = load(CFG_PATH)
    node, last = dig(raw, a.key, create=True)
    try:
        val = json.loads(a.value)
    except json.JSONDecodeError:
        val = a.value
    root = a.key.split(".")[0]
    if root in PROVIDERS and last == "provider" and val not in PROVIDERS[root]:
        die(f"{a.key} must be one of: {', '.join(PROVIDERS[root])}")
    if a.key == "stages.disabled":
        bad = [s for s in (val if isinstance(val, list) else [val]) if not BY_ID.get(s, {}).get("optional")]
        if bad:
            die(f"these steps cannot be turned off: {', '.join(bad)}. Optional: {', '.join(s['id'] for s in STEPS if s.get('optional'))}")
    node[last] = val
    save(CFG_PATH, raw)
    print(f"{a.key} = {json.dumps(val, ensure_ascii=False)}")


# ---------- state and gates ----------
def cmd_new(a):
    need_config()
    if not re.fullmatch(r"[A-Za-z0-9_-]+", a.name):
        die("use letters, digits, _ and - in the folder name, e.g. Episode_01_How_Tea_Came_To_India")
    lang = a.lang or CFG["channel"]["voice_language"]
    if not re.fullmatch(r"[a-z]{2}", lang):
        die("--lang is a two-letter code such as en, hi or es")
    d = os.path.join(EPISODES, a.name)
    if os.path.exists(d):
        die(f"{a.name} already exists")
    for sub in ("audio", "images", "clips", "final"):
        os.makedirs(os.path.join(d, sub))
    save(os.path.join(d, "manifest.json"), {
        "episode": a.name, "title": a.title, "playlist": a.playlist, "language": lang,
        "created": now(), "choices": {}, "open_issues": [],
        "steps": {s["id"]: {"status": "not_started"} for s in STEPS}})
    print(f"Created episodes/{a.name}")
    show(Episode(a.name))

def show(ep):
    print(f"\n{ep.name}: {ep.m['title']}  (voiceover: {ep.m['language']}, pictures: {'stills' if STILLS else 'clips'})")
    last = None
    for s in STEPS:
        st = ep.state(s["id"])["status"]
        locked = st == "not_started" and ep.blockers(s["id"])
        tag = f"{s['stage']}." if s["stage"] != last else "  "
        last = s["stage"]
        label = "turned off" if st == "skipped" else ("locked" if locked else st.replace("_", " "))
        who = ep.state(s["id"]).get("claimed_by")
        print(f"  {tag:3}{s['id']:13}{label:22}{s['title']}" + (f"  [{who}]" if who and st not in ("approved", "skipped") else ""))
    waiting = [s for s in STEPS if ep.state(s["id"])["status"] == "waiting_approval"]
    ready = [s for s in STEPS if ep.state(s["id"])["status"] in ("not_started", "in_progress", "changes_requested", "stale")
             and not ep.blockers(s["id"])]
    for s in waiting:
        print(f"\nWAITING FOR {OWNER_UP}: {s['id']} - {s['approve']}")
    for s in ready:
        note = ep.state(s["id"]).get("note")
        print(f"\nCAN RUN: {s['id']} with skill {s['skill'] or '(manual)'}" + (f"  | asked for: {note}" if note else ""))
    sp = spend(ep)
    cap = ep.m.get("credit_cap")
    print(f"\nPicture credits recorded: {sp['visual']}" + (f" of {cap} approved" if cap else "") +
          f" | voice characters recorded: {sp['voice']}")
    for i in ep.m.get("open_issues", []):
        print("OPEN ISSUE:", i)

def spend(ep):
    out = {"visual": 0, "voice": 0}
    for it in ep.gens()["items"].values():
        for t in it.get("attempts", []):
            out["voice" if it["kind"] == "voice" else "visual"] += t.get("cost") or 0
    return out

def cmd_status(a):
    need_config()
    names = [a.episode] if a.episode else episode_names()
    if not names:
        print(f"No episodes yet. Start one with: {CMD} new Episode_01_Name --title \"...\"")
    for n in names:
        show(Episode(n))

CLAIM_HOURS = 3

def claim(ep, sid, agent, force=False):
    st = ep.state(sid)
    who, when = st.get("claimed_by"), st.get("claimed_at")
    if who and who != agent and not force:
        age = (datetime.datetime.now().astimezone() - datetime.datetime.fromisoformat(when)).total_seconds() / 3600 if when else 99
        if age < CLAIM_HOURS:
            die(f"'{sid}' is being worked on by {who} (since {when[11:16]}). Pick another step, or add --force if that agent stopped")
    st.update(claimed_by=agent, claimed_at=now())

def cmd_claim(a):
    ep = Episode(a.episode); step(a.step); ep.require_open(a.step)
    claim(ep, a.step, a.agent, a.force); ep.save(); print(f"{a.step} claimed by {a.agent}")

def cmd_release(a):
    ep = Episode(a.episode); step(a.step)
    st = ep.state(a.step); st.pop("claimed_by", None); st.pop("claimed_at", None); ep.save(); print(f"{a.step} released")

def ready_steps():
    out = []
    for n in episode_names():
        ep = Episode(n)
        for s in STEPS:
            st = ep.state(s["id"])
            if st["status"] in ("not_started", "in_progress", "changes_requested", "stale") and not ep.blockers(s["id"]):
                out.append({"episode": n, "step": s["id"], "skill": s["skill"], "role": s.get("role", "producer"),
                            "spends": s.get("spends", ""), "worker_ok": bool(s["skill"]) and not s.get("spends"),
                            "claimed_by": st.get("claimed_by", ""), "note": st.get("note", "")})
    return out

def cmd_ready(a):
    """Every step that can run now, across all episodes, for a producer handing work to several agents."""
    need_config()
    items = [r for r in ready_steps() if not a.free or not r["claimed_by"]]
    waiting = [{"episode": n, "step": s["id"], "approve": s["approve"]} for n in episode_names()
               for s in STEPS if Episode(n).state(s["id"])["status"] == "waiting_approval"]
    print(json.dumps({"can_run": items, "waiting_for_owner": waiting,
                      "rule": "Workers take only worker_ok steps. Steps that spend stay with the producer, after the owner has seen the cost."},
                     indent=2, ensure_ascii=False))

def cmd_start(a):
    ep = Episode(a.episode); s = step(a.step); ep.require_open(a.step)
    st = ep.state(a.step)
    if st["status"] == "approved":
        die(f"'{a.step}' is already approved. Use reopen if it has to change.")
    claim(ep, a.step, a.agent or "producer", a.force)
    st.update(status="in_progress", started=now()); ep.save()
    print(f"Started {a.step}. Skill: {s['skill'] or 'manual'}. Must write: {', '.join(ep.files(a.step))}")

def cmd_submit(a):
    ep = Episode(a.episode); s = step(a.step); ep.require_open(a.step)
    if ep.state(a.step)["status"] == "approved":
        die(f"'{a.step}' is already approved.")
    missing = [w for w in ep.files(a.step) if not any(os.path.getsize(f) for f in glob.glob(os.path.join(glob.escape(ep.dir), w)))]
    problems = [f"missing or empty: {m}" for m in missing]
    if not missing and a.step in CHECKS:
        problems += CHECKS[a.step](ep)
        if a.step in REVIEWS:
            problems += review_problems(ep, a.step)
    if problems:
        die("not ready for approval:\n  - " + "\n  - ".join(problems))
    ep.state(a.step).update(status="waiting_approval", submitted=now()); ep.save()
    print(f"{a.step} is waiting for {OWNER}. They decide: {s['approve']}")
    if a.step in REVIEWS:
        print_asks(ep, a.step)

def cmd_approve(a):
    ep = Episode(a.episode); step(a.step)
    st = ep.state(a.step)
    if st["status"] != "waiting_approval":
        die(f"'{a.step}' is '{st['status']}', not waiting for approval. Submit it first.")
    if not a.said.strip():
        die(f"--said needs {OWNER}'s own words")
    if a.step == "shots":
        ep.m["credit_cap"] = plan_cost(ep.shots()["shots"])["quoted"]
    st.update(status="approved", approved=now(), said=a.said)
    for k in ("note", "claimed_by", "claimed_at"):
        st.pop(k, None)
    ep.save()
    print(f"Approved: {a.step}")
    show(ep)

def cmd_reject(a):
    ep = Episode(a.episode); step(a.step)
    ep.state(a.step).update(status="changes_requested", note=a.why); mark_stale(ep, a.step); ep.save()
    print(f"{a.step} goes back for changes: {a.why}")

def cmd_reopen(a):
    ep = Episode(a.episode); step(a.step)
    hit = mark_stale(ep, a.step)
    ep.state(a.step).update(status="changes_requested", note=a.why); ep.save()
    print(f"Reopened {a.step}. These need redoing or re-approving: {', '.join(hit) or 'none'}")

def mark_stale(ep, sid):
    hit, frontier = [], {sid}
    for s in STEPS:
        if frontier & set(s["needs"]):
            frontier.add(s["id"])
            if s["id"] not in DISABLED and ep.state(s["id"])["status"] != "not_started":
                ep.state(s["id"])["status"] = "stale"; hit.append(s["id"])
    return hit

def log_decision(ep, doubt, choice, why):
    path, clean = ep.p("decisions.md"), lambda s: " ".join(s.split()).replace("|", "/")
    new = not os.path.exists(path)
    with open(path, "a", encoding="utf-8") as f:
        if new:
            f.write("# Small decisions made without asking\n\n| When | Doubt | Choice | Why |\n|---|---|---|---|\n")
        f.write(f"| {now()[:16].replace('T', ' ')} | {clean(doubt)} | {clean(choice)} | {clean(why)} |\n")

def cmd_decide(a):
    log_decision(Episode(a.episode), a.doubt, a.choice, a.why); print("Logged")

def cmd_issue(a):
    ep = Episode(a.episode)
    if a.close:
        ep.m["open_issues"] = [i for i in ep.m["open_issues"] if a.text not in i]
    else:
        ep.m["open_issues"].append(a.text)
    ep.save(); print("\n".join(ep.m["open_issues"]) or "No open issues")


# ---------- stage 2: script to voice ----------
def parse_script(ep):
    path = ep.p(f"02-script-{ep.m['language']}.md")
    if not os.path.exists(path):
        die(f"{os.path.basename(path)} does not exist yet.")
    text = open(path, encoding="utf-8").read()
    scenes, cur, mode = [], None, None
    for line in text.splitlines():
        line = line.strip().lstrip("#").strip().strip("*").strip()
        m = re.match(rf"\[({BLOCKS})(?:\s+(\d+))?\]\**:?\s*(.*)$", line, re.I)
        if m:
            mode, rest = m.group(1).upper(), m.group(3).strip()
            if mode == "SCENE":
                cur = {"scene": int(m.group(2) or 0), "title": rest.strip("-: "), "text": "", "on_screen": [], "gap_after": 0.0}
                scenes.append(cur); mode = None
                continue
            line = rest
        if not cur or not line or line == "---":
            continue
        if mode == "VOICEOVER":
            cur["text"] += (" " if cur["text"] else "") + line
        elif mode == "ON-SCREEN TEXT":
            cur["on_screen"].append(line)
    for s in scenes:
        t = s["text"]
        for g in re.findall(r"\[SILENCE\s+([\d.]+)\]", t, re.I):
            s["gap_after"] += float(g)
        s["silence_misplaced"] = bool(re.search(r"\[SILENCE\s+[\d.]+\]\s*\S", t, re.I))
        t = re.sub(r"\[SILENCE\s+[\d.]+\]", "", t, flags=re.I)
        t = re.sub(r"\[PAUSE\]", "[pause]", t, flags=re.I)
        t = re.sub(r"\[BUILD SLOWLY\]", "[slowly]", t, flags=re.I)
        t = re.sub(r"\[DRAMATIC DROP\]", "", t, flags=re.I)
        s["text"] = re.sub(r"\s+", " ", t).strip()
        s["characters"] = len(s["text"])
    return scenes

def script_problems(ep, scenes=None):
    scenes = parse_script(ep) if scenes is None else scenes
    out = []
    if not scenes:
        return ["no [SCENE n] markers found"]
    if [s["scene"] for s in scenes] != list(range(1, len(scenes) + 1)):
        out.append("scene numbers must run 1, 2, 3 ... without gaps")
    for s in scenes:
        if not s["text"]:
            out.append(f"scene {s['scene']} has no [VOICEOVER] text")
        if s["silence_misplaced"]:
            out.append(f"scene {s['scene']}: [SILENCE n] must be the last thing in the scene, so the reveal opens the next one")
        if CFG["voice"].get("spell_out_numbers") and re.search(r"\d", s["text"]):
            out.append(f"scene {s['scene']}: write numbers and years as words, or the voice misreads them")
    return out

def fact_problems(ep):
    """The script must be checked by the fact-checker, a different agent from the writer."""
    path = ep.p("reviews", "facts.json")
    r = load(path, {})
    if not r.get("claims"):
        return ["no fact check yet. Run the fact-checker agent on the script (it writes reviews/facts.json)"]
    out, when = [], os.path.getmtime(path)
    for f in {"02-script-en.md", f"02-script-{ep.m['language']}.md"}:
        if os.path.exists(ep.p(f)) and os.path.getmtime(ep.p(f)) > when + 1:
            out.append(f"{f} changed after the fact check. Have the changed lines checked again")
    for c in r["claims"]:
        v = c.get("verdict")
        if v not in ("pass", "soften", "drop", "fix", "accepted"):
            out.append(f"claim {c.get('id', '?')} has no verdict")
        elif v in ("fix", "soften", "drop") and not c.get("done"):
            out.append(f"claim {c.get('id', '?')}: {v} not done yet: {c.get('note', '')}")
    return out

def cmd_voice_plan(a):
    ep = Episode(a.episode); scenes = parse_script(ep)
    problems = script_problems(ep, scenes)
    total = sum(s["characters"] for s in scenes)
    for s in scenes:
        print(f"  scene {s['scene']:>2}  {s['characters']:>5} characters  {s['title']}")
    print(f"  total     {total:>5} characters")
    if a.remaining is not None:
        done = sum(s["characters"] for s in scenes if f"voice:{s['scene']:02d}" in ep.gens()["items"])
        need = total - done
        print(f"  still to make {need}, the voice tool has {a.remaining}: " + ("fits" if need <= a.remaining else f"SHORT BY {need - a.remaining}"))
    if problems:
        die("fix the script first:\n  - " + "\n  - ".join(problems))
    for s in scenes:
        s.pop("silence_misplaced")
        s["file"] = f"audio/Voice_{s['scene']:02d}.mp3"
    voice = {k: v for k, v in CFG["voice"].items() if k not in ("monthly_characters",)}
    save(ep.p("audio", "voice-input.json"), {"voice": voice, "characters": total, "scenes": scenes})
    print("Wrote audio/voice-input.json")

def probe(path):
    if shutil.which("ffprobe"):
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path], capture_output=True, text=True)
        try:
            return float(r.stdout.strip())
        except ValueError:
            die(f"{os.path.basename(path)} is not a readable media file")
    if shutil.which("afinfo"):
        m = re.search(r"estimated duration:\s*([\d.]+)", subprocess.run(["afinfo", path], capture_output=True, text=True).stdout)
        if m:
            return float(m.group(1))
    die(f"cannot measure media length. Install ffmpeg: {install_hint()}")

def cmd_timings(a):
    ep = Episode(a.episode); vi = load(ep.p("audio", "voice-input.json"))
    t, rows = 0.0, []
    for s in vi["scenes"]:
        f = ep.p(s["file"])
        if not os.path.exists(f):
            die(f"{s['file']} is missing")
        d = probe(f)
        rows.append({"scene": s["scene"], "file": s["file"], "start": round(t, 3), "audio": round(d, 3),
                     "gap_after": s["gap_after"], "length": round(d + s["gap_after"], 3)})
        t = rows[-1]["start"] + rows[-1]["length"]
    save(ep.p("audio", "voice-timings.json"), {"total": round(t, 3), "scenes": rows})
    for r in rows:
        print(f"  scene {r['scene']:>2}  starts {r['start']:>7.1f}s  runs {r['length']:>5.1f}s" + (f"  (includes {r['gap_after']:g}s silence)" if r["gap_after"] else ""))
    print(f"  total {int(t // 60)}:{t % 60:04.1f}")


# ---------- stage 3: shots ----------
def letters(i):
    return chr(65 + i) if i < 26 else letters(i // 26 - 1) + letters(i % 26)

def build_shots(timings, seconds):
    """Cut every scene into shots that cover all of its audio. Clip tools sell whole seconds, so each scene's
    clips add up to its audio rounded up to the next second, and only the last one is trimmed. In stills mode
    the same cuts are used, but no clip is made."""
    c, shots = CFG["clip"], []
    first_camera = next(iter(c["camera_styles"]), "Static")
    for sc in timings["scenes"]:
        total = max(math.ceil(sc["length"] - 1e-6), c["min_seconds"])
        n = min(math.ceil(total / seconds - 1e-9), total // c["min_seconds"])
        n = max(n, math.ceil(total / c["max_seconds"]), 1)
        pos = 0
        for i in range(n):
            clip = total // n + (1 if i < total % n else 0)
            length = clip if i < n - 1 else sc["length"] - pos
            shots.append({"id": f"{sc['scene']}{letters(i)}", "scene": sc["scene"], "start": round(sc["start"] + pos, 3),
                          "length": round(length, 3), "clip_seconds": 0 if STILLS else clip, "source": "ai",
                          "camera": first_camera, "prompt": "", "clip_prompt": "", "on_screen_text": ""})
            pos += clip
    return shots

def plan_cost(shots):
    ai = [s for s in shots if is_ai(s)]
    secs = sum(s["clip_seconds"] for s in ai)
    clips = secs * CFG["clip"]["cost_per_second"]
    return {"shots": len(shots), "images": len(ai), "clips": sum(1 for s in ai if s["clip_seconds"]), "clip_seconds": secs,
            "expected": clips + len(ai) * CFG["image"]["cost_expected"], "quoted": clips + len(ai) * CFG["image"]["cost_quoted"]}

def cmd_compare(a):
    ep = Episode(a.episode); t = load(ep.p("audio", "voice-timings.json"))
    print(f"  audio is {t['total']:.1f} s. Pictures always cover all of it.")
    print(f"  {'shot length':14}{'shots':>6}{'clip seconds':>14}{'credits':>9}")
    for sec in (6, 8, 10):
        c = plan_cost(build_shots(t, sec))
        print(f"  {'about ' + str(sec) + ' s':14}{c['shots']:>6}{c['clip_seconds']:>14}{c['expected']:>9}")
    print(f"  Credits use cost_expected per image ({CFG['image']['cost_expected']}) and cost_per_second per clip second "
          f"({CFG['clip']['cost_per_second']}) from studio.json. The quoted cap uses cost_quoted ({CFG['image']['cost_quoted']}).")

def cmd_plan_shots(a):
    ep = Episode(a.episode); ep.require_open("shots")
    if ep.state("shots")["status"] == "approved":
        die("the shot plan is approved. Reopen 'shots' first.")
    t = load(ep.p("audio", "voice-timings.json"))
    shots = build_shots(t, a.seconds)
    if a.keep:
        old = {s["id"]: s for s in ep.shots()["shots"]}
        for s in shots:
            for k in ("source", "camera", "prompt", "clip_prompt", "on_screen_text"):
                if s["id"] in old:
                    s[k] = old[s["id"]].get(k, s[k])
    elif os.path.exists(ep.p("03-shot-list.json")) and any(s["prompt"] for s in ep.shots()["shots"]) and not a.fresh:
        die("a shot list with prompts already exists. Use --keep to retime it or --fresh to replace it.")
    save(ep.p("03-shot-list.json"), {"shot_seconds": a.seconds, "visual_mode": "stills" if STILLS else "clips", "shots": shots})
    ep.m["choices"].update(shot_seconds=a.seconds); ep.save()
    print("Wrote 03-shot-list.json:", json.dumps(plan_cost(shots)))

def shot_problems(ep):
    t, shots, out = load(ep.p("audio", "voice-timings.json")), ep.shots()["shots"], []
    ids = [s["id"] for s in shots]
    if len(ids) != len(set(ids)):
        out.append("shot IDs repeat")
    for sc in t["scenes"]:
        mine = [s for s in shots if s["scene"] == sc["scene"]]
        if abs(sum(s["length"] for s in mine) - sc["length"]) > 0.05:
            out.append(f"scene {sc['scene']}: shots add up to {sum(s['length'] for s in mine):.2f}s but the audio needs {sc['length']:.2f}s")
    pos = 0.0
    c = CFG["clip"]
    for s in shots:
        if abs(s["start"] - pos) > 0.05:
            out.append(f"shot {s['id']} starts at {s['start']}s, expected {pos:.2f}s")
        pos = s["start"] + s["length"]
        if s["source"] not in ("ai", "leonardo", "manual"):
            out.append(f"shot {s['id']}: source must be ai or manual")
        if not s["prompt"].strip() and is_ai(s):
            out.append(f"shot {s['id']} has no prompt")
        if STILLS:
            continue
        if s["clip_seconds"] < s["length"] - 0.001:
            out.append(f"shot {s['id']}: its {s['clip_seconds']}s clip does not cover {s['length']}s of audio. Every second of audio needs a clip")
        if s["clip_seconds"]:
            if s["clip_seconds"] != int(s["clip_seconds"]) or not c["min_seconds"] <= s["clip_seconds"] <= c["max_seconds"]:
                out.append(f"shot {s['id']}: clip_seconds must be a whole number from {c['min_seconds']} to {c['max_seconds']}")
            if not s["clip_prompt"].strip() and is_ai(s):
                out.append(f"shot {s['id']} has a clip but no clip_prompt")
            if s["camera"] not in c["camera_styles"]:
                out.append(f"shot {s['id']}: unknown camera '{s['camera']}'. Choose from: {', '.join(c['camera_styles'])}")
    return out


# ---------- stages 2 and 4: generation requests and bookkeeping ----------
def key_of(kind, sid):
    return f"{kind}:{int(sid):02d}" if kind == "voice" else f"{kind}:{sid}"

def join_prompt(text, c):
    text = text.strip()
    joined = f"{text}{'' if text[-1:] in '.!?' else '.'} {c['prompt_suffix']}".strip()
    return f"{c['prompt_prefix']} {joined}" if c.get("prompt_prefix") else joined

def dest(kind, sid):
    return {"voice": f"audio/Voice_{sid}.mp3", "image": f"images/Scene_{sid}.jpg", "clip": f"clips/Clip_{sid}.mp4"}[kind]

def tool_name(c, default):
    if c["provider"] in ("manual", "other"):
        return c.get("tool") or ("by hand on " + c["website"] if c.get("website") else "by hand, any tool you like")
    return c.get("tool") or default

def voice_request(s):
    v = CFG["voice"]
    if v["provider"] == "elevenlabs":
        return tool_name(v, "creative_generate_speech"), {"prompt": s["text"], "voice_id": v["voice_id"], "model_id": v["model_id"],
                                                           "generations_count": v["generations_count"]}
    return tool_name(v, ""), {"text": s["text"], "voice": v["voice_name"] or v["voice_id"], "model": v["model_id"],
                              "language": CFG["channel"]["voice_language"], "takes": v["generations_count"]}

def image_request(s):
    c = CFG["image"]
    prompt = join_prompt(s["prompt"], c)
    if c["provider"] == "leonardo":
        params = {"prompt": prompt, "width": c["width"], "height": c["height"], "quantity": 1}
        if c.get("style_id"):
            params["style_ids"] = [c["style_id"]]
        return tool_name(c, "Leonardo generate"), {"model": c["model"] or "auto-preset", "parameters": params}
    return tool_name(c, ""), {"prompt": prompt, "width": c["width"], "height": c["height"], "count": 1, "model": c["model"]}

def clip_request(ep, s, items):
    c = CFG["clip"]
    prompt = join_prompt(s["clip_prompt"], c)
    if c["provider"] == "leonardo":
        img = items.get(key_of("image", s["id"]), {})
        if not img.get("asset_id"):
            die(f"clip {s['id']} needs the asset ID of image {s['id']}. Record it with record ... --asset-id")
        params = {"prompt": prompt, "width": c["width"], "height": c["height"], "quantity": 1, "duration": int(s["clip_seconds"]),
                  "guidances": {"start_frame": [{"image": {"id": img["asset_id"], "type": "GENERATED"}}]}}
        cam = c["camera_styles"].get(s["camera"])
        if cam:
            params["style_ids"] = [cam]
        return tool_name(c, "Leonardo generate"), {"model": c["model"] or "auto-preset-video", "parameters": params}
    if not os.path.exists(ep.p(dest("image", s["id"]))):
        die(f"clip {s['id']} needs its start picture {dest('image', s['id'])}")
    return tool_name(c, ""), {"prompt": prompt, "start_image": dest("image", s["id"]), "seconds": int(s["clip_seconds"]),
                              "camera": s["camera"], "width": c["width"], "height": c["height"], "model": c["model"]}

def cmd_next_batch(a):
    ep = Episode(a.episode)
    with gen_lock(ep):
        next_batch(ep, a)

def next_batch(ep, a):
    """Print the exact requests for the next batch. Refuses if the gate is closed or the approved budget is used up."""
    items = ep.gens()["items"]; kind = a.kind
    gate = {"voice": "voice_sample", "image": "images", "clip": "clips"}[kind]
    ep.require_open(gate)
    pending = [k for k, i in items.items() if i["status"] == "submitted"]
    if pending:
        die("wait for these first and record their result: " + ", ".join(pending))
    if a.retry and key_of(kind, a.retry) not in items:
        die(f"{a.retry} was never attempted")

    auto_done, tries = None, 0
    if a.auto:
        if kind != "image" or not a.retry:
            die("--auto is only for remaking one image: next-batch <episode> image --retry <ID> --auto \"<fault>\"")
        auto_done, tries = ep.m.setdefault("auto_remakes", {}), len(items[key_of(kind, a.retry)]["attempts"])
        if a.retry in auto_done and auto_done[a.retry] != tries:
            die(f"{a.retry} has had its automatic remake. Keep the better one and tell {OWNER} in the summary")
        if a.retry not in auto_done and len(auto_done) >= CFG["auto_remakes_per_episode"]:
            die(f"the automatic remakes for this episode are used up. Ask {OWNER}")

    def wanted(sid):
        it = items.get(key_of(kind, sid))
        return sid == a.retry if a.retry else it is None

    out = []
    if kind == "voice":
        sample_ok = ep.state("voice_sample")["status"] == "approved"
        for s in load(ep.p("audio", "voice-input.json"))["scenes"]:
            sid = f"{s['scene']:02d}"
            if wanted(sid) and (sample_ok or s["scene"] == 1):
                tool, req = voice_request(s)
                out.append({"id": sid, "cost": s["characters"], "tool": tool, "save_as": dest("voice", sid), "request": req})
        if not sample_ok:
            print(f"Only Scene 1 until {OWNER} approves the sample.", file=sys.stderr)
    else:
        for s in ep.shots()["shots"]:
            if not is_ai(s) or not wanted(s["id"]) or (kind == "clip" and not s["clip_seconds"]):
                continue
            if kind == "image":
                tool, req = image_request(s); cost = CFG["image"]["cost_quoted"]
            else:
                tool, req = clip_request(ep, s, items); cost = int(s["clip_seconds"]) * CFG["clip"]["cost_per_second"]
            out.append({"id": s["id"], "cost": cost, "tool": tool, "save_as": dest(kind, s["id"]), "request": req})
    batch = out[:CFG["batch_size"]]
    if kind != "voice" and batch:
        cap, used, need = ep.m.get("credit_cap", 0), spend(ep)["visual"], sum(b["cost"] for b in batch)
        if need and used + need > cap and not a.over_budget_ok:
            die(f"this batch ({need}) would take the episode to {used + need} credits; {OWNER} approved {cap}. "
                "Ask them, then add --over-budget-ok with their yes.")
    if a.auto and batch and a.retry not in auto_done:
        auto_done[a.retry] = tries; ep.save()
        log_decision(ep, f"Image {a.retry}: {a.auto}", "remade once", f"automatic remake {len(auto_done)} of {CFG['auto_remakes_per_episode']}")
    manual = CFG["voice" if kind == "voice" else kind]["provider"] in ("manual", "other")
    print(json.dumps({"kind": kind, "provider": CFG["voice" if kind == "voice" else kind]["provider"],
                      "how": ("Make each item with your own tool, save the file exactly at save_as, then record it as complete."
                              if manual else "Send each request to the tool unchanged, then record it."),
                      "left_after_this_batch": len(out) - len(batch), "batch_cost": sum(b["cost"] for b in batch), "batch": batch},
                     indent=2, ensure_ascii=False))

@contextlib.contextmanager
def file_lock(path):
    """Exclusive lock on a small lock file, so several agents can work on one studio at the same time."""
    try:
        import fcntl
    except ImportError:
        fcntl = None
    with open(path, "a+") as f:
        if fcntl:
            fcntl.flock(f, fcntl.LOCK_EX)
            yield
            return
        import msvcrt, time  # Windows
        f.seek(0)
        for _ in range(600):
            try:
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                break
            except OSError:
                time.sleep(0.1)
        else:
            die("another agent has held this episode for a minute. Try again shortly")
        try:
            yield
        finally:
            f.seek(0); msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)

def gen_lock(ep):
    """One writer at a time for generations.json, so a download cannot wipe a new record."""
    return file_lock(ep.p(".generations.lock"))

def cmd_record(a):
    ep = Episode(a.episode)
    with gen_lock(ep):
        record(ep, a)

def record(ep, a):
    g = ep.gens(); k = key_of(a.kind, a.id); sid = k.split(":")[1]
    it = g["items"].setdefault(k, {"kind": a.kind, "id": sid, "attempts": []})
    if a.status == "submitted":
        if not a.generation_id:
            die("a submitted item needs --generation-id (any ID or name the tool gave; for manual work use 'manual')")
        if it.get("status") == "submitted":
            die(f"{k} already has a generation running")
        it["attempts"].append({"generation_id": a.generation_id, "cost": a.cost, "at": now()})
        for f in ("asset_id", "url", "downloaded"):
            it.pop(f, None)
    elif not it["attempts"]:
        if a.status == "complete" and os.path.exists(ep.p(dest(a.kind, sid))):
            it["attempts"].append({"generation_id": a.generation_id or "manual", "cost": a.cost, "at": now()})
        else:
            die(f"{k} was never submitted. For a file you made yourself, save it as {dest(a.kind, sid)} first")
    elif a.cost is not None:
        it["attempts"][-1]["cost"] = a.cost
    it["status"] = a.status
    if a.asset_id: it["asset_id"] = a.asset_id
    if a.url: it["url"] = a.url
    if a.note: it["note"] = a.note
    save(ep.p("generations.json"), g); print(f"{k}: {a.status}")

def allowed_host(host):
    hosts = CFG["download_hosts"]
    return any(host == h or host.endswith("." + h) for h in hosts)

def cmd_fetch(a):
    ep = Episode(a.episode); g = ep.gens(); bad = 0
    for k, it in g["items"].items():
        if it["status"] != "complete" or it.get("downloaded") or not it.get("url"):
            continue
        rel = dest(it["kind"], it["id"]); out = ep.p(rel); u = urlparse(it["url"])
        host = u.hostname or ""
        if u.scheme != "https" or not allowed_host(host):
            print(f"SKIPPED {rel}: {host} is not in download_hosts (studio.json)"); bad += 1; continue
        try:
            with urllib.request.urlopen(it["url"], timeout=120) as r, open(out + ".part", "wb") as f:
                if urlparse(r.geturl()).scheme != "https":
                    raise OSError("redirected away from https")
                shutil.copyfileobj(r, f)
        except OSError as e:
            print(f"FAILED  {rel}: {str(e)[:160]}"); bad += 1; continue
        if not os.path.getsize(out + ".part"):
            print(f"FAILED  {rel}: empty download"); bad += 1; continue
        if os.path.exists(out):
            keep = ep.p("old_takes"); os.makedirs(keep, exist_ok=True)
            os.replace(out, os.path.join(keep, f"{len(os.listdir(keep)) + 1}_{os.path.basename(out)}"))
        os.replace(out + ".part", out); print("saved  ", rel)
        with gen_lock(ep):
            fresh = ep.gens()
            if fresh["items"][k].get("url") == it["url"]:
                fresh["items"][k]["downloaded"] = True; save(ep.p("generations.json"), fresh)
    sys.exit(1 if bad else 0)

def missing_media(ep, kind):
    out, items = [], ep.gens()["items"]
    for s in ep.shots()["shots"]:
        if kind == "image" and s["source"] == "manual":
            continue
        if kind == "clip" and not s["clip_seconds"] and s["source"] != "manual":
            continue
        if not os.path.exists(ep.p(dest(kind, s["id"]))):
            out.append(f"{dest(kind, s['id'])} is missing")
        elif is_ai(s) and items.get(key_of(kind, s["id"]), {}).get("status") != "complete":
            out.append(f"{kind} {s['id']} is not recorded as complete")
        elif kind == "clip":
            d = probe(ep.p(dest(kind, s["id"])))
            if d < s["length"] - 0.25:
                out.append(f"clip {s['id']} is {d:.1f}s but its audio runs {s['length']:.1f}s")
            if s["source"] == "manual":
                c = ep.p("CREDITS.txt")
                if not os.path.exists(c) or f"Clip_{s['id']}" not in open(c, encoding="utf-8").read():
                    out.append(f"Clip_{s['id']} was made elsewhere: say where it came from in CREDITS.txt")
    return out

def voice_problems(ep):
    t = load(ep.p("audio", "voice-timings.json"))
    out = []
    want = [s["scene"] for s in parse_script(ep)]
    if [s["scene"] for s in t["scenes"]] != want:
        out.append("voice-timings.json does not match the scenes in the script. Run voice-plan and timings again")
    for s in t["scenes"]:
        f = ep.p(s["file"])
        if not os.path.exists(f):
            out.append(f"{s['file']} is missing")
        elif abs(probe(f) - s["audio"]) > 0.05:
            out.append(f"{s['file']} changed after it was measured. Run timings again")
    return out


# ---------- quality review ----------
REVIEWS = {"shots": "prompts", "images": "images", "clips": "clips"}

def cmd_review_sheet(a):
    """Contact sheets for the quality-reviewer agent. Clips show their first, middle and last frame."""
    if not shutil.which("ffmpeg"):
        die(f"ffmpeg is not installed ({install_hint()}). Review the files one by one instead")
    ep = Episode(a.episode); kind = a.kind[:-1]; want = set(a.only.split(",")) if a.only else None
    shots = [s for s in ep.shots()["shots"] if (not want or s["id"] in want) and os.path.exists(ep.p(dest(kind, s["id"])))]
    if not shots:
        die(f"no {a.kind} to review")
    os.makedirs(ep.p("reviews"), exist_ok=True)
    per = 6 if kind == "clip" else 12
    for n in range(0, len(shots), per):
        part = shots[n:n + per]; out = ep.p("reviews", f"{a.kind}_{'again_' if want else ''}{n // per + 1}.jpg")
        with tempfile.TemporaryDirectory() as tmp:
            i = 0
            for s in part:
                for t in ((0.1, s["length"] / 2, max(s["length"] - 0.25, 0.1)) if kind == "clip" else (0,)):
                    run_ff((["-ss", f"{t:.2f}"] if kind == "clip" else []) + ["-i", ep.p(dest(kind, s["id"])), "-frames:v", "1", "-vf", "scale=640:366,setsar=1", os.path.join(tmp, f"{i:03d}.jpg")]); i += 1
            run_ff(["-i", os.path.join(tmp, "%03d.jpg"), "-vf", f"tile=3x{math.ceil(i / 3)}:padding=4", "-frames:v", "1", out])
        ids = [s["id"] for s in part]
        rows = ids if kind == "clip" else [" ".join(ids[r:r + 3]) for r in range(0, len(ids), 3)]
        print(f"reviews/{os.path.basename(out)}: " + "; ".join(f"row {r + 1} = {x}" for r, x in enumerate(rows)))

def review_problems(ep, sid):
    name = REVIEWS[sid]; path = ep.p("reviews", name + ".json"); r = load(path, {}); shots = ep.shots()["shots"]
    if not r:
        return [f"no review yet. Run the quality-reviewer agent on the {name}"]
    out, when = [], os.path.getmtime(path)
    if name == "prompts" and os.path.getmtime(ep.p("03-shot-list.json")) > when:
        out.append("the prompts changed after the review. Review the changed shots again")
    for s in shots:
        if name == "images" and s["source"] == "manual":
            continue
        if name == "clips" and not s["clip_seconds"]:
            continue
        v = r.get(s["id"], {})
        if v.get("verdict") not in ("pass", "fix", "ask", "accepted"):
            out.append(f"{s['id']} has no verdict in reviews/{name}.json"); continue
        f = ep.p(dest(name[:-1], s["id"])) if name != "prompts" else None
        if f and os.path.exists(f) and os.path.getmtime(f) > when:
            out.append(f"{s['id']} was remade after the review. Review it again")
        elif v["verdict"] == "fix":
            out.append(f"{s['id']} still needs a fix: {v.get('fault', '')}")
    return out

def print_asks(ep, sid):
    r = load(ep.p("reviews", REVIEWS[sid] + ".json"), {})
    for k, v in r.items():
        if v.get("verdict") in ("ask", "accepted"):
            print(f"  {k}: {v.get('fault', '')} | {v.get('fix', '')} | {v.get('cost', 0)} credits")


# ---------- stage 5: music and sound effects ----------
def sound_licences():
    return tuple(l.replace("Supplied by owner", f"Supplied by {OWNER}") for l in CFG["sound"]["licences"]) + ("Supplied by owner",)

def silences(ep):
    """Every [SILENCE] window on the timeline, from voice-timings.json."""
    return [(s["start"] + s["audio"], s["start"] + s["audio"] + s["gap_after"])
            for s in load(ep.p("audio", "voice-timings.json"))["scenes"] if s.get("gap_after")]

def sound_problems(ep, need_files=False):
    plan = load(ep.p("audio", "sound-plan.json"), {})
    cues, out = plan.get("cues", []), []
    if not cues:
        return ["audio/sound-plan.json has no cues"]
    total = load(ep.p("audio", "voice-timings.json"))["total"]
    gaps, ids = silences(ep), [c.get("id") for c in cues]
    lic, sites = sound_licences(), tuple(CFG["sound"]["sites"])
    if len(set(ids)) != len(ids):
        out.append("two cues share an id in sound-plan.json")
    for c in cues:
        k = c.get("id", "?")
        for f in ("kind", "title", "licence", "file", "start", "end", "cue", "target_lufs"):
            if c.get(f) in (None, ""):
                out.append(f"{k}: '{f}' is empty")
        if c.get("licence") not in lic:
            out.append(f"{k}: licence '{c.get('licence')}' is not one of: {', '.join(lic)}")
        elif c["licence"] in ("Pixabay Content License", "CC0") and not any(urlparse(c.get("page", "")).netloc.endswith(d) for d in sites):
            out.append(f"{k}: page must be the sound's own page on {', '.join(sites)}")
        s, e = c.get("start"), c.get("end")
        if isinstance(s, (int, float)) and isinstance(e, (int, float)):
            if not 0 <= s < e <= total + 0.05:
                out.append(f"{k}: {s}-{e} s is outside the episode (0-{total} s)")
            for g0, g1 in gaps:
                if s < g1 - 0.02 and e > g0 + 0.02:
                    out.append(f"{k}: plays inside the silence at {g0:.2f}-{g1:.2f} s")
        if isinstance(c.get("target_lufs"), (int, float)) and c["target_lufs"] > plan.get("voice_lufs", -20) - 3:
            out.append(f"{k}: target {c['target_lufs']} LUFS is too close to the voice ({plan.get('voice_lufs', -20)})")
        if need_files and not os.path.exists(ep.p(c.get("file", ""))):
            out.append(f"{k}: {c.get('file')} is not downloaded yet")
    r = load(ep.p("reviews", "sound.json"), {})
    if not r:
        out.append("no review yet. Run the sound-reviewer agent on audio/sound-plan.json")
    else:
        if os.path.getmtime(ep.p("audio", "sound-plan.json")) > os.path.getmtime(ep.p("reviews", "sound.json")):
            out.append("sound-plan.json changed after the review. Review the changed cues again")
        for k in ids:
            v = r.get(k, {}).get("verdict")
            if v not in ("pass", "ask", "accepted"):
                out.append(f"{k}: " + ("still needs a fix: " + r[k].get("fault", "") if v == "fix" else "no verdict in reviews/sound.json"))
    return out

def final_problems(ep):
    return sound_problems(ep, need_files=True) if "sound" in BY_ID and "sound" not in DISABLED else []

def cmd_pauses(a):
    """Word ends inside one scene's voice, in timeline seconds, to place a sound on a word."""
    ep = Episode(a.episode)
    sc = next((s for s in load(ep.p("audio", "voice-timings.json"))["scenes"] if s["scene"] == a.scene), None)
    if not sc:
        die(f"no scene {a.scene} in voice-timings.json")
    if not shutil.which("ffmpeg"):
        die(f"ffmpeg is not installed: {install_hint()}")
    r = subprocess.run(["ffmpeg", "-nostats", "-i", ep.p(sc["file"]), "-af", "silencedetect=n=-30dB:d=0.06", "-f", "null", "-"], capture_output=True, text=True)
    starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", r.stderr)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", r.stderr)]
    print(f"Scene {a.scene} starts at {sc['start']:.2f} s. Pauses (a word ends where a pause starts):")
    for s0, s1 in zip(starts, ends + [sc["audio"]]):
        print(f"  {sc['start'] + s0:8.2f} - {sc['start'] + s1:8.2f}  ({s1 - s0:.2f} s)")

def cmd_gain(a):
    """Linear volume that moves a measured loudness to a target (for editors that take a multiplier)."""
    g = 10 ** ((a.target - a.measured) / 20)
    if g > 10:
        die(f"needs {g:.1f}x, more than most editors allow (10x). Pick a louder file")
    print(f"{g:.3f}")


# ---------- stage 5: assembly ----------
def make_plan(ep):
    t, shots, root = load(ep.p("audio", "voice-timings.json")), ep.shots()["shots"], ep.dir.replace("\\", "/")
    rows = []
    for s in shots:
        if STILLS and s["source"] != "manual":
            parts = [{"type": "image", "file": f"{root}/{dest('image', s['id'])}", "duration": s["length"], "motion": "slow zoom in"}]
        else:
            parts = [{"type": "video", "file": f"{root}/{dest('clip', s['id'])}", "duration": s["length"], "mute": True}]
        rows.append({"shot": s["id"], "scene": s["scene"], "start": s["start"], "length": s["length"], "parts": parts, "on_screen_text": s.get("on_screen_text", "")})
    fill = ("Each shot is its picture with a slow zoom for the duration given." if STILLS else
            "Each shot is its video, trimmed to the duration given. If a clip is a few frames short, slow it slightly. Never fill with a still image.")
    return {"title": ep.m["title"], "project_name": f"{ep.name} rough cut", "aspect": "16:9, 1920x1080", "total_seconds": t["total"],
            "editor": CFG["editor"]["provider"],
            "rules": ["Mute the sound of every video clip.", fill,
                      "Place each voice file at its start time on one audio track.", "Leave the silences empty: no music or effects in them.",
                      "Hard cuts between shots.", "Do not export. Save the project."],
            "voice": [{"scene": s["scene"], "file": f"{root}/{s['file']}", "start": s["start"], "duration": s["audio"]} for s in t["scenes"]],
            "silences": [{"start": round(s["start"] + s["audio"], 3), "duration": s["gap_after"]} for s in t["scenes"] if s["gap_after"]],
            "shots": rows}

def cmd_edit_plan(a):
    ep = Episode(a.episode); ep.require_open("rough_cut")
    p = make_plan(ep); save(ep.p("final", "edit_plan.json"), p)
    print(f"Wrote final/edit_plan.json: {len(p['shots'])} shots, {int(p['total_seconds'] // 60)}:{p['total_seconds'] % 60:04.1f}")

def run_ff(args):
    r = subprocess.run(["ffmpeg", "-y", "-v", "error"] + args, capture_output=True, text=True)
    if r.returncode:
        die("ffmpeg failed: " + r.stderr.strip()[-400:])

def cmd_assemble(a):
    """Rough cut with ffmpeg. Works for clips and for stills (slow zoom)."""
    if not shutil.which("ffmpeg"):
        die(f"ffmpeg is not installed. Run: {install_hint()}")
    ep = Episode(a.episode); ep.require_open("rough_cut")
    plan = make_plan(ep); save(ep.p("final", "edit_plan.json"), plan)
    root = ep.dir.replace("\\", "/") + "/"
    local = lambda f: ep.p(*f[len(root):].split("/"))
    work = ep.p("final", ".segments"); os.makedirs(work, exist_ok=True)
    segs, pos = [], 0.0
    enc = ["-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", "-r", str(FPS)]
    fit = "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,setsar=1"
    for s in plan["shots"]:
        for i, part in enumerate(s["parts"]):
            frames = round((pos + part["duration"]) * FPS) - round(pos * FPS); pos += part["duration"]
            if frames < 1:
                continue
            out = os.path.join(work, f"{len(segs):03d}_{s['shot']}_{i}.mp4")
            if part["type"] == "image":
                zoom = f"scale=3840:2160:force_original_aspect_ratio=increase,crop=3840:2160,zoompan=z='1+0.12*on/{max(frames - 1, 1)}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s=1920x1080:fps={FPS},setsar=1"
                run_ff(["-loop", "1", "-i", local(part["file"]), "-vf", zoom, "-frames:v", str(frames)] + enc + [out])
            else:
                run_ff(["-i", local(part["file"]), "-vf", f"fps={FPS},{fit},tpad=stop_mode=clone:stop_duration=1", "-frames:v", str(frames)] + enc + [out])
            segs.append(out)
        print("shot", s["shot"], flush=True)
    lst = os.path.join(work, "list.txt")
    with open(lst, "w", encoding="utf-8") as f:
        f.writelines(f"file '{os.path.basename(s)}'\n" for s in segs)
    args, chains = ["-f", "concat", "-safe", "0", "-i", lst], []
    for i, v in enumerate(plan["voice"], 1):
        args += ["-i", local(v["file"])]
        chains.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=stereo,adelay={round(v['start'] * 1000)}:all=1[a{i}]")
    n = len(plan["voice"])
    chains.append("".join(f"[a{i}]" for i in range(1, n + 1)) + f"amix=inputs={n}:normalize=0:duration=longest,apad[a]")
    out = ep.p("final", "rough_cut.mp4")
    run_ff(args + ["-filter_complex", ";".join(chains), "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
                   "-t", f"{plan['total_seconds']:.3f}", "-movflags", "+faststart", out])
    print(f"Wrote final/rough_cut.mp4, {probe(out):.1f}s (plan {plan['total_seconds']:.1f}s)")


# ---------- installing skills for agents ----------
def skill_names():
    return sorted(os.path.basename(os.path.dirname(f)) for f in glob.glob(os.path.join(glob.escape(STUDIO), "skills", "*", "SKILL.md")))

def agent_files():
    return sorted(glob.glob(os.path.join(glob.escape(STUDIO), "agents", "*.md")))

# Claude Code reads .claude/skills; Codex (CLI, IDE, ChatGPT desktop) reads .agents/skills.
# Every other agent (Cursor, Gemini CLI, Copilot, Aider ...) follows AGENTS.md, which points to studio/skills.
AGENT_DIRS = {"claude": (".claude/skills", ".claude/agents"), "codex": (".agents/skills", None)}

def same_file(a, b):
    return os.path.exists(b) and open(a, "rb").read() == open(b, "rb").read()

def cmd_install_skills(a):
    """Copy studio/skills into the folder an agent app reads skills from. Agents without skills read AGENTS.md instead."""
    targets = list(AGENT_DIRS) if a.agent == "all" else [a.agent]
    for t in targets:
        sk, ag = AGENT_DIRS[t]
        for n in skill_names():
            d = os.path.join(ROOT, *sk.split("/"), n); os.makedirs(d, exist_ok=True)
            shutil.copyfile(os.path.join(STUDIO, "skills", n, "SKILL.md"), os.path.join(d, "SKILL.md"))
        if ag:
            for f in agent_files():
                d = os.path.join(ROOT, *ag.split("/")); os.makedirs(d, exist_ok=True)
                shutil.copyfile(f, os.path.join(d, os.path.basename(f)))
        print(f"installed {len(skill_names())} skills for {t} in {sk}" + (f" and {len(agent_files())} agents in {ag}" if ag else ""))

def cmd_doctor(a):
    ok = True
    print(f"  python   {sys.version.split()[0]} {'ok' if sys.version_info >= (3, 8) else 'TOO OLD (need 3.8+)'}")
    for tool, why in (("ffprobe", "measures audio"), ("ffmpeg", "rough cut, contact sheets, sound timing")):
        have = shutil.which(tool) or (tool == "ffprobe" and shutil.which("afinfo"))
        print(f"  {tool:9}{'ok' if have else 'MISSING (' + install_hint() + ')'}  {why}")
        ok &= bool(have)
    if not CFG["_exists"]:
        print(f"  config   MISSING: run {CMD} setup"); ok = False
    else:
        print(f"  config   ok: {CFG['channel']['name']}, owner {OWNER}, voice {CFG['voice']['provider']}, "
              f"pictures {CFG['image']['provider']} ({CFG['visual_mode']}), editor {CFG['editor']['provider']}")
        for sec, allowed in PROVIDERS.items():
            if CFG[sec]["provider"] not in allowed:
                print(f"  BAD      {sec}.provider '{CFG[sec]['provider']}'. Use one of: {', '.join(allowed)}"); ok = False
        if CFG["voice"]["provider"] == "elevenlabs" and not CFG["voice"]["voice_id"]:
            print("  NOTE     voice.voice_id is empty. Ask your agent to find it with the ElevenLabs connector, then config set voice.voice_id <id>")
        for sid in CFG["stages"].get("disabled", []):
            if not BY_ID.get(sid, {}).get("optional"):
                print(f"  BAD      stages.disabled has '{sid}', which cannot be turned off"); ok = False
        if CFG["image"]["provider"] == "leonardo" and not CFG["download_hosts"]:
            print("  NOTE     download_hosts is empty, so fetch will skip every link. Add e.g. leonardo.ai")
    for sk in sorted({s["skill"] for s in STEPS if s["skill"]} | {"studio-orchestrator", "doubt-clearer"}):
        if not os.path.exists(os.path.join(STUDIO, "skills", sk, "SKILL.md")):
            print(f"  MISSING skill studio/skills/{sk}"); ok = False
    for s in STEPS:
        for n in s["needs"]:
            if n not in BY_ID:
                print(f"  BAD stages.json: {s['id']} needs unknown step {n}"); ok = False
    for t, (sk, ag) in AGENT_DIRS.items():
        base = os.path.join(ROOT, *sk.split("/"))
        if os.path.isdir(base):
            old = [n for n in skill_names() if not same_file(os.path.join(STUDIO, "skills", n, "SKILL.md"), os.path.join(base, n, "SKILL.md"))]
            print(f"  {t:9}" + ("skills up to date" if not old else f"skills out of date, run: {CMD} install-skills --agent {t}"))
    print("  result   " + ("ready" if ok else "fix the lines above"))

CHECKS = {"script": lambda ep: script_problems(ep) + fact_problems(ep), "voice": voice_problems, "shots": shot_problems,
          "images": lambda ep: missing_media(ep, "image"), "clips": lambda ep: missing_media(ep, "clip"),
          "sound": sound_problems, "final": final_problems}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    def add(name, fn, *args, help=""):
        q = sub.add_parser(name, help=help); q.set_defaults(fn=fn)
        for flags, kw in args:
            q.add_argument(*flags, **kw)
    E, S = (("episode",), {}), (("step",), {})
    add("setup", cmd_setup, (("--preset",), {}), (("--yes",), {"action": "store_true"}), (("--force",), {"action": "store_true"}), help="first-time setup: writes studio.json")
    add("config", cmd_config, (("action",), {"choices": ["show", "set"]}), (("key",), {"nargs": "?"}), (("value",), {"nargs": "?"}), help="show or change one setting")
    add("new", cmd_new, (("name",), {}), (("--title",), {"required": True}), (("--lang",), {"default": ""}), (("--playlist",), {"default": ""}), help="create an episode")
    add("status", cmd_status, (("episode",), {"nargs": "?"}), help="where things stand and what can run")
    G = ((("--agent",), {"default": ""}), (("--force",), {"action": "store_true"}))
    add("start", cmd_start, E, S, *G, help="begin a step and claim it for an agent (refused while locked)")
    add("claim", cmd_claim, E, S, (("--agent",), {"required": True}), G[1], help="mark a step as taken by one agent")
    add("release", cmd_release, E, S, help="free a step another agent can take")
    add("ready", cmd_ready, (("--free",), {"action": "store_true"}), help="every step that can run now, across all episodes (JSON)")
    add("submit", cmd_submit, E, S, help="check a step's files and ask for approval")
    add("approve", cmd_approve, E, S, (("--said",), {"required": True}), help="record the owner's approval in their own words")
    add("reject", cmd_reject, E, S, (("--why",), {"required": True}), help="send a step back")
    add("reopen", cmd_reopen, E, S, (("--why",), {"required": True}), help="change an approved step; later steps become stale")
    add("decide", cmd_decide, E, (("doubt",), {}), (("--choice",), {"required": True}), (("--why",), {"required": True}), help="log a small decision")
    add("issue", cmd_issue, E, (("text",), {}), (("--close",), {"action": "store_true"}), help="note or close an open issue")
    add("voice-plan", cmd_voice_plan, E, (("--remaining",), {"type": int}), help="check the script and count characters")
    add("timings", cmd_timings, E, help="measure the voice files")
    add("compare", cmd_compare, E, help="price the shot lengths")
    add("plan-shots", cmd_plan_shots, E, (("--seconds",), {"type": float, "default": CFG["default_shot_seconds"]}), (("--keep",), {"action": "store_true"}), (("--fresh",), {"action": "store_true"}), help="cut shots to the audio")
    K = (("kind",), {"choices": ["voice", "image", "clip"]})
    add("next-batch", cmd_next_batch, E, K, (("--retry",), {}), (("--auto",), {}), (("--over-budget-ok",), {"action": "store_true"}), help="print the next requests")
    add("record", cmd_record, E, K, (("id",), {}), (("--status",), {"choices": ["submitted", "complete", "failed"], "required": True}), (("--generation-id",), {}),
        (("--asset-id",), {}), (("--url",), {}), (("--cost",), {"type": int}), (("--note",), {}), help="log a generation")
    add("fetch", cmd_fetch, E, help="download finished files")
    add("review-sheet", cmd_review_sheet, E, (("kind",), {"choices": ["images", "clips"]}), (("--only",), {}), help="contact sheets for the reviewer")
    add("pauses", cmd_pauses, E, (("scene",), {"type": int}), help="word ends in one scene, to place a sound")
    add("gain", cmd_gain, (("measured",), {"type": float}), (("target",), {"type": float}), help="volume multiplier from measured and target LUFS")
    add("edit-plan", cmd_edit_plan, E, help="write the plan an editor follows")
    add("assemble", cmd_assemble, E, help="rough cut with ffmpeg")
    add("install-skills", cmd_install_skills, (("--agent",), {"choices": list(AGENT_DIRS) + ["all"], "default": "claude"}), help="copy the skills where an agent app reads them")
    add("doctor", cmd_doctor, help="check tools, settings and skills")
    a = ap.parse_args()
    ep_name = getattr(a, "episode", None)
    if a.cmd in CHANGES_STATE and ep_name and os.path.isdir(os.path.join(EPISODES, os.path.basename(ep_name))):
        with file_lock(os.path.join(EPISODES, os.path.basename(ep_name), ".manifest.lock")):
            a.fn(a)
    else:
        a.fn(a)

CHANGES_STATE = {"start", "submit", "approve", "reject", "reopen", "claim", "release", "issue", "plan-shots", "next-batch", "decide"}

if __name__ == "__main__":
    main()
