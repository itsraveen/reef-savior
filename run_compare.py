"""The headline comparison.

A culling campaign: repeated 40-minute dives on one reef, with both the
target species and confusable native fish present. Our robot carries its
belief map between dives and checks what it is looking at before culling.
The others have no memory and no check.

All parameters and their sources are in params.py.
Identification verdicts come from data/id_cache.json; see identify.py.
"""
from reef import Reef
from belief import Belief
import planner, baseline, pilot, identify

REEFS, DIVES, DENSITY = 25, 6, 10.0
START = (2, 2)
RECALL = 240          # cells the operator recalls between dives
DRIFT, RECRUIT = 2.0, 0.06    # the reef does not hold still; see reef.py


def ours(naive=False, flat=False, ident=True):
    t = n = h = left = 0.0
    for s in range(REEFS):
        r = Reef(density_per_ha=DENSITY, seed=s)
        b = Belief(r, expected_fish=r.n_fish_initial, naive=naive, flat=flat)
        ii = identify.make_identifier(seed=s, threshold=0.80) if ident else None
        for d in range(DIVES):
            res = planner.run_dive(r, b, start=START, seed=s * 10 + d,
                                   identify=ii)
            t += res["caught"]; n += res["natives"]; h += res["held"]
            r.between_dives(sigma=DRIFT, rate=RECRUIT)
        left += len(r.fish)
    return t / REEFS, n / REEFS, h / REEFS, left / REEFS


def sweep():
    t = n = left = 0.0
    for s in range(REEFS):
        r = Reef(density_per_ha=DENSITY, seed=s)
        for d in range(DIVES):
            res = baseline.run_dive(r, start=START, seed=s * 10 + d)
            t += res["caught"]; n += res["natives"]
            r.between_dives(sigma=DRIFT, rate=RECRUIT)
        left += len(r.fish)
    return t / REEFS, n / REEFS, 0.0, left / REEFS


def operator():
    t = n = left = 0.0
    for s in range(REEFS):
        r = Reef(density_per_ha=DENSITY, seed=s)
        mem = []
        for d in range(DIVES):
            res = pilot.run_dive(r, start=START, seed=s * 10 + d,
                                 prior_memory=mem)
            t += res["caught"]; n += res["natives"]
            mem = res["path"][-RECALL:]
            r.between_dives(sigma=DRIFT, rate=RECRUIT)
        left += len(r.fish)
    return t / REEFS, n / REEFS, 0.0, left / REEFS


def main():
    rows = [
        ("coverage sweep", sweep()),
        ("human operator", operator()),
        ("ours, no identification", ours(ident=False)),
        ("ours, uniform prior", ours(flat=True)),
        ("ours, naive updates", ours(naive=True)),
        ("ours, full system", ours()),
    ]
    n_fish = int(round(DENSITY * 9.0))
    print(f"\n  {REEFS} reefs, {n_fish} lionfish and about "
          f"{int(round(n_fish * 1.5))} confusable natives, "
          f"{DIVES} dives of 40 min")
    print("  detection 15.9% (Wassermann et al. 2015); identification by "
          "Claude on 28 real photographs\n")
    print(f"  fish drift {DRIFT} cells and {RECRUIT:.0%} refill between dives\n")
    print(f"  {'':<26} {'removed':>8} {'natives':>8} {'held':>6} {'left on reef':>13}")
    for name, (t, n, h, left) in rows:
        print(f"  {name:<26} {t:>8.1f} {n:>8.1f} {h:>6.1f} {left:>13.0f}")
    full = rows[-1][1][0]
    print(f"\n  vs coverage sweep:     {full / max(rows[0][1][0], 1e-9):.1f}x")
    print(f"  vs human operator:     {full / max(rows[1][1][0], 1e-9):.1f}x")
    print(f"  vs no identification:  {full / max(rows[2][1][0], 1e-9):.1f}x")
    print(f"\n  habitat priors worth:   "
          f"{full / max(rows[3][1][0], 1e-9):.2f}x")
    print(f"  bayesian updates worth: "
          f"{full / max(rows[4][1][0], 1e-9):.2f}x\n")


if __name__ == "__main__":
    main()
