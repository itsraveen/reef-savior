"""The headline comparison.

A culling campaign: repeated 40-minute dives on one reef. Our robot carries
its belief map between dives. The coverage sweep gets a fresh random offset
each dive but has no memory.

All parameters and their sources are in params.py.
"""
import numpy as np
from reef import Reef
from belief import Belief
import planner, baseline

REEFS, DIVES, DENSITY = 25, 8, 10.0
START = (2, 2)


def campaign(naive=False, flat=False):
    tot = np.zeros(DIVES)
    for s in range(REEFS):
        r = Reef(density_per_ha=DENSITY, seed=s)
        b = Belief(r, expected_fish=r.n_fish_initial, naive=naive, flat=flat)
        for d in range(DIVES):
            tot[d] += planner.run_dive(r, b, start=START, seed=s * 10 + d)["caught"]
    return tot / REEFS


def sweep():
    tot = np.zeros(DIVES)
    for s in range(REEFS):
        r = Reef(density_per_ha=DENSITY, seed=s)
        for d in range(DIVES):
            tot[d] += baseline.run_dive(r, start=START, seed=s * 10 + d)["caught"]
    return tot / REEFS


def main():
    sw, full, naive, flat = sweep(), campaign(), campaign(naive=True), campaign(flat=True)
    n_fish = int(round(DENSITY * 9.0))

    print(f"\n  9 ha reef, {n_fish} fish ({DENSITY:.0f}/ha), {DIVES} consecutive "
          f"40-min dives, {REEFS} reefs")
    print(f"  detection calibrated to 15.9% (Wassermann et al. 2015)\n")
    print("  dive             ", "  ".join(f"{i+1:>5}" for i in range(DIVES)),
          "    total")
    for name, v in [("coverage sweep   ", sw), ("no habitat priors", flat),
                    ("naive updates    ", naive), ("full system      ", full)]:
        print(f"  {name}", "  ".join(f"{x:5.2f}" for x in v), f"   {v.sum():6.1f}")

    print(f"\n  removed per campaign:   {full.sum():.0f} of {n_fish}"
          f"   vs sweep {sw.sum():.0f}   ->  {full.sum()/sw.sum():.1f}x")
    print(f"  habitat priors worth:   {full.sum()/flat.sum():.2f}x")
    print(f"  bayesian updates worth: {full.sum()/naive.sum():.2f}x\n")


if __name__ == "__main__":
    main()
