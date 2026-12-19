"""What happens when you send more than one robot?

Three strategies scale very differently, and the difference is the point.

  Coverage sweep   splits the reef into strips, one robot per strip. Needs no
                   coordination at all and should scale almost linearly.

  Human operators  one pilot per robot, because each is flown by hand. They
                   cannot share what they have seen, so two pilots on the same
                   reef re-search each other's ground. Per-robot productivity
                   should fall.

  Reef Savior      one shared belief map. A crevice searched by robot A is
                   cold for robot B immediately, and the fleet divides the
                   reef by expected value rather than by geometry.

Cost scales differently too: N robots means N pilots for the operator, and
one supervisor for us.
"""
import numpy as np

import params as P
from reef import Reef
from belief import Belief
import planner, baseline, pilot, identify
import economics as E

DIVES, DENSITY, RECALL = 6, 10.0, 240
DRIFT, RECRUIT = 2.0, 0.06


def _starts(n_robots, n):
    """Spread the fleet around the reef so they do not all begin together."""
    if n_robots == 1:
        return [(2, 2)]
    out = []
    for k in range(n_robots):
        frac = (k + 0.5) / n_robots
        out.append((int(2 + frac * (n - 5)), int(2 + ((k * 7) % (n - 5)))))
    return out


def sweep_fleet(seed, n_robots):
    """Each robot takes a horizontal band of the reef."""
    r = Reef(density_per_ha=DENSITY, seed=seed)
    n = r.n
    total = nat = 0
    for d in range(DIVES):
        band = n // n_robots
        for k in range(n_robots):
            res = baseline.run_dive(r, start=(2 + k * band, 2),
                                    seed=seed * 100 + d * 10 + k,
                                    band=(k * band, min((k + 1) * band, n)))
            total += res["caught"]; nat += res["natives"]
        r.between_dives(sigma=DRIFT, rate=RECRUIT)
    return total, nat, len(r.fish)


def operator_fleet(seed, n_robots):
    """One pilot per robot, each with their own memory of their own dives."""
    r = Reef(density_per_ha=DENSITY, seed=seed)
    mems = [[] for _ in range(n_robots)]
    starts = _starts(n_robots, r.n)
    total = nat = 0
    for d in range(DIVES):
        for k in range(n_robots):
            res = pilot.run_dive(r, start=starts[k],
                                 seed=seed * 100 + d * 10 + k,
                                 prior_memory=mems[k])
            total += res["caught"]; nat += res["natives"]
            mems[k] = res["path"][-RECALL:]
        r.between_dives(sigma=DRIFT, rate=RECRUIT)
    return total, nat, len(r.fish)


def savior_fleet(seed, n_robots):
    """One belief map, shared. Each robot plans against what the whole fleet
    has already learned this dive."""
    r = Reef(density_per_ha=DENSITY, seed=seed)
    b = Belief(r, expected_fish=r.n_fish_initial)
    ii = identify.make_identifier(seed=0, threshold=0.80)
    starts = _starts(n_robots, r.n)
    total = nat = held = 0
    for d in range(DIVES):
        for k in range(n_robots):
            res = planner.run_dive(r, b, start=starts[k],
                                   seed=seed * 100 + d * 10 + k, identify=ii)
            total += res["caught"]; nat += res["natives"]; held += res["held"]
        r.between_dives(sigma=DRIFT, rate=RECRUIT)
    return total, nat, len(r.fish)


CACHE = __import__("pathlib").Path(__file__).parent / "data" / "fleet.json"


def load():
    import json
    if CACHE.exists():
        return json.loads(CACHE.read_text())
    return None


def build(reefs=12, sizes=(1, 2, 3, 4, 5)):
    """Run every fleet size once and cache it, so the interface is instant."""
    import json
    rows = []
    for nb in sizes:
        sw = [sweep_fleet(s, nb) for s in range(reefs)]
        op = [operator_fleet(s, nb) for s in range(reefs)]
        ou = [savior_fleet(s, nb) for s in range(reefs)]
        m = lambda xs, i: float(np.mean([x[i] for x in xs]))
        rows.append({
            "robots": nb,
            "sweep": m(sw, 0), "operator": m(op, 0), "ours": m(ou, 0),
            "sweep_natives": m(sw, 1), "operator_natives": m(op, 1),
            "ours_natives": m(ou, 1),
            "left_ours": m(ou, 2), "left_operator": m(op, 2),
        })
        print(f"  {nb} robot(s): sweep {rows[-1]['sweep']:.1f}  "
              f"operator {rows[-1]['operator']:.1f}  "
              f"ours {rows[-1]['ours']:.1f}", flush=True)
    out = {"reefs": reefs, "dives": DIVES, "density": DENSITY, "rows": rows}
    CACHE.parent.mkdir(exist_ok=True)
    CACHE.write_text(json.dumps(out, indent=1))
    return out


def main(reefs=12, sizes=(1, 2, 3, 5)):
    print(f"\n  {reefs} reefs, {DIVES} dives, 90 lionfish to start\n")
    print(f"  {'robots':>6} | {'sweep':>13} | {'operators':>13} | "
          f"{'ours':>13} | {'ours vs op':>10}")
    print(f"  {'':>6} | {'total  per bot':>13} | {'total  per bot':>13} | "
          f"{'total  per bot':>13} |")
    for nb in sizes:
        sw = np.mean([sweep_fleet(s, nb)[0] for s in range(reefs)])
        op = np.mean([operator_fleet(s, nb)[0] for s in range(reefs)])
        ou = np.mean([savior_fleet(s, nb)[0] for s in range(reefs)])
        print(f"  {nb:>6} | {sw:>6.1f} {sw/nb:>7.1f} | {op:>6.1f} {op/nb:>7.1f} "
              f"| {ou:>6.1f} {ou/nb:>7.1f} | {ou/max(op,1e-9):>9.2f}x")
    print()


if __name__ == "__main__":
    import sys
    if "--cache" in sys.argv:
        build()
    else:
        main()
