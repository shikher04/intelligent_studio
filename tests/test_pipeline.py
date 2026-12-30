"""End-to-end tests for studio/pipeline.py. Run: python3 -m unittest discover tests

Each test copies the studio into a temporary folder and drives it through the command line,
exactly as an agent or a person would.
"""
import json, os, shutil, subprocess, sys, tempfile, unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HAVE_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))

SCRIPT = """[SCENE 1] The question
[VOICEOVER]
Why does bread rise? [PAUSE] Tiny living things are at work.
[ON-SCREEN TEXT] Yeast

[SCENE 2] The answer
[VOICEOVER]
They eat sugar and breathe out gas. The gas makes bubbles.
"""


class Studio:
    def __init__(self):
        self.dir = tempfile.mkdtemp(prefix="studio-test-")
        for part in ("studio", "examples"):
            shutil.copytree(os.path.join(REPO, part), os.path.join(self.dir, part))
        os.makedirs(os.path.join(self.dir, "episodes"))

    def run(self, *args, ok=True):
        r = subprocess.run([sys.executable, "studio/pipeline.py", *args], cwd=self.dir, capture_output=True, text=True, stdin=subprocess.DEVNULL)
        if ok and r.returncode:
            raise AssertionError(f"{' '.join(args)} failed:\n{r.stdout}\n{r.stderr}")
        if not ok and not r.returncode:
            raise AssertionError(f"{' '.join(args)} should have failed:\n{r.stdout}")
        return r.stdout + r.stderr

    def json(self, *args):
        r = subprocess.run([sys.executable, "studio/pipeline.py", *args], cwd=self.dir, capture_output=True, text=True, stdin=subprocess.DEVNULL)
        if r.returncode:
            raise AssertionError(f"{' '.join(args)} failed:\n{r.stdout}\n{r.stderr}")
        return json.loads(r.stdout)

    def ep(self, *parts):
        return os.path.join(self.dir, "episodes", "Ep1", *parts)

    def write(self, rel, text):
        p = self.ep(rel); os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text if isinstance(text, str) else json.dumps(text))

    def read(self, rel):
        with open(self.ep(rel), encoding="utf-8") as f:
            return json.load(f)

    def tone(self, rel, seconds):
        p = self.ep(rel); os.makedirs(os.path.dirname(p), exist_ok=True)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"sine=frequency=440:duration={seconds}", p], check=True)

    def picture(self, rel):
        p = self.ep(rel); os.makedirs(os.path.dirname(p), exist_ok=True)
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "color=c=steelblue:s=1344x768", "-frames:v", "1", p], check=True)

    def approve(self, step):
        self.run("submit", "Ep1", step)
        self.run("approve", "Ep1", step, "--said", "looks good")

    def hooks(self, text="Why does bread rise? Tiny living things are at work."):
        self.write("reviews/hooks.json", {"pick": "A", "hooks": [{"id": i, "text": text if i == "A" else "x", "score": 7, "honest": True} for i in "ABC"]})

    def through_script(self):
        self.run("start", "Ep1", "angle")
        for f in ("01-intake.md", "01-facts.md", "01-angles.md"):
            self.write(f, "x")
        self.approve("angle")
        self.run("start", "Ep1", "script")
        self.write("02-script-en.md", SCRIPT)
        self.write("02-factcheck.md", "x")
        self.write("reviews/facts.json", {"claims": [{"id": 1, "claim": "yeast makes gas", "fact": "1", "verdict": "pass"}]})
        self.hooks()
        self.approve("script")

    def close(self):
        shutil.rmtree(self.dir, ignore_errors=True)


