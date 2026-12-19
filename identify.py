"""Species identification: the model call that sits inside the control loop.

Before culling, the robot sends the camera frame to Claude and asks what it
is looking at. Above a confidence threshold it acts; below it, it leaves the
animal alone and flags the frame for a human.

Images are real CC-licensed field photographs from iNaturalist, in
data/images/. The folder gives ground truth: lionfish/ are the target,
others/ are species a lionfish detector would plausibly flag. Claude is not
told which folder a photo came from.

Verdicts are cached in data/id_cache.json, so a demo does not depend on the
network and does not re-spend on every run.

    python identify.py            classify anything not yet cached
    python identify.py --report   accuracy against the folder labels
    python identify.py --refresh  re-classify everything
"""
import base64
import json
import os
import random
import re
import sys
from pathlib import Path

ROOT = Path(__file__).parent
IMAGE_DIR = ROOT / "data" / "images"
CACHE = ROOT / "data" / "id_cache.json"
MODEL = "claude-sonnet-5-5"
TARGET_DIRS = {"lionfish"}
OTHER_DIRS = {"others", "native"}
EXTS = {".jpg", ".jpeg", ".png", ".webp"}

PROMPT = """You are the vision system on an underwater robot that culls \
invasive lionfish (Pterois volitans and Pterois miles) from Caribbean reefs.

This is a frame from the robot's camera. Before it acts, decide what fish is \
in the frame.

Killing a native fish by mistake is far worse than missing a lionfish: a \
missed lionfish can be taken on a later dive, a dead native cannot be \
brought back. When the frame is unclear, when the animal is well camouflaged, \
or when you cannot find a fish at all, say so with low confidence rather \
than guessing.

Return ONLY JSON, no prose:

{"species": "<common name, or 'no fish visible'>",
 "is_target": true|false,
 "confidence": <0.0 to 1.0, how sure you are of that call>,
 "reasoning": "<one short sentence, what you actually saw>"}"""


def _b64(path):
    return base64.standard_b64encode(path.read_bytes()).decode()


def _media_type(path):
    return {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
            ".webp": "image/webp"}[path.suffix.lower()]


def index():
    """All images, with the ground truth their folder implies."""
    out = []
    if not IMAGE_DIR.exists():
        return out
    for sub in sorted(IMAGE_DIR.iterdir()):
        if not sub.is_dir():
            continue
        if sub.name in TARGET_DIRS:
            truth = "target"
        elif sub.name in OTHER_DIRS:
            truth = "other"
        else:
            continue
        for f in sorted(sub.iterdir()):
            if f.suffix.lower() in EXTS and f.stat().st_size > 5000:
                out.append({"path": f, "key": f"{sub.name}/{f.name}",
                            "truth": truth})
    return out


def load_cache():
    if not CACHE.exists():
        return {}
    raw = json.loads(CACHE.read_text())
    return {k: v for k, v in raw.items() if not k.startswith("_")}


def cache_method():
    """The _method block: how these verdicts were produced, and the caveats."""
    if not CACHE.exists():
        return {}
    return json.loads(CACHE.read_text()).get("_method", {})


def save_cache(c):
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(json.dumps(c, indent=1))


def classify(entry, client):
    msg = client.messages.create(
        model=MODEL, max_tokens=400,
        messages=[{"role": "user", "content": [
            {"type": "image", "source": {
                "type": "base64", "media_type": _media_type(entry["path"]),
                "data": _b64(entry["path"])}},
            {"type": "text", "text": PROMPT}]}])
    text = re.sub(r"^```(?:json)?|```$", "", msg.content[0].text.strip(),
                  flags=re.M).strip()
    d = json.loads(text)
    return {"species": str(d.get("species", "?"))[:60],
            "is_target": bool(d.get("is_target")),
            "confidence": max(0.0, min(1.0, float(d.get("confidence", 0)))),
            "reasoning": str(d.get("reasoning", ""))[:200],
            "truth": entry["truth"], "model": MODEL}


