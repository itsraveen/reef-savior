"""The AI layer: turn ecology knowledge into numbers the planner can use.

The planner needs one number per habitat class: how likely is this kind of
seabed to shelter the target species? That knowledge exists in decades of
published ecology, as prose. Claude reads it and emits the table.

This is the only place a model is called. The planner runs without it, on a
uniform prior, which we measure as costing about 1.18x.

Results are cached to data/priors_<species>.json so a demo never depends on
the network. Run this file directly to fetch a species:

    python brain.py "purple sea urchin"
"""
import json
import os
import re
import sys
from pathlib import Path

from reef import HABITATS

CACHE_DIR = Path(__file__).parent / "data"
MODEL = "claude-sonnet-5-5"

PROMPT = """You are advising an autonomous underwater robot that searches \
reefs for invasive {species}.

The robot divides the seabed into 5 m cells and classifies each one into \
exactly these habitat classes, which come from Allen Coral Atlas benthic and \
geomorphic maps:

{habitats}

For each class, give a RELATIVE likelihood that a cell of that type shelters \
an individual {species} during daylight hours. Use a scale where the least \
likely habitat is near 0.3 and the most likely is near 10. These are relative \
weights, not probabilities.

Base this on published ecology: shelter and refuge behaviour, substrate \
preference, depth and relief associations, feeding strategy. Where the \
literature is thin or contested, say so in the confidence field.

Return ONLY a JSON object, no prose before or after, in exactly this shape:

{{"species": "...",
  "habitats": {{
     "<class>": {{"weight": <number>, "why": "<one short sentence>", \
"confidence": "high"|"medium"|"low"}},
     ...
  }},
  "caveat": "<one sentence on the biggest weakness in this estimate>"}}

Include every class listed above and no others."""


def _slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def cache_path(species):
    return CACHE_DIR / f"priors_{_slug(species)}.json"


def load_cached(species):
    p = cache_path(species)
    if p.exists():
        return json.loads(p.read_text())
    return None


def fetch(species, habitats=None, api_key=None):
    """Ask Claude for the habitat table. Raises if no key or bad response."""
    habitats = habitats or HABITATS
    key = api_key or os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise RuntimeError(
            "No ANTHROPIC_API_KEY found. Put it in a .env file in this folder "
            "as ANTHROPIC_API_KEY=sk-... or export it in your shell.")

    from anthropic import Anthropic
    client = Anthropic(api_key=key)
    msg = client.messages.create(
        model=MODEL,
        max_tokens=1200,
        messages=[{"role": "user", "content": PROMPT.format(
            species=species,
            habitats="\n".join(f"  - {h}" for h in habitats))}],
    )
    text = msg.content[0].text.strip()
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.M).strip()
    data = json.loads(text)

    missing = set(habitats) - set(data.get("habitats", {}))
    if missing:
        raise ValueError(f"model omitted habitat classes: {sorted(missing)}")
    for h in habitats:
        w = float(data["habitats"][h]["weight"])
        if not (0 < w <= 50):
            raise ValueError(f"implausible weight for {h}: {w}")
        data["habitats"][h]["weight"] = w

    CACHE_DIR.mkdir(exist_ok=True)
    cache_path(species).write_text(json.dumps(data, indent=2))
    return data


def get(species, refresh=False, api_key=None):
    """Cached fetch. Returns the full record, or None if unavailable."""
    if not refresh:
        hit = load_cached(species)
        if hit:
            return hit
    try:
        return fetch(species, api_key=api_key)
    except Exception as e:
        print(f"[brain] {type(e).__name__}: {e}", file=sys.stderr)
        return None


def weights(record):
    """Just the numbers, for Belief(priors=...) and Reef(occupancy=...)."""
    return {h: record["habitats"][h]["weight"] for h in HABITATS}


if __name__ == "__main__":
    sp = " ".join(sys.argv[1:]) or "lionfish (Pterois volitans)"
    rec = get(sp, refresh="--refresh" in sys.argv)
    if rec is None:
        sys.exit("could not get priors")
    print(f"\n  {rec['species']}\n")
    for h in HABITATS:
        d = rec["habitats"][h]
        print(f"  {h:<12} {d['weight']:>5.1f}  [{d['confidence']:<6}] {d['why']}")
    print(f"\n  caveat: {rec.get('caveat','-')}\n")