class SetupAndConfig(unittest.TestCase):
    def setUp(self):
        self.s = Studio()

    def tearDown(self):
        self.s.close()

    def test_needs_setup_first(self):
        self.assertIn("not set up yet", self.s.run("status", ok=False))

    def test_preset_and_config(self):
        self.s.run("setup", "--preset", "explainer-english", "--yes")
        self.s.run("config", "set", "channel.owner", "Asha")
        self.assertIn('"Asha"', self.s.run("config", "show", "channel.owner"))
        self.assertIn("one of", self.s.run("config", "set", "voice.provider", "nonsense", ok=False))
        self.assertIn("cannot be turned off", self.s.run("config", "set", "stages.disabled", '["voice"]', ok=False))
        self.s.run("config", "set", "stages.disabled", '["reels","sound"]')
        if HAVE_FFMPEG:
            self.assertIn("result   ready", self.s.run("doctor"))

    def test_every_preset_loads(self):
        for name in os.listdir(os.path.join(REPO, "examples")):
            self.s.run("setup", "--preset", name[:-5], "--yes", "--force")
            self.assertIn("config   ok", self.s.run("doctor"))

    def test_owner_name_in_messages(self):
        self.s.run("setup", "--preset", "explainer-english", "--yes")
        self.s.run("config", "set", "channel.owner", "Ravi")
        self.s.run("new", "Ep1", "--title", "Bread")
        self.assertIn("Ravi has not approved", self.s.run("start", "Ep1", "script", ok=False))


class Gates(unittest.TestCase):
    def setUp(self):
        self.s = Studio()
        self.s.run("setup", "--preset", "explainer-english", "--yes")
        self.s.run("config", "set", "channel.owner", "Asha")
        self.s.run("new", "Ep1", "--title", "Why bread rises")

    def tearDown(self):
        self.s.close()

    def test_submit_checks_files_and_approval_needs_submit(self):
        self.s.run("start", "Ep1", "angle")
        self.assertIn("missing or empty", self.s.run("submit", "Ep1", "angle", ok=False))
        self.assertIn("not waiting for approval", self.s.run("approve", "Ep1", "angle", "--said", "yes", ok=False))

    def test_script_layout_is_checked(self):
        self.s.run("start", "Ep1", "angle")
        for f in ("01-intake.md", "01-facts.md", "01-angles.md"):
            self.s.write(f, "x")
        self.s.approve("angle")
        self.s.run("start", "Ep1", "script")
        self.s.write("02-script-en.md", "[SCENE 2] wrong\n[VOICEOVER]\nhello")
        self.s.write("02-factcheck.md", "x")
        self.s.write("reviews/facts.json", {"claims": [{"id": 1, "verdict": "pass"}]})
        self.assertIn("without gaps", self.s.run("submit", "Ep1", "script", ok=False))

    def test_reopen_marks_later_steps_stale(self):
        self.s.through_script()
        out = self.s.run("reopen", "Ep1", "angle", "--why", "new angle")
        self.assertIn("script", out)
        self.assertEqual(self.s.read("manifest.json")["steps"]["script"]["status"], "stale")

    def test_turned_off_step_is_skipped(self):
        self.s.run("config", "set", "stages.disabled", '["reels"]')
        out = self.s.run("status", "Ep1")
        self.assertIn("reels        turned off", out)
        self.assertIn("clips        turned off", out)  # stills mode


