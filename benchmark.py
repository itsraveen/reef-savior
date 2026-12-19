"""Run every reef once and cache the result, so the interface can show where
a single live run sits in the distribution.

One run proves nothing. This is what the claim rests on.

    python benchmark.py            use the cache if present
    python benchmark.py --refresh  run it again (about two minutes)
"""
import json
import sys
from pathlib import Path

from reef import Reef
from belief import Belief
import planner, baseline, pilot, identify

CACHE = Path(__file__).parent / "data" / "benchmark.json"
REEFS, DIVES, DENSITY, RECALL = 40, 6, 10.0, 240
START = (2, 2)
DRIFT, RECRUIT = 2.0, 0.06


def one(seed):
    r = Reef(density_per_ha=DENSITY, seed=seed)
    b = Belief(r, expected_fish=r.n_fish_initial)
    ii = identify.make_identifier(seed=0, threshold=0.80)
    ours = nat_ours = 0
    for d in range(DIVES):
        res = planner.run_dive(r, b, start=START, seed=seed * 10 + d,
                               identify=ii)
        ours += res["caught"]; nat_ours += res["natives"]
        r.between_dives(sigma=DRIFT, rate=RECRUIT)
    left_ours = len(r.fish)

    r = Reef(density_per_ha=DENSITY, seed=seed)
    mem, op, nat_op = [], 0, 0
    for d in range(DIVES):
        res = pilot.run_dive(r, start=START, seed=seed * 10 + d,
                             prior_memory=mem)
        op += res["caught"]; nat_op += res["natives"]
        mem = res["path"][-RECALL:]
        r.between_dives(sigma=DRIFT, rate=RECRUIT)

    r = Reef(density_per_ha=DENSITY, seed=seed)
    sw = nat_sw = 0
    for d in range(DIVES):
        res = baseline.run_dive(r, start=START, seed=seed * 10 + d)
        sw += res["caught"]; nat_sw += res["natives"]
        r.between_dives(sigma=DRIFT, rate=RECRUIT)

    return {"reef": seed, "ours": ours, "operator": op, "sweep": sw,
            "natives_ours": nat_ours, "natives_operator": nat_op,
            "natives_sweep": nat_sw, "left_ours": left_ours}


def load():
    if CACHE.exists():
        return json.loads(CACHE.read_text())
    return None


def run():
    rows = []
    for s in range(REEFS):
        rows.append(one(s))
        print(f"  reef {s:>2}: ours {rows[-1]['ours']:>3}  "
              f"operator {rows[-1]['operator']:>3}  "
              f"sweep {rows[-1]['sweep']:>3}", flush=True)
    beat_op = sum(r["ours"] > r["operator"] for r in rows)
    beat_sw = sum(r["ours"] > r["sweep"] for r in rows)
    out = {
        "reefs": REEFS, "dives": DIVES, "density": DENSITY,
        "drift": DRIFT, "recruit": RECRUIT,
        "mean_ours": sum(r["ours"] for r in rows) / REEFS,
        "mean_operator": sum(r["operator"] for r in rows) / REEFS,
        "mean_sweep": sum(r["sweep"] for r in rows) / REEFS,
        "beat_operator_pct": 100.0 * beat_op / REEFS,
        "beat_sweep_pct": 100.0 * beat_sw / REEFS,
        "rows": rows,
    }
    CACHE.parent.mkdir(exist_ok=True)
    CACHE.write_text(json.dumps(out, indent=1))
    return out


if __name__ == "__main__":
    data = run() if ("--refresh" in sys.argv or load() is None) else load()
    print(f"\n  {data['reefs']} reefs, {data['dives']} dives each\n")
    print(f"  ours      {data['mean_ours']:5.1f} lionfish")
    print(f"  operator  {data['mean_operator']:5.1f}")
    print(f"  sweep     {data['mean_sweep']:5.1f}")
    print(f"\n  we beat the operator on {data['beat_operator_pct']:.0f}% of reefs")
    print(f"  we beat the sweep    on {data['beat_sweep_pct']:.0f}% of reefs\n")
