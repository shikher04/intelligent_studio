#!/usr/bin/env python3
"""Free narration with Kokoro, on this computer. pipeline.py runs this inside its own Python environment.
Reads a JSON job on stdin: {"models": folder, "pause": s, "breath": s, "items": [{text, out, voice, lang, speed, slow_speed}]}"""
import json, os, re, sys


def pieces(text, pause, breath):
    """Yield (words, slow, silence before). [pause] is silence, [slowly] slows the next piece, other tags are dropped."""
    slow, gap = False, 0.0
    for bit in re.split(r"(\[[^\]]*\])", text):
        bit = bit.strip()
        if bit == "[pause]":
            gap = pause
        elif bit == "[slowly]":
            slow, gap = True, max(gap, breath)
        elif bit and not bit.startswith("["):
            yield bit, slow, gap
            slow, gap = False, 0.0


def main():
    import numpy as np
    import soundfile as sf
    from kokoro_onnx import Kokoro
    job = json.loads(sys.stdin.buffer.read().decode("utf-8"))
    engine = Kokoro(os.path.join(job["models"], "kokoro-v1.0.onnx"), os.path.join(job["models"], "voices-v1.0.bin"))
    for it in job["items"]:
        audio, rate = [], 24000
        for words, slow, gap in pieces(it["text"], job["pause"], job["breath"]):
            wav, rate = engine.create(words, voice=it["voice"], speed=it["slow_speed"] if slow else it["speed"], lang=it["lang"])
            audio += [np.zeros(int(gap * rate), dtype=np.float32), wav]
        sf.write(it["out"], np.concatenate(audio), rate)


if __name__ == "__main__":
    main()