@unittest.skipUnless(HAVE_FFMPEG, "needs ffmpeg")
class ManualStillsEpisode(unittest.TestCase):
    """A whole episode with manual tools and still pictures: what a creator with no API keys does."""

    def test_full_run_to_rough_cut(self):
        s = Studio()
        try:
            s.run("setup", "--preset", "explainer-english", "--yes")
            s.run("config", "set", "channel.owner", "Asha")
            s.run("config", "set", "stages.disabled", '["reels","sound"]')
            s.run("new", "Ep1", "--title", "Why bread rises")
            s.through_script()

            s.run("start", "Ep1", "voice_sample")
            s.run("voice-plan", "Ep1")
            batch = s.json("next-batch", "Ep1", "voice")
            self.assertEqual([b["id"] for b in batch["batch"]], ["01"])
            self.assertEqual(batch["batch"][0]["save_as"], "audio/Voice_01.mp3")
            s.tone("audio/Voice_01.mp3", 7.4)
            s.run("record", "Ep1", "voice", "01", "--status", "complete", "--cost", "60")
            s.approve("voice_sample")

            s.run("start", "Ep1", "voice")
            s.tone("audio/Voice_02.mp3", 6.2)
            s.run("record", "Ep1", "voice", "02", "--status", "complete", "--cost", "58")
            s.run("timings", "Ep1")
            s.write("audio/music-cues.md", "x")
            s.approve("voice")

            s.run("start", "Ep1", "shots")
            s.run("plan-shots", "Ep1", "--seconds", "6")
            shots = s.read("03-shot-list.json")
            total = sum(x["length"] for x in shots["shots"])
            self.assertAlmostEqual(total, s.read("audio/voice-timings.json")["total"], places=2)
            for x in shots["shots"]:
                x["prompt"] = f"A loaf of bread, shot {x['id']}"
            s.write("03-shot-list.json", shots)
            s.write("03-image-prompts.md", "x")
            self.assertIn("no review yet", s.run("submit", "Ep1", "shots", ok=False))
            s.write("reviews/prompts.json", {x["id"]: {"verdict": "pass"} for x in shots["shots"]})
            s.approve("shots")

            s.run("start", "Ep1", "images")
            out = s.json("next-batch", "Ep1", "image")
            self.assertEqual(out["provider"], "manual")
            self.assertTrue(out["batch"][0]["request"]["prompt"].startswith("Clean flat vector illustration"))
            for x in shots["shots"]:
                s.picture(f"images/Scene_{x['id']}.jpg")
                s.run("record", "Ep1", "image", x["id"], "--status", "complete", "--cost", "0")
            s.write("reviews/images.json", {x["id"]: {"verdict": "pass"} for x in shots["shots"]})
            s.approve("images")

            self.assertIn("CAN RUN: rough_cut", s.run("status", "Ep1"))
            s.run("start", "Ep1", "rough_cut")
            s.run("assemble", "Ep1")
            r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", s.ep("final", "rough_cut.mp4")], capture_output=True, text=True)
            self.assertAlmostEqual(float(r.stdout), total, delta=0.2)
            s.approve("rough_cut")
            self.assertIn("CAN RUN: final", s.run("status", "Ep1"))
        finally:
            s.close()


@unittest.skipUnless(HAVE_FFMPEG, "needs ffmpeg")
class LeonardoClips(unittest.TestCase):
    def test_clip_maths_requests_and_budget(self):
        s = Studio()
        try:
            s.run("setup", "--preset", "history-hindi", "--yes")
            s.run("config", "set", "channel.owner", "Shikher")
            s.run("config", "set", "voice.spell_out_numbers", "false")
            s.run("new", "Ep1", "--title", "Test", "--lang", "en")
            s.through_script()
            s.run("choose", "Ep1", "--voice", "paid", "--pictures", "paid", "--said", "use my own tools")
            s.run("start", "Ep1", "voice_sample")
            s.run("voice-plan", "Ep1")
            s.tone("audio/Voice_01.mp3", 13.3)
            s.run("record", "Ep1", "voice", "01", "--status", "complete", "--cost", "50")
            s.approve("voice_sample")
            s.run("start", "Ep1", "voice")
            s.tone("audio/Voice_02.mp3", 8.1)
            s.run("record", "Ep1", "voice", "02", "--status", "complete", "--cost", "50")
            s.run("timings", "Ep1")
            s.write("audio/music-cues.md", "x")
            s.approve("voice")

            s.run("start", "Ep1", "shots")
            s.run("plan-shots", "Ep1", "--seconds", "8")
            shots = s.read("03-shot-list.json")["shots"]
            for x in shots:
                self.assertTrue(5 <= x["clip_seconds"] <= 15)
                self.assertGreaterEqual(x["clip_seconds"], x["length"] - 0.001)
            cost = json.loads(s.run("plan-shots", "Ep1", "--seconds", "8", "--fresh").split(": ", 1)[1])
            self.assertEqual(cost["quoted"], cost["clip_seconds"] * 15 + cost["images"] * 20)

            data = s.read("03-shot-list.json")
            for x in data["shots"]:
                x.update(prompt="Mill workers at dawn", clip_prompt="slow push in", camera="Dolly In")
            s.write("03-shot-list.json", data)
            s.write("03-image-prompts.md", "x")
            s.write("reviews/prompts.json", {x["id"]: {"verdict": "pass"} for x in data["shots"]})
            s.approve("shots")

            s.run("start", "Ep1", "images")
            req = s.json("next-batch", "Ep1", "image")["batch"][0]
            self.assertEqual(req["tool"], "Leonardo generate")
            self.assertIn("style_ids", req["request"]["parameters"])

            m = s.read("manifest.json"); m["credit_cap"] = 10; s.write("manifest.json", m)
            self.assertIn("Shikher approved 10", s.run("next-batch", "Ep1", "image", ok=False))
        finally:
            s.close()