def run(refresh=False):
    entries = index()
    if not entries:
        sys.exit(f"no images under {IMAGE_DIR}")
    cache = {} if refresh else load_cache()
    todo = [e for e in entries if e["key"] not in cache]
    if not todo:
        print(f"all {len(entries)} images already classified")
        return cache
    if not os.environ.get("ANTHROPIC_API_KEY"):
        sys.exit("No ANTHROPIC_API_KEY. Put it in .env or export it.")
    from anthropic import Anthropic
    client = Anthropic()
    for i, e in enumerate(todo, 1):
        try:
            cache[e["key"]] = classify(e, client)
            v = cache[e["key"]]
            mark = "ok " if (v["is_target"] == (e["truth"] == "target")) else "MISS"
            print(f"  [{i}/{len(todo)}] {mark} {e['key'][:46]:<46} "
                  f"{v['species'][:28]:<28} {v['confidence']:.2f}")
        except Exception as ex:
            print(f"  [{i}/{len(todo)}] FAILED {e['key']}: {ex}")
        save_cache(cache)
    return cache


def report(threshold=0.80):
    cache, entries = load_cache(), index()
    rows = [(e, cache[e["key"]]) for e in entries if e["key"] in cache]
    if not rows:
        sys.exit("nothing classified yet; run: python identify.py")
    tp = fp = tn = fn = held = 0
    for e, v in rows:
        acted = v["confidence"] >= threshold
        if not acted:
            held += 1
            continue
        if v["is_target"] and e["truth"] == "target":
            tp += 1
        elif v["is_target"] and e["truth"] == "other":
            fp += 1
        elif not v["is_target"] and e["truth"] == "other":
            tn += 1
        else:
            fn += 1
    n = len(rows)
    print(f"\n  {n} images, acting only above {threshold:.0%} confidence\n")
    print(f"  lionfish correctly culled      {tp}")
    print(f"  native fish correctly spared   {tn}")
    print(f"  NATIVE FISH KILLED             {fp}")
    print(f"  lionfish missed                {fn}")
    print(f"  held for a human               {held}")
    acted = tp + fp + tn + fn
    if acted:
        print(f"\n  accuracy when it acted         {(tp+tn)/acted:.0%}")
    print(f"  acted on                       {acted}/{n} frames\n")
    for e, v in rows:
        if v["is_target"] != (e["truth"] == "target") or v["confidence"] < threshold:
            print(f"  {e['key'][:44]:<44} -> {v['species'][:26]:<26} "
                  f"{v['confidence']:.2f}  {v['reasoning'][:60]}")


class Identifier:
    """Callable the planner uses: identify(kind) -> (label, confidence).

    Picks a real photo of whatever the camera actually saw and returns the
    verdict Claude gave for that photo. The pairing of simulator truth to
    photograph is ours; the verdict is the model's.

    Keeps `last` so the interface can show the frame and what was decided.
    """

    def __init__(self, seed=0, threshold=0.80):
        cache = load_cache()
        self.threshold = threshold
        self.pools = {"target": [], "native": []}
        # built from the cache, so verdicts still work if the photographs
        # themselves are not on this machine; the frame just is not shown
        for key, v in cache.items():
            rec = dict(v)
            rec["key"] = key
            p = IMAGE_DIR / key
            rec["path"] = str(p) if p.exists() else None
            truth = v.get("truth") or ("target" if key.startswith("lionfish/")
                                       else "other")
            self.pools["target" if truth == "target" else "native"].append(rec)
        self.rng = random.Random(seed)
        self.last = None
        self.history = []

    def ready(self):
        return bool(self.pools["target"] and self.pools["native"])

    def __call__(self, kind):
        v = self.rng.choice(self.pools[kind])
        label = "target" if v["is_target"] else "other"
        if v["confidence"] < self.threshold:
            action = "held"
        elif label == "target":
            action = "culled"
        else:
            action = "spared"
        rec = dict(v, action=action, saw=kind)
        self.last = rec
        self.history.append(rec)
        return (label, v["confidence"])


def make_identifier(seed=0, threshold=0.80):
    ident = Identifier(seed, threshold)
    return ident if ident.ready() else None


if __name__ == "__main__":
    if "--report" in sys.argv:
        report()
    else:
        run(refresh="--refresh" in sys.argv)
        report()