class SeveralAgents(unittest.TestCase):
    def setUp(self):
        self.s = Studio()
        self.s.run("setup", "--preset", "explainer-english", "--yes")
        self.s.run("config", "set", "channel.owner", "Asha")
        self.s.run("new", "Ep1", "--title", "Why bread rises")

    def tearDown(self):
        self.s.close()

    def test_fact_checker_gate(self):
        s = self.s
        s.run("start", "Ep1", "angle")
        for f in ("01-intake.md", "01-facts.md", "01-angles.md"):
            s.write(f, "x")
        s.approve("angle")
        s.run("start", "Ep1", "script", "--agent", "scriptwriter")
        s.write("02-script-en.md", SCRIPT)
        s.write("02-factcheck.md", "x")
        self.assertIn("missing or empty: reviews/facts.json", s.run("submit", "Ep1", "script", ok=False))
        s.write("reviews/facts.json", {"claims": [{"id": 1, "verdict": "soften", "note": "say reportedly"}]})
        self.assertIn("soften not done yet", s.run("submit", "Ep1", "script", ok=False))
        s.write("reviews/facts.json", {"claims": [{"id": 1, "verdict": "soften", "note": "say reportedly", "done": True}]})
        import time; time.sleep(1.1)
        s.write("02-script-en.md", SCRIPT + "\n")
        os.utime(s.ep("02-script-en.md"), (time.time() + 5, time.time() + 5))
        self.assertIn("changed after the fact check", s.run("submit", "Ep1", "script", ok=False))

    def test_claims_stop_two_agents_on_one_step(self):
        self.s.run("start", "Ep1", "angle", "--agent", "researcher-1")
        self.assertIn("being worked on by researcher-1", self.s.run("start", "Ep1", "angle", "--agent", "researcher-2", ok=False))
        self.assertIn("[researcher-1]", self.s.run("status", "Ep1"))
        self.s.run("release", "Ep1", "angle")
        self.s.run("start", "Ep1", "angle", "--agent", "researcher-2")

    def test_ready_lists_parallel_work_across_episodes(self):
        self.s.run("new", "Ep2", "--title", "Why ice floats")
        self.s.run("new", "Ep3", "--title", "Why the sky is blue")
        ready = json.loads(self.s.run("ready"))["can_run"]
        self.assertEqual(sorted((r["episode"], r["step"]) for r in ready), [("Ep1", "angle"), ("Ep2", "angle"), ("Ep3", "angle")])
        self.assertTrue(all(r["worker_ok"] and r["role"] == "researcher" for r in ready))

    def test_parallel_writes_are_not_lost(self):
        procs = [subprocess.Popen([sys.executable, "studio/pipeline.py", "issue", "Ep1", f"note {i}"], cwd=self.s.dir,
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) for i in range(12)]
        for p in procs:
            p.wait()
        self.assertEqual(len(self.s.read("manifest.json")["open_issues"]), 12)


@unittest.skipUnless(HAVE_FFMPEG, "needs ffmpeg")
class ParallelBranches(unittest.TestCase):
    def test_shots_and_sound_run_side_by_side_after_voice(self):
        s = Studio()
        try:
            s.run("setup", "--preset", "explainer-english", "--yes")
            s.run("new", "Ep1", "--title", "Why bread rises")
            s.through_script()
            s.run("start", "Ep1", "voice_sample")
            s.run("voice-plan", "Ep1")
            s.tone("audio/Voice_01.mp3", 5.0)
            s.run("record", "Ep1", "voice", "01", "--status", "complete")
            s.approve("voice_sample")
            s.run("start", "Ep1", "voice")
            s.tone("audio/Voice_02.mp3", 5.0)
            s.run("record", "Ep1", "voice", "02", "--status", "complete")
            s.run("timings", "Ep1")
            s.write("audio/music-cues.md", "x")
            s.approve("voice")
            ready = {r["step"]: r for r in json.loads(s.run("ready"))["can_run"]}
            self.assertEqual(set(ready), {"shots", "sound"})
            self.assertEqual((ready["shots"]["role"], ready["sound"]["role"]), ("visual-director", "sound"))
            s.run("start", "Ep1", "shots", "--agent", "visual-director")
            s.run("start", "Ep1", "sound", "--agent", "sound")
        finally:
            s.close()


class FreeOrPaid(unittest.TestCase):
    def setUp(self):
        self.s = Studio()

    def tearDown(self):
        self.s.close()

    def paid_channel(self):
        self.s.run("setup", "--preset", "history-hindi", "--yes")
        self.s.run("config", "set", "channel.owner", "Asha")
        self.s.run("config", "set", "voice.spell_out_numbers", "false")
        self.s.run("new", "Ep1", "--title", "Test", "--lang", "en")

    def test_paid_channel_must_choose_and_free_never_prints_a_paid_request(self):
        s = self.s
        self.paid_channel()
        s.through_script()
        self.assertIn("ASK ASHA: free or paid voice", s.run("status", "Ep1"))
        item = json.loads(s.run("ready"))["can_run"][0]
        self.assertEqual((item["step"], item["ask_owner"], item["worker_ok"]), ("voice_sample", "free or paid voice", False))
        self.assertIn("has not chosen free or paid voice", s.run("start", "Ep1", "voice_sample", ok=False))
        self.assertIn("own words", s.run("choose", "Ep1", "--voice", "free", "--said", " ", ok=False))
        s.run("choose", "Ep1", "--voice", "free", "--said", "free voice please")
        self.assertIn("audio/FreeVoice_01.mp3", s.run("start", "Ep1", "voice_sample"))
        s.run("voice-plan", "Ep1")
        self.assertIn("Run free-voice instead", s.run("next-batch", "Ep1", "voice", ok=False))

    def test_changing_the_choice_needs_a_reopen_and_a_new_plan(self):
        s = self.s
        self.paid_channel()
        s.through_script()
        s.run("choose", "Ep1", "--voice", "free", "--said", "free")
        s.run("start", "Ep1", "voice_sample")
        s.run("voice-plan", "Ep1")
        self.assertIn("Reopen 'voice_sample' first", s.run("choose", "Ep1", "--voice", "paid", "--said", "paid", ok=False))
        s.run("reopen", "Ep1", "voice_sample", "--why", "paid voice")
        s.run("choose", "Ep1", "--voice", "paid", "--said", "paid")
        s.run("start", "Ep1", "voice_sample")
        self.assertIn("Run voice-plan again", s.run("next-batch", "Ep1", "voice", ok=False))
        s.run("voice-plan", "Ep1")
        self.assertEqual(s.json("next-batch", "Ep1", "voice")["batch"][0]["save_as"], "audio/Voice_01.mp3")

    def test_manual_channels_and_older_episodes_are_not_asked(self):
        s = self.s
        s.run("setup", "--preset", "explainer-english", "--yes")
        s.run("new", "Ep1", "--title", "Bread")
        s.through_script()
        s.run("start", "Ep1", "voice_sample")
        s.run("config", "set", "voice.provider", "elevenlabs")
        self.assertNotIn("NOT CHOSEN", s.run("status", "Ep1"))

    def test_free_voice_text_is_cut_at_tags(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("free_voice", os.path.join(REPO, "studio", "free_voice.py"))
        mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
        self.assertEqual(list(mod.pieces("One. [pause] Two. [slowly] Three. [whisper] Four.", 0.6, 0.25)),
                         [("One.", False, 0.0), ("Two.", False, 0.6), ("Three.", True, 0.25), ("Four.", False, 0.0)])

    @unittest.skipUnless(HAVE_FFMPEG, "needs ffmpeg")
    def test_free_episode_to_rough_cut(self):
        """The voice engine itself is not installed in tests: tones stand in for its files."""
        s = self.s
        self.paid_channel()
        s.through_script()
        s.run("choose", "Ep1", "--voice", "free", "--pictures", "free", "--said", "all free")
        s.run("start", "Ep1", "voice_sample")
        s.run("voice-plan", "Ep1")
        s.tone("audio/FreeVoice_01.mp3", 7.4)
        s.approve("voice_sample")
        s.run("start", "Ep1", "voice")
        s.tone("audio/FreeVoice_02.mp3", 6.2)
        s.run("timings", "Ep1")
        s.write("audio/music-cues.md", "x")
        s.approve("voice")

        s.run("start", "Ep1", "shots")
        self.assertIn("photos to find, 0 credits", s.run("compare", "Ep1"))
        s.run("plan-shots", "Ep1", "--seconds", "6")
        data = s.read("03-shot-list.json")
        self.assertEqual({x["source"] for x in data["shots"]}, {"photo"})
        for x in data["shots"]:
            x["prompt"] = "a loaf of bread"
        s.write("03-image-prompts.md", "x")
        s.write("reviews/prompts.json", {x["id"]: {"verdict": "pass"} for x in data["shots"]})
        for field, bad, message in (("source", "ai", "source must be photo"), ("camera", "Orbit Left", "a photo can only move")):
            good = data["shots"][0][field]; data["shots"][0][field] = bad
            s.write("03-shot-list.json", data)
            self.assertIn(message, s.run("submit", "Ep1", "shots", ok=False))
            data["shots"][0][field] = good
        moves = ["Dolly In", "Dolly Left", "Tilt Up", "Pan Right"]
        for i, x in enumerate(data["shots"]):
            x["camera"] = moves[i % 4]
        s.write("03-shot-list.json", data)
        s.write("reviews/prompts.json", {x["id"]: {"verdict": "pass"} for x in data["shots"]})
        s.approve("shots")

        self.assertIn("free-photo-assets", s.run("start", "Ep1", "images"))
        self.assertIn("photo-clips", s.run("next-batch", "Ep1", "image", ok=False))
        s.picture("download.jpg")
        page = "https://unsplash.com/photos/bread-abc"
        add = lambda sid, page, licence, *more, ok=True: s.run("photo", "Ep1", sid, "--file", s.ep("download.jpg"), "--page", page,
                                                                "--by", "A. Baker", "--licence", licence, *more, ok=ok)
        self.assertIn("own page", add("1A", "https://example.com/x", "Unsplash License", ok=False))
        self.assertIn("own page", add("1A", "https://unsplash.com.evil.com/photos/x", "Unsplash License", ok=False))
        self.assertIn("not allowed", add("1A", "https://commons.wikimedia.org/wiki/File:Bread.jpg", "CC BY-SA 4.0", ok=False))
        self.assertIn("pixels wide", add("1A", page, "Unsplash License", "--zoom", "3", ok=False))
        for x in data["shots"]:
            add(x["id"], page, "Unsplash License", "--focus", "0.2,0.8")
        with open(s.ep("photos", "CREDITS.txt"), encoding="utf-8") as f:
            self.assertIn("1A: A. Baker, Unsplash License, " + page, f.read())
        s.write("reviews/images.json", {x["id"]: {"verdict": "pass"} for x in data["shots"]})
        s.approve("images")

        s.run("start", "Ep1", "clips")
        self.assertIn("PhotoClip_1A.mp4 is missing", s.run("submit", "Ep1", "clips", ok=False))
        self.assertEqual(s.run("photo-clips", "Ep1").count("saved"), len(data["shots"]))
        self.assertEqual(s.run("photo-clips", "Ep1").count("saved"), 0)
        s.write("reviews/clips.json", {x["id"]: {"verdict": "pass"} for x in data["shots"]})
        s.approve("clips")
        s.run("start", "Ep1", "rough_cut")
        s.run("assemble", "Ep1")
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", s.ep("final", "rough_cut.mp4")], capture_output=True, text=True)
        self.assertAlmostEqual(float(r.stdout), 13.6, delta=0.3)


class ScriptReviews(unittest.TestCase):
    def test_hooks_and_language_reviews(self):
        s = Studio()
        try:
            s.run("setup", "--preset", "explainer-english", "--yes")
            s.run("new", "Ep1", "--title", "Bread", "--lang", "es")
            s.run("start", "Ep1", "angle")
            for f in ("01-intake.md", "01-facts.md", "01-angles.md"):
                s.write(f, "x")
            s.approve("angle")
            s.run("start", "Ep1", "script")
            s.write("02-script-en.md", SCRIPT); s.write("02-script-es.md", SCRIPT); s.write("02-factcheck.md", "x")
            s.write("reviews/facts.json", {"claims": [{"id": 1, "verdict": "pass"}]})
            out = s.run("submit", "Ep1", "script", ok=False)
            self.assertIn("3 to 5 openings", out); self.assertIn("language-polisher", out)
            s.hooks("Bread is a food made of flour")
            self.assertIn("does not open with the picked hook", s.run("submit", "Ep1", "script", ok=False))
            s.hooks()
            s.write("reviews/language.json", {"verdict": "changes", "lines": [{"scene": 1, "now": "..."}]})
            self.assertIn("scene 1 not done yet", s.run("submit", "Ep1", "script", ok=False))
            s.run("config", "set", "script_reviews", "[]")
            s.run("submit", "Ep1", "script")
        finally:
            s.close()


class TopicsAndNumbers(unittest.TestCase):
    def setUp(self):
        self.s = Studio()
        self.s.run("setup", "--preset", "explainer-english", "--yes")

    def tearDown(self):
        self.s.close()

    def test_topics_are_ranked_and_planned_on_posting_days(self):
        import datetime
        s = self.s; marks = lambda n: [x for k in ("hook", "demand", "sources", "visuals") for x in (f"--{k}", str(n))]
        self.assertIn("all four marks", s.run("topics", "add", "Tea", "--hook", "3", ok=False))
        s.run("topics", "add", "Tea", *marks(3)); s.run("topics", "add", "Salt", *marks(5)); s.run("topics", "add", "Silk", *marks(1))
        self.assertIn("already on the list", s.run("topics", "add", "tea", *marks(2), ok=False))
        out = s.run("topics", "list")
        self.assertLess(out.index("Salt"), out.index("Tea")); self.assertIn("100/100", out)
        s.run("topics", "plan", "--count", "2")
        with open(os.path.join(s.dir, "channel", "topics.json"), encoding="utf-8") as f:
            days = [datetime.date.fromisoformat(t["date"]) for t in json.load(f)["topics"] if t["date"]]
        self.assertEqual(len(days), 2)
        self.assertTrue(all(d.weekday() in (1, 2, 3) for d in days))
        self.assertGreaterEqual(abs((days[0] - days[1]).days), 7)

    def test_retention_is_matched_to_scenes(self):
        s = self.s
        s.run("new", "Ep1", "--title", "Bread"); s.write("02-script-en.md", SCRIPT)
        s.write("audio/voice-timings.json", {"total": 100, "scenes": [{"scene": 1, "start": 0, "audio": 50, "length": 50, "gap_after": 0}, {"scene": 2, "start": 50, "audio": 50, "length": 50, "gap_after": 0}]})
        s.write("curve.csv", "Video position (%),Absolute audience retention (%)\n0,100\n50,60\n100,20\n")
        s.run("retention", "Ep1", "--csv", s.ep("curve.csv"))
        r = s.read("reviews/retention.json")
        self.assertEqual((r["at_half"], r["at_end"], r["scenes"][0]["lost"]), (60.0, 20.0, 40.0))
        s.run("retention", "Ep1", "--points", "0:00=100,0:50=60,1:40=20")
        self.assertEqual(s.read("reviews/retention.json")["at_half"], 60.0)


@unittest.skipUnless(HAVE_FFMPEG, "needs ffmpeg")
class SubtitlesReelsAndExport(unittest.TestCase):
    def setUp(self):
        s = self.s = Studio()
        s.run("setup", "--preset", "history-hindi", "--yes")
        s.run("new", "Ep1", "--title", "Bread", "--lang", "en")
        s.write("02-script-en.md", "[SCENE 1] a\n[VOICEOVER]\nOne two three four. [PAUSE] Five six seven eight.\n[SCENE 2] b\n[VOICEOVER]\nNine ten eleven twelve.\n")
        # three seconds of tone, one of silence, three of tone
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440:duration=7", "-af", "volume=0:enable='between(t,3,4)'", s.ep("audio", "Voice_01.mp3")], check=True)
        s.tone("audio/Voice_02.mp3", 5)
        s.write("audio/voice-timings.json", {"total": 12, "scenes": [{"scene": 1, "file": "audio/Voice_01.mp3", "start": 0, "audio": 7, "length": 7, "gap_after": 0},
                                                                    {"scene": 2, "file": "audio/Voice_02.mp3", "start": 7, "audio": 5, "length": 5, "gap_after": 0}]})
        s.write("03-shot-list.json", {"shots": [{"id": "1A", "scene": 1, "start": 0, "length": 7, "source": "ai"}, {"id": "2A", "scene": 2, "start": 7, "length": 5, "source": "ai"}]})
        for sid, d in (("1A", 7), ("2A", 5)):
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"smptebars=s=320x180:r=30:d={d}", "-pix_fmt", "yuv420p", s.ep("clips", f"Clip_{sid}.mp4")], check=True)

    def tearDown(self):
        self.s.close()

    def export(self, second=""):
        s = self.s
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", s.ep("clips", "Clip_1A.mp4"), "-i", s.ep("clips", "Clip_2A.mp4"), "-f", "lavfi", "-i", "sine=d=12", "-filter_complex",
                        f"[1:v]{second}setsar=1,format=yuv420p[b];[0:v]setsar=1,format=yuv420p[a];[a][b]concat=n=2:v=1[v]", "-map", "[v]", "-map", "2:a", "-pix_fmt", "yuv420p", s.ep("final", "Episode.mp4")], check=True)

    def test_subtitles_break_on_the_pause(self):
        self.s.run("subtitles", "Ep1")
        with open(self.s.ep("final", "subtitles_en.srt"), encoding="utf-8") as f:
            cues = f.read().strip().split("\n\n")
        self.assertEqual(len(cues), 3)
        self.assertRegex(cues[0], r"--> 00:00:0(2,9|3,0)")
        self.assertRegex(cues[1], r"00:00:0(3,9|4,0)\d\d --> 00:00:0(6,9|7,0)")

    def test_export_check_finds_broken_colours(self):
        self.export()
        self.assertIn("colours ok", self.s.run("check-export", "Ep1"))
        # Y, U and V written out as red, green and blue
        self.export("format=yuv444p,extractplanes=y+u+v[y][u][v];[y][u][v]mergeplanes=0x102000:gbrp,")
        out = self.s.run("check-export", "Ep1", ok=False)
        self.assertIn("shot 2A", out); self.assertNotIn("shot 1A", out)

    def test_reels_cover_the_episode_once(self):
        self.s.run("reels-plan", "Ep1", "--parts", "2", "--title", "Bread")
        parts = self.s.read("final/reels_plan.json")["parts"]
        self.assertEqual([(p["scenes"], p["start"], p["end"]) for p in parts], [([1, 1], 0, 7), ([2, 2], 7, 12)])
        self.assertIn("is locked", self.s.run("cut-reels", "Ep1", ok=False))


if __name__ == "__main__":
    unittest.main()
